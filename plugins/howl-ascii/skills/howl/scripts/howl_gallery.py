#!/usr/bin/env python3
"""Zero-dependency CLI to validate, preview, deposit, sync, and list Howlbox wake-screen ASCII pieces."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import time
from typing import Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from howl_parser import (  # noqa: E402
    FRONTMATTER_END_RE,
    FRONTMATTER_KV_RE,
    MAX_FILE_BYTES,
    Piece,
    ValidationReport,
    line_cols,
    parse_piece,
    safe_echo,
    validate_piece,
)

EXPLICIT_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
WINDOWS_RESERVED_STEMS = (
    {"con", "prn", "aux", "nul"}
    | {f"com{i}" for i in range(1, 10)}
    | {f"lpt{i}" for i in range(1, 10)}
)


def default_gallery_dir() -> Path:
    override = os.environ.get("HOWLBOX_GALLERY_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Howlbox" / "gallery"
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local) / "Howlbox" / "gallery"
    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg_data) if xdg_data and Path(xdg_data).is_absolute() else (Path.home() / ".local" / "share")
    canonical = base / "Howlbox" / "gallery"
    legacy_lower = base / "howlbox" / "gallery"
    if not canonical.exists() and legacy_lower.exists():
        return legacy_lower
    return canonical


def validate_explicit_slug(slug: str) -> str:
    candidate = slug.strip().lower()
    if not EXPLICIT_SLUG_RE.match(candidate) or candidate in WINDOWS_RESERVED_STEMS:
        raise ValueError(
            f"Invalid --slug '{safe_echo(slug)}'; use 1-64 lowercase ASCII letters, digits, or hyphens (not a Windows reserved device name)."
        )
    return candidate


def _base_slug(title: str, author: str) -> str:
    ascii_stem = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48].strip("-")
    lossy = any(ord(ch) > 127 for ch in title) or not ascii_stem or ascii_stem in WINDOWS_RESERVED_STEMS
    base = "piece" if (not ascii_stem or ascii_stem in WINDOWS_RESERVED_STEMS) else ascii_stem
    if lossy:
        digest = hashlib.sha256(f"{author.strip().lower()}\0{title.strip()}".encode("utf-8")).hexdigest()[:8]
        return f"{base}-{digest}"
    return base


def _file_identity(path: Path) -> tuple[object, ...]:
    st = path.stat()
    if st.st_ino:
        return ("ino", st.st_dev, st.st_ino)
    return ("name", path.name.lower() if sys.platform == "win32" else path.name)


def _slug_collides_on_disk(
    gallery_dir: Path,
    slug: str,
    ignore_names_lower: set[str] | None = None,
    ignore_file_id: tuple[object, ...] | None = None,
) -> bool:
    if not gallery_dir.exists():
        return False
    ignored = ignore_names_lower or set()
    targets = {f"{slug}.howl.txt", f"{slug}.txt", f"{slug}.frames.json"}
    for entry in gallery_dir.iterdir():
        low = entry.name.lower()
        if low in ignored:
            continue
        if low in targets:
            if ignore_file_id is not None:
                try:
                    if _file_identity(entry) == ignore_file_id:
                        continue
                except OSError:
                    pass
            return True
    return False


def derive_unique_slug(
    title: str,
    author: str,
    raw_norm: str,
    gallery_dir: Path,
    existing_items: list[dict[str, object]],
) -> str:
    base = _base_slug(title, author)
    used_ids = {str(it.get("id", "")).lower() for it in existing_items}
    if base not in used_ids and not _slug_collides_on_disk(gallery_dir, base):
        return base
    content_hash = hashlib.sha256(raw_norm.encode("utf-8")).hexdigest()[:8]
    stem = base[:52].rstrip("-")
    candidate = f"{stem}-{content_hash}"
    if candidate not in used_ids and not _slug_collides_on_disk(gallery_dir, candidate):
        return candidate
    seq = 2
    while True:
        numbered = f"{stem[:48].rstrip('-')}-{content_hash}-{seq}"
        if numbered not in used_ids and not _slug_collides_on_disk(gallery_dir, numbered):
            return numbered
        seq += 1


def infer_fallback_title(path: Path) -> str:
    name = path.name
    for suffix in (".howl.txt", ".txt"):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
            break
    name = re.sub(r"_master$", "", name, flags=re.IGNORECASE)
    return name.replace("_", " ").replace("-", " ").strip().title() or "Untitled"


def _read_bounded_utf8(target: str) -> tuple[str, str]:
    if target == "-":
        raw_bytes = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
        fallback = "Stdin Piece"
    else:
        p = Path(target).expanduser()
        if p.stat().st_size > MAX_FILE_BYTES:
            raise ValueError(f"File '{p}' exceeds maximum allowed size ({MAX_FILE_BYTES} bytes).")
        raw_bytes = p.read_bytes()
        fallback = infer_fallback_title(p)
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise ValueError(f"Input exceeds maximum allowed size ({MAX_FILE_BYTES} bytes).")
    return raw_bytes.decode("utf-8-sig"), fallback


def load_from_path(target: str) -> tuple[str, Piece, ValidationReport]:
    raw, fallback = _read_bounded_utf8(target)
    piece = parse_piece(raw, fallback_title=fallback)
    report = validate_piece(piece)
    return raw, piece, report


def compile_frames(piece: Piece) -> list[dict[str, object]]:
    default_ms = int(round(1000.0 / piece.fps))
    return [
        {
            "duration_ms": frame.duration_ms if frame.duration_ms is not None else default_ms,
            "lines": list(frame.lines),
        }
        for frame in piece.frames
    ]


@contextmanager
def _gallery_lock(gallery_dir: Path) -> Iterator[None]:
    """Cross-platform exclusive lock serializing concurrent manifest read-modify-write updates."""
    gallery_dir.mkdir(parents=True, exist_ok=True)
    lock_path = gallery_dir / ".gallery.lock"
    fh = open(lock_path, "a+b")
    locked = False
    try:
        if sys.platform == "win32":
            import msvcrt

            fh.seek(0)
            if lock_path.stat().st_size == 0:
                fh.write(b"\0")
                fh.flush()
            deadline = time.monotonic() + 10.0
            while True:
                fh.seek(0)
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.025)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            locked = True
        yield
    finally:
        try:
            if locked:
                if sys.platform == "win32":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _replace_with_retry(src: str, dst: Path) -> None:
    attempts = 5 if sys.platform == "win32" else 1
    for idx in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if idx + 1 >= attempts:
                raise
            time.sleep(0.02 * (idx + 1))


def _atomic_write_text(target: Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        _replace_with_retry(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _local_today_iso() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d")


def _mtime_local_date(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone().strftime("%Y-%m-%d")
    except OSError:
        return _local_today_iso()


def _mtime_utc_iso(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OSError:
        return ""


def _upsert_header_kv(header_lines: list[str], key: str, value: str) -> list[str]:
    out: list[str] = []
    replaced = False
    for ln in header_lines:
        m = FRONTMATTER_KV_RE.match(ln)
        if m and m.group(1).lower() == key:
            if not replaced:
                out.append(f"# {key}: {value}")
                replaced = True
            continue
        out.append(ln)
    if not replaced:
        out.append(f"# {key}: {value}")
    return out


def _stamp_header_fields(
    raw: str,
    piece: Piece,
    cli_with: str = "",
    cli_date: str = "",
    auto_date: str = "",
) -> str:
    for label, val in (("--with", cli_with), ("--date", cli_date)):
        if "\n" in val or "\r" in val:
            raise ValueError(f"Invalid {label}: value must be a single line.")

    cleaned = raw[1:] if raw.startswith("\ufeff") else raw
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")

    if piece.has_header:
        need_with = bool(cli_with)
        target_date = cli_date or (auto_date if not piece.date else "")
        if not need_with and not target_date:
            return cleaned if cleaned.endswith("\n") else cleaned + "\n"
        body_text = cleaned[:-1] if cleaned.endswith("\n") else cleaned
        all_lines = body_text.split("\n")
        end_idx = next((i for i, ln in enumerate(all_lines) if FRONTMATTER_END_RE.match(ln)), -1)
        if end_idx < 0:
            return cleaned if cleaned.endswith("\n") else cleaned + "\n"
        header_lines = all_lines[:end_idx]
        if need_with:
            header_lines = _upsert_header_kv(header_lines, "with", cli_with)
        if target_date:
            header_lines = _upsert_header_kv(header_lines, "date", target_date)
        rebuilt = "\n".join(header_lines + all_lines[end_idx:])
        return rebuilt if rebuilt.endswith("\n") else rebuilt + "\n"

    if cli_with or cli_date:
        header_lines = [f"# title: {piece.title}"]
        if piece.author and piece.author != "unattributed":
            header_lines.append(f"# author: {piece.author}")
        if cli_with:
            header_lines.append(f"# with: {cli_with}")
        header_lines.append(f"# date: {cli_date or auto_date}")
        header_lines.append("---")
        body = cleaned if cleaned.endswith("\n") else cleaned + "\n"
        return "\n".join(header_lines) + "\n" + body

    return cleaned if cleaned.endswith("\n") else cleaned + "\n"


def _build_entry(
    piece_slug: str,
    txt_name: str,
    raw_norm: str,
    piece: Piece,
    now_iso: str,
    created_iso: str | None = None,
    fallback_date: str = "",
) -> dict[str, object]:
    digest = hashlib.sha256(raw_norm.encode("utf-8")).hexdigest()
    return {
        "id": piece_slug,
        "title": piece.title,
        "author": piece.author,
        "with": piece.with_whom,
        "date": piece.date or fallback_date,
        "mode": piece.mode,
        "wake": piece.wake,
        "fps": piece.fps,
        "palette": piece.palette,
        "epigraph": piece.epigraph,
        "note": piece.note,
        "cols": piece.cols,
        "rows": piece.rows,
        "frame_count": len(piece.frames),
        "file": txt_name,
        "frames_file": f"{piece_slug}.frames.json",
        "sha256": digest,
        "created_at": created_iso or now_iso,
        "updated_at": now_iso,
    }


def _reconcile_locked(gallery_dir: Path) -> tuple[list[dict[str, object]], bool]:
    """Load manifest under lock, backing up corrupt JSON, pruning deleted files, and adopting dropped .txt plates."""
    manifest_path = gallery_dir / "manifest.json"
    items: list[dict[str, object]] = []
    dirty = False

    if manifest_path.exists():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict) or not isinstance(loaded.get("pieces"), list):
                raise ValueError("manifest root must contain a 'pieces' list")
            for it in loaded["pieces"]:
                if (
                    isinstance(it, dict)
                    and isinstance(it.get("id"), str)
                    and EXPLICIT_SLUG_RE.match(it["id"])
                    and it["id"] not in WINDOWS_RESERVED_STEMS
                    and isinstance(it.get("file"), str)
                ):
                    items.append(it)
                else:
                    dirty = True
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = gallery_dir / f"manifest.json.corrupt.{ts}"
            try:
                os.replace(manifest_path, backup)
            except OSError:
                pass
            print(f"WARNING: backed up unreadable manifest to {backup.name} ({exc}); rebuilding from disk.", file=sys.stderr)
            items = []
            dirty = True

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    kept: list[dict[str, object]] = []
    indexed_files: set[tuple[object, ...]] = set()
    for it in items:
        pid = str(it["id"])
        fname = str(it["file"])
        raw_fpath = gallery_dir / fname
        fpath = raw_fpath.resolve()
        if Path(fname).name == fname and fpath.parent == gallery_dir.resolve() and raw_fpath.is_file():
            try:
                file_id = _file_identity(raw_fpath)
            except OSError:
                file_id = ("name", fname)
            if file_id in indexed_files:
                dirty = True
                continue
            try:
                raw, piece, rep = load_from_path(str(raw_fpath))
                raw_norm = raw if raw.endswith("\n") else raw + "\n"
                live_sha = hashlib.sha256(raw_norm.encode("utf-8")).hexdigest()
                frames_path = gallery_dir / f"{pid}.frames.json"
                if rep.ok and (live_sha != it.get("sha256") or not frames_path.is_file()):
                    frames_payload = {"id": pid, "cols": piece.cols, "rows": piece.rows, "frames": compile_frames(piece)}
                    _atomic_write_text(
                        frames_path,
                        json.dumps(frames_payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                    )
                    it = _build_entry(
                        pid,
                        fname,
                        raw_norm,
                        piece,
                        now_iso,
                        created_iso=str(it.get("created_at") or it.get("updated_at") or "").strip() or now_iso,
                        fallback_date=str(it.get("date", "")).strip() or _mtime_local_date(raw_fpath),
                    )
                    dirty = True
                elif not rep.ok and live_sha != it.get("sha256"):
                    print(
                        f"WARNING: edited '{safe_echo(fname)}' failed validation ({'; '.join(rep.errors)}); keeping prior compiled frames.",
                        file=sys.stderr,
                    )
            except (OSError, UnicodeDecodeError, ValueError) as exc:
                print(f"WARNING: could not re-read '{safe_echo(fname)}': {exc}", file=sys.stderr)
            kept.append(it)
            indexed_files.add(file_id)
        else:
            dirty = True
            stale_frames = gallery_dir / f"{pid}.frames.json"
            if stale_frames.is_file():
                try:
                    stale_frames.unlink()
                except OSError:
                    pass
    items = kept

    used_ids: set[str] = {str(it["id"]).lower() for it in items}
    candidates = [
        c
        for c in gallery_dir.iterdir()
        if not c.name.startswith(".")
        and c.is_file()
        and not c.is_symlink()
        and (c.name.lower().endswith(".txt") or c.name.lower().endswith(".howl.txt"))
    ]
    def _safe_mtime_ns(path_obj: Path) -> int:
        try:
            return path_obj.stat().st_mtime_ns
        except OSError:
            return 0

    candidates.sort(key=lambda c: (-_safe_mtime_ns(c), c.name))
    newly_adopted: list[dict[str, object]] = []
    for candidate in candidates:
        try:
            cand_id = _file_identity(candidate)
        except OSError as exc:
            print(f"WARNING: skipped '{safe_echo(candidate.name)}': {exc}", file=sys.stderr)
            continue
        if cand_id in indexed_files:
            continue
        try:
            raw, piece, rep = load_from_path(str(candidate))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print(f"WARNING: skipped '{safe_echo(candidate.name)}': {exc}", file=sys.stderr)
            continue
        if not rep.ok:
            print(
                f"WARNING: skipped '{safe_echo(candidate.name)}': {'; '.join(rep.errors)}",
                file=sys.stderr,
            )
            continue
        raw_norm = raw if raw.endswith("\n") else raw + "\n"
        stem_hint = re.sub(r"\.howl\.txt$|\.txt$", "", candidate.name, flags=re.IGNORECASE)
        piece_slug: str | None = None
        if stem_hint:
            try:
                explicit_candidate = validate_explicit_slug(stem_hint)
                if explicit_candidate not in used_ids and not _slug_collides_on_disk(
                    gallery_dir, explicit_candidate, ignore_file_id=cand_id
                ):
                    piece_slug = explicit_candidate
            except ValueError:
                piece_slug = None
        if piece_slug is None:
            piece_slug = derive_unique_slug(piece.title, piece.author, raw_norm, gallery_dir, items + newly_adopted)
        if piece_slug in used_ids:
            file_hash = hashlib.sha256(candidate.name.encode("utf-8")).hexdigest()[:8]
            piece_slug = f"{piece_slug[:55].rstrip('-')}-{file_hash}"
        frames_payload = {"id": piece_slug, "cols": piece.cols, "rows": piece.rows, "frames": compile_frames(piece)}
        _atomic_write_text(
            gallery_dir / f"{piece_slug}.frames.json",
            json.dumps(frames_payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        )
        entry = _build_entry(
            piece_slug,
            candidate.name,
            raw_norm,
            piece,
            now_iso,
            created_iso=_mtime_utc_iso(candidate) or now_iso,
            fallback_date=_mtime_local_date(candidate),
        )
        newly_adopted.append(entry)
        used_ids.add(piece_slug)
        indexed_files.add(cand_id)
        dirty = True
    if newly_adopted:
        items = newly_adopted + items

    if dirty:
        payload = {"version": 1, "updated_at": now_iso, "pieces": items}
        _atomic_write_text(
            manifest_path,
            json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        )
    return items, dirty


def deposit_piece(
    raw: str,
    piece: Piece,
    gallery_dir: Path,
    slug: str | None = None,
    strict: bool = False,
    replace: bool = False,
    with_whom: str | None = None,
    date: str | None = None,
) -> tuple[Path, Path, dict[str, object]]:
    report = validate_piece(piece)
    if not report.ok or (strict and report.warnings):
        reasons = report.errors + (report.warnings if strict else [])
        raise ValueError("; ".join(reasons))

    cli_with = (with_whom or "").strip()
    cli_date = (date or "").strip()
    explicit_slug = validate_explicit_slug(slug) if slug is not None else None
    manifest_path = gallery_dir / "manifest.json"

    with _gallery_lock(gallery_dir):
        existing_items, _ = _reconcile_locked(gallery_dir)
        used_ids = {str(it.get("id", "")).lower(): it for it in existing_items}

        piece_slug: str | None = None
        if explicit_slug is not None:
            piece_slug = explicit_slug
            prior = used_ids.get(piece_slug)
            allowed_lower = {str(prior["file"]).lower(), f"{piece_slug}.frames.json"} if (replace and prior) else set()
            if not replace and (prior is not None or _slug_collides_on_disk(gallery_dir, piece_slug)):
                raise ValueError(
                    f"Piece '{piece_slug}' already exists in gallery; pass --replace to overwrite it or choose a different --slug."
                )
            if replace and prior is None and _slug_collides_on_disk(gallery_dir, piece_slug, allowed_lower):
                # Allow replacing an unindexed colliding file only when --replace was explicitly requested.
                pass
        elif replace:
            matches = [
                it
                for it in existing_items
                if str(it.get("title", "")).strip() == piece.title.strip()
                and str(it.get("author", "")).strip().lower() == piece.author.strip().lower()
            ]
            if len(matches) > 1:
                ids = ", ".join(str(it["id"]) for it in matches)
                raise ValueError(
                    f"Multiple pieces match '{safe_echo(piece.title)}' by '{safe_echo(piece.author)}' ({ids}); pass --slug <id> with --replace."
                )
            matched = matches[0] if matches else None
            if matched is not None:
                piece_slug = str(matched["id"])

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        today_local = _local_today_iso()
        prior_entry = used_ids.get(piece_slug) if piece_slug is not None else None
        prior_date = str(prior_entry.get("date", "")).strip() if prior_entry else ""
        created_iso = (
            str(prior_entry.get("created_at") or prior_entry.get("updated_at") or "").strip() if prior_entry else ""
        ) or now_iso

        raw_norm = _stamp_header_fields(
            raw,
            piece,
            cli_with=cli_with,
            cli_date=cli_date,
            auto_date=prior_date or today_local,
        )
        if len(raw_norm.encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError(f"Input exceeds maximum allowed size ({MAX_FILE_BYTES} bytes).")
        piece = parse_piece(raw_norm, fallback_title=piece.title, fallback_author=piece.author)
        stamped_report = validate_piece(piece)
        if not stamped_report.ok or (strict and stamped_report.warnings):
            reasons = stamped_report.errors + (stamped_report.warnings if strict else [])
            raise ValueError("; ".join(reasons))

        if piece_slug is None:
            piece_slug = derive_unique_slug(piece.title, piece.author, raw_norm, gallery_dir, existing_items)
            prior_entry = used_ids.get(piece_slug)

        txt_name = f"{piece_slug}.howl.txt"
        txt_path = gallery_dir / txt_name
        frames_path = gallery_dir / f"{piece_slug}.frames.json"

        prior_file_name = str(prior_entry.get("file", "")) if prior_entry else ""
        prior_path = (gallery_dir / prior_file_name) if prior_file_name else None

        other_indexed_ids = {
            _file_identity(gallery_dir / str(it["file"]))
            for it in existing_items
            if it.get("id") != piece_slug and (gallery_dir / str(it["file"])).is_file()
        }
        if txt_path.is_file():
            target_id = _file_identity(txt_path)
            if prior_entry is not None and prior_path is not None and prior_path.is_file():
                if target_id != _file_identity(prior_path):
                    # Another distinct file (e.g. case-variant sibling or .howl.txt sibling of an adopted .txt) occupies canonical txt_path.
                    txt_name = prior_file_name
                    txt_path = prior_path
            elif target_id in other_indexed_ids:
                raise ValueError(
                    f"Cannot overwrite '{txt_name}' because it belongs to another indexed gallery piece."
                )

        frames_payload = {
            "id": piece_slug,
            "cols": piece.cols,
            "rows": piece.rows,
            "frames": compile_frames(piece),
        }
        _atomic_write_text(frames_path, json.dumps(frames_payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
        _atomic_write_text(txt_path, raw_norm)

        if prior_path is not None and prior_file_name != txt_name and prior_path.exists():
            resolved_old = prior_path.resolve()
            if resolved_old.parent == gallery_dir.resolve():
                if os.path.samefile(prior_path, txt_path):
                    # Case-insensitive filesystem (macOS APFS / Windows NTFS): normalize directory entry casing without unlinking!
                    try:
                        os.replace(prior_path, txt_path)
                    except OSError:
                        pass
                else:
                    try:
                        prior_path.unlink()
                    except OSError:
                        pass

        entry = _build_entry(
            piece_slug,
            txt_name,
            raw_norm,
            piece,
            now_iso,
            created_iso=created_iso,
            fallback_date=prior_date or today_local,
        )
        updated = [it for it in existing_items if it.get("id") != piece_slug]
        updated.insert(0, entry)
        payload = {"version": 1, "updated_at": now_iso, "pieces": updated}
        _atomic_write_text(manifest_path, json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n")

    return txt_path, manifest_path, entry


def _supports_ansi_tty() -> bool:
    if not sys.stdout.isatty():
        return False
    if sys.platform != "win32":
        return True
    return bool(os.environ.get("WT_SESSION") or os.environ.get("TERM"))


def cmd_validate(args: argparse.Namespace) -> int:
    _, piece, report = load_from_path(args.file)
    print(
        f"Title: {safe_echo(piece.title)} | Author: {safe_echo(piece.author)} | Mode: {safe_echo(piece.mode)} | "
        f"Palette: {safe_echo(piece.palette)} | Envelope: {piece.cols}c x {piece.rows}r | Frames: {len(piece.frames)}"
    )
    for idx, frame in enumerate(piece.frames, start=1):
        widths = [line_cols(ln) for ln in frame.lines]
        min_w = min(widths, default=0)
        hold = f"{frame.duration_ms}ms" if frame.duration_ms is not None else "fps"
        print(f"  Frame {idx}: {frame.rows} rows, cols min={min_w} max={frame.cols}, hold={hold}")
    for w in report.warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for e in report.errors:
        print(f"ERROR: {e}", file=sys.stderr)
    if not report.ok or (args.strict and report.warnings):
        return 1
    print("OK: geometry clean.")
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    _, piece, report = load_from_path(args.file)
    if not report.ok:
        for e in report.errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    frames = compile_frames(piece)
    interactive = _supports_ansi_tty() and not args.plain and len(frames) > 1
    loops = max(1, args.loops)
    for loop_idx in range(loops):
        for f_idx, frame in enumerate(frames, start=1):
            if interactive:
                sys.stdout.write("\033[2J\033[H")
            elif len(frames) > 1:
                print(f"--- frame {f_idx}/{len(frames)} ({frame['duration_ms']}ms) [loop {loop_idx + 1}] ---")
            for ln in frame["lines"]:  # type: ignore[union-attr]
                print(ln)
            if interactive:
                pad_rows = piece.rows - len(frame["lines"])  # type: ignore[arg-type]
                if pad_rows > 0:
                    sys.stdout.write("\n" * pad_rows)
                if piece.epigraph:
                    print(f"\n  {piece.epigraph}  — {piece.author}")
            sys.stdout.flush()
            if interactive:
                time.sleep(float(frame["duration_ms"]) / 1000.0)  # type: ignore[arg-type]
        if not interactive:
            if piece.epigraph:
                print(f"\n  {piece.epigraph}  — {piece.author}")
            break
    return 0


def cmd_deposit(args: argparse.Namespace) -> int:
    raw, piece, report = load_from_path(args.file)
    for w in report.warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    if not report.ok or (args.strict and report.warnings):
        for e in report.errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    gallery_dir = Path(args.gallery_dir).expanduser() if args.gallery_dir else default_gallery_dir()
    txt_path, manifest_path, entry = deposit_piece(
        raw,
        piece,
        gallery_dir,
        slug=args.slug,
        strict=args.strict,
        replace=args.replace,
        with_whom=args.with_whom,
        date=args.date,
    )
    byline = safe_echo(str(entry["author"]))
    if entry.get("with"):
        byline += f" with {safe_echo(str(entry['with']))}"
    print(
        f"Deposited '{safe_echo(str(entry['title']))}' by {byline} "
        f"({entry['cols']}x{entry['rows']}, {entry['frame_count']}f) -> id={entry['id']}"
    )
    print(f"  Raw plate : {txt_path}")
    print(f"  Manifest  : {manifest_path}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    gallery_dir = Path(args.gallery_dir).expanduser() if args.gallery_dir else default_gallery_dir()
    if not gallery_dir.exists():
        print(f"Gallery empty ({gallery_dir})")
        return 0
    with _gallery_lock(gallery_dir):
        items, changed = _reconcile_locked(gallery_dir)
    state = "reconciled" if changed else "up to date"
    print(f"Gallery {state}: {len(items)} piece(s) indexed in {gallery_dir}")
    return 0


def _print_piece(piece: Piece) -> None:
    byline = safe_echo(piece.author)
    if piece.with_whom:
        byline += f" with {safe_echo(piece.with_whom)}"
    moment = f", {safe_echo(piece.date, 40)}" if piece.date else ""
    print(f"  {safe_echo(piece.title)}  —  {byline}{moment}  ({piece.cols}×{piece.rows}, {len(piece.frames)}f)\n")
    frames = compile_frames(piece)
    for f_idx, frame in enumerate(frames, start=1):
        if len(frames) > 1:
            print(f"--- frame {f_idx}/{len(frames)} ({frame['duration_ms']}ms) ---")
        for ln in frame["lines"]:  # type: ignore[union-attr]
            print(ln)
    if piece.epigraph:
        print(f"\n  {safe_echo(piece.epigraph)}")
    if piece.note:
        print(f"  {safe_echo(piece.note, 240)}")


def cmd_show(args: argparse.Namespace) -> int:
    gallery_dir = Path(args.gallery_dir).expanduser() if args.gallery_dir else default_gallery_dir()
    candidates: list[tuple[Path, str]] = []
    source_note = ""

    if gallery_dir.exists():
        with _gallery_lock(gallery_dir):
            pieces, _ = _reconcile_locked(gallery_dir)
        for entry in pieces:
            candidate = gallery_dir / str(entry.get("file", ""))
            if candidate.is_file():
                candidates.append((candidate, str(entry.get("author", ""))))

    if not candidates:
        repo_gallery = SCRIPT_DIR.parents[4] / "gallery" if len(SCRIPT_DIR.parents) >= 5 else None
        pool: list[Path] = []
        pool_label = "studio exemplars"
        if repo_gallery is not None and repo_gallery.is_dir():
            pool = sorted(
                p
                for p in repo_gallery.iterdir()
                if p.is_file() and not p.name.startswith(".") and p.name.lower().endswith((".howl.txt", ".txt"))
            )
            if pool:
                pool_label = "built-in gallery"
        if not pool:
            exemplars_dir = SCRIPT_DIR.parent / "references" / "exemplars"
            pool = sorted(exemplars_dir.glob("*.howl.txt"))
        if not pool:
            print("Gallery is empty.", file=sys.stderr)
            return 0
        shuffled_pool = list(pool)
        random.shuffle(shuffled_pool)
        candidates = [(p, "") for p in shuffled_pool]
        source_note = f"  [personal gallery is empty — showing a piece from the {pool_label}]"
    elif args.random:
        random.shuffle(candidates)

    def _try_load(path_obj: Path, first_errors: list[str]) -> Piece | None:
        try:
            _, piece_obj, report = load_from_path(str(path_obj))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            if not first_errors:
                first_errors.append(str(exc))
            return None
        if not report.ok:
            if not first_errors:
                first_errors.extend(report.errors)
            return None
        return piece_obj

    first_piece: Piece | None = None
    first_idx = -1
    first_errors: list[str] = []
    for idx, (path_obj, _) in enumerate(candidates):
        loaded = _try_load(path_obj, first_errors)
        if loaded is not None:
            first_piece = loaded
            first_idx = idx
            break

    if first_piece is None:
        for e in first_errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1 if first_errors else 0

    shown: list[Piece] = [first_piece]
    if not getattr(args, "one", False) and len(candidates) > first_idx + 1:
        rest = list(candidates[first_idx + 1 :])
        random.shuffle(rest)
        first_author = first_piece.author.strip().lower()
        rest.sort(key=lambda item: 0 if (item[1] and item[1].strip().lower() != first_author) else 1)
        fallback_same: Piece | None = None
        for path_obj, _ in rest:
            loaded = _try_load(path_obj, first_errors)
            if loaded is None:
                continue
            if loaded.author.strip().lower() != first_author:
                shown.append(loaded)
                break
            if fallback_same is None:
                fallback_same = loaded
        else:
            if fallback_same is not None:
                shown.append(fallback_same)

    if source_note:
        print(source_note)
    for idx, piece in enumerate(shown):
        if idx > 0:
            print("\n" + "─" * 40 + "\n")
        _print_piece(piece)
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    gallery_dir = Path(args.gallery_dir).expanduser() if args.gallery_dir else default_gallery_dir()
    if not gallery_dir.exists():
        print(f"Gallery empty ({gallery_dir})")
        return 0
    with _gallery_lock(gallery_dir):
        pieces, _ = _reconcile_locked(gallery_dir)
    if not pieces:
        print(f"Gallery empty ({gallery_dir})")
        return 0
    for it in pieces:
        pid = safe_echo(str(it.get("id", "?")), 36)
        cols = it.get("cols", 0)
        rows = it.get("rows", 0)
        fcount = it.get("frame_count", 1)
        mode = safe_echo(str(it.get("mode", "reveal")), 12)
        pal = safe_echo(str(it.get("palette", "obsidian")), 12)
        title = safe_echo(str(it.get("title", "Untitled")), 60)
        author = safe_echo(str(it.get("author", "unattributed")), 40)
        companion = safe_echo(str(it.get("with", "")), 40)
        date_tag = safe_echo(str(it.get("date", "")), 20)
        byline = f"{author} with {companion}" if companion else author
        suffix = f" ({date_tag})" if date_tag else ""
        print(f"{pid:<32}  {cols:>2}x{rows:<2}  {fcount}f  [{mode}/{pal}]  {title} — {byline}{suffix}")
    return 0


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Howlbox native ASCII gallery validator & depositor")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Check display-column geometry and anti-slop rules")
    p_val.add_argument("file", help="Path to .howl.txt / .txt file (or '-' for stdin)")
    p_val.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    p_val.set_defaults(func=cmd_validate)

    p_prev = sub.add_parser("preview", help="Preview static or multi-frame piece in terminal")
    p_prev.add_argument("file", help="Path to .howl.txt / .txt file (or '-' for stdin)")
    p_prev.add_argument("--loops", type=int, default=1, help="Number of playback loops on a TTY")
    p_prev.add_argument("--plain", action="store_true", help="Print frames sequentially without ANSI clear")
    p_prev.set_defaults(func=cmd_preview)

    p_dep = sub.add_parser("deposit", help="Validate and store piece in Howlbox wake gallery")
    p_dep.add_argument("file", help="Path to .howl.txt / .txt file (or '-' for stdin)")
    p_dep.add_argument("--gallery-dir", help="Override gallery directory")
    p_dep.add_argument("--slug", help="Custom lowercase ASCII file slug")
    p_dep.add_argument("--with", dest="with_whom", help="Optional human companion name for '# with:'")
    p_dep.add_argument("--date", help="Optional date override for '# date:' (defaults to today's local YYYY-MM-DD)")
    p_dep.add_argument("--replace", action="store_true", help="Explicitly overwrite an existing gallery piece")
    p_dep.add_argument("--strict", action="store_true", help="Reject on warnings as well as errors")
    p_dep.set_defaults(func=cmd_deposit)

    p_sync = sub.add_parser("sync", help="Adopt unindexed .txt/.howl.txt files and prune missing entries")
    p_sync.add_argument("--gallery-dir", help="Override gallery directory")
    p_sync.set_defaults(func=cmd_sync)

    p_show = sub.add_parser("show", help="Show work from the gallery (two voices when available, or --one for a single piece)")
    p_show.add_argument("--gallery-dir", help="Override gallery directory")
    p_show.add_argument("--random", action="store_true", help="Pick randomly instead of starting with the latest")
    p_show.add_argument("--one", action="store_true", help="Show a single piece only")
    p_show.set_defaults(func=cmd_show)

    p_list = sub.add_parser("list", help="List works currently in the Howlbox wake gallery")
    p_list.add_argument("--gallery-dir", help="Override gallery directory")
    p_list.set_defaults(func=cmd_list)
    return parser


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    parser = build_cli()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
