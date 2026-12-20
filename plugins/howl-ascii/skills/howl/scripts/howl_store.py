"""Gallery storage, cross-platform locking, and manifest reconciliation for Howlbox."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Iterator

from howl_moment import (
    find_unchanged_entry,
    local_today_iso,
    mtime_local_date,
    mtime_utc_iso,
    preview_moment_overrides,
    resolve_prior_moment,
    stamp_header_fields,
)
from howl_parser import (
    MAX_FILE_BYTES,
    Piece,
    ValidationReport,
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
    today_local = local_today_iso()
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
                    if not piece.has_header:
                        prior_title = str(it.get("title", "")).strip()
                        prior_author = str(it.get("author", "")).strip()
                        if prior_title:
                            piece.title = prior_title
                        if prior_author:
                            piece.author = prior_author
                    _, prior_date, created_iso = resolve_prior_moment(it, raw_fpath, now_iso, today_local, load_from_path)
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
                        created_iso=created_iso,
                        fallback_date=prior_date,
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
            created_iso=mtime_utc_iso(candidate) or now_iso,
            fallback_date=mtime_local_date(candidate) or today_local,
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


def deposit_piece_status(
    raw: str,
    piece: Piece,
    gallery_dir: Path,
    slug: str | None = None,
    strict: bool = False,
    replace: bool = False,
    with_whom: str | None = None,
    date: str | None = None,
) -> tuple[Path, Path, dict[str, object], bool]:
    """Validate and deposit a piece. Final bool is True when written, False when skipped as unchanged."""
    orig_title = piece.title
    orig_author = piece.author
    orig_has_header = piece.has_header
    _, report = preview_moment_overrides(raw, piece, with_whom=with_whom, date=date)
    if not report.ok or (strict and report.warnings):
        reasons = report.errors + (report.warnings if strict else [])
        raise ValueError("; ".join(reasons))
    cli_with = with_whom.strip() if with_whom is not None else ""
    cli_date = date.strip() if date is not None else ""

    explicit_slug = validate_explicit_slug(slug) if slug is not None else None
    manifest_path = gallery_dir / "manifest.json"

    with _gallery_lock(gallery_dir):
        existing_items, _ = _reconcile_locked(gallery_dir)
        used_ids = {str(it.get("id", "")).lower(): it for it in existing_items}

        if not replace:
            unchanged = find_unchanged_entry(
                raw,
                piece,
                gallery_dir,
                existing_items,
                explicit_slug=explicit_slug,
                with_whom=with_whom,
                cli_with=cli_with,
                cli_date=cli_date,
                loader=load_from_path,
            )
            if unchanged is not None:
                existing_path, existing_entry = unchanged
                return existing_path, manifest_path, existing_entry, False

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
        today_local = local_today_iso()
        prior_entry = used_ids.get(piece_slug) if piece_slug is not None else None
        prior_file_name = str(prior_entry.get("file", "")) if prior_entry else ""
        prior_path = (gallery_dir / prior_file_name) if prior_file_name else None

        prior_with, prior_date, created_iso = resolve_prior_moment(
            prior_entry, prior_path, now_iso, today_local, load_from_path
        )
        fallback_date = prior_date or today_local

        target_with: str | None
        if with_whom is not None:
            target_with = cli_with
        elif piece.has_with_key:
            target_with = piece.with_whom
        elif replace and prior_with:
            target_with = prior_with
        else:
            target_with = None

        target_date = cli_date or (
            fallback_date if (piece.has_header or (target_with is not None and target_with != "")) and not piece.date else ""
        )

        raw_norm = stamp_header_fields(
            raw,
            piece,
            target_with=target_with,
            target_date=target_date,
        )
        if len(raw_norm.encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError(f"Input exceeds maximum allowed size ({MAX_FILE_BYTES} bytes).")
        expects_stamped_header = orig_has_header or bool(target_with) or bool(target_date)
        piece = parse_piece(raw_norm, fallback_title=orig_title, fallback_author=orig_author)
        if expects_stamped_header and not piece.has_header:
            raise ValueError("Frontmatter header could not be preserved after stamping moment fields.")
        stamped_report = validate_piece(piece)
        if not stamped_report.ok or (strict and stamped_report.warnings):
            reasons = stamped_report.errors + (stamped_report.warnings if strict else [])
            raise ValueError("; ".join(reasons))

        if piece_slug is None:
            piece_slug = derive_unique_slug(piece.title, piece.author, raw_norm, gallery_dir, existing_items)
            prior_entry = used_ids.get(piece_slug)
            prior_file_name = str(prior_entry.get("file", "")) if prior_entry else ""
            prior_path = (gallery_dir / prior_file_name) if prior_file_name else None

        txt_name = f"{piece_slug}.howl.txt"
        txt_path = gallery_dir / txt_name
        frames_path = gallery_dir / f"{piece_slug}.frames.json"

        other_indexed_ids = {
            _file_identity(gallery_dir / str(it["file"]))
            for it in existing_items
            if it.get("id") != piece_slug and (gallery_dir / str(it["file"])).is_file()
        }
        if txt_path.is_file():
            target_id = _file_identity(txt_path)
            if prior_entry is not None and prior_path is not None and prior_path.is_file():
                if target_id != _file_identity(prior_path):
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
            fallback_date=fallback_date,
        )
        updated = [it for it in existing_items if it.get("id") != piece_slug]
        updated.insert(0, entry)
        payload = {"version": 1, "updated_at": now_iso, "pieces": updated}
        _atomic_write_text(manifest_path, json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n")

    return txt_path, manifest_path, entry, True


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
    txt_path, manifest_path, entry, _ = deposit_piece_status(
        raw,
        piece,
        gallery_dir,
        slug=slug,
        strict=strict,
        replace=replace,
        with_whom=with_whom,
        date=date,
    )
    return txt_path, manifest_path, entry
