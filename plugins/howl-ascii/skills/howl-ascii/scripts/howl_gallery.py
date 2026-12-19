#!/usr/bin/env python3
"""Zero-dependency CLI to validate, preview, deposit, and list Howlbox wake-screen ASCII pieces."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from howl_parser import Piece, ValidationReport, line_cols, parse_piece, validate_piece  # noqa: E402


def default_gallery_dir() -> Path:
    override = os.environ.get("HOWLBOX_GALLERY_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Howlbox" / "gallery"
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local) / "Howlbox" / "gallery"
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "howlbox" / "gallery"


def slugify(value: str) -> str:
    ascii_slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return ascii_slug or "piece"


def infer_fallback_title(path: Path) -> str:
    name = path.name
    for suffix in (".howl.txt", ".txt"):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
            break
    name = re.sub(r"_master$", "", name, flags=re.IGNORECASE)
    return name.replace("_", " ").replace("-", " ").strip().title() or "Untitled"


def load_from_path(target: str) -> tuple[str, Piece, ValidationReport]:
    if target == "-":
        raw = sys.stdin.read()
        fallback = "Stdin Piece"
    else:
        p = Path(target).expanduser()
        raw = p.read_text(encoding="utf-8")
        fallback = infer_fallback_title(p)
    piece = parse_piece(raw, fallback_title=fallback)
    report = validate_piece(piece)
    return raw, piece, report


def pad_frame_lines(piece: Piece) -> list[dict[str, object]]:
    default_ms = int(round(1000.0 / piece.fps)) if piece.fps > 0 else 1000
    compiled: list[dict[str, object]] = []
    for frame in piece.frames:
        padded = [ln + (" " * max(0, piece.cols - line_cols(ln))) for ln in frame.lines]
        while len(padded) < piece.rows:
            padded.append(" " * piece.cols)
        compiled.append(
            {
                "duration_ms": frame.duration_ms if frame.duration_ms is not None else default_ms,
                "lines": padded,
            }
        )
    return compiled


@contextmanager
def _gallery_lock(gallery_dir: Path) -> Iterator[None]:
    """Cross-platform exclusive lock serializing concurrent manifest read-modify-write updates."""
    lock_path = gallery_dir / ".gallery.lock"
    fh = open(lock_path, "a+b")
    try:
        if sys.platform == "win32":
            import msvcrt

            fh.seek(0)
            if lock_path.stat().st_size == 0:
                fh.write(b"\0")
                fh.flush()
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            if sys.platform == "win32":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _atomic_write_text(target: Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def deposit_piece(
    raw: str,
    piece: Piece,
    gallery_dir: Path,
    slug: str | None = None,
    strict: bool = False,
) -> tuple[Path, Path, dict[str, object]]:
    report = validate_piece(piece)
    if not report.ok or (strict and report.warnings):
        reasons = report.errors + (report.warnings if strict else [])
        raise ValueError("; ".join(reasons))

    gallery_dir.mkdir(parents=True, exist_ok=True)
    piece_slug = slugify(slug or piece.title)
    txt_name = f"{piece_slug}.howl.txt"
    txt_path = gallery_dir / txt_name
    manifest_path = gallery_dir / "manifest.json"

    with _gallery_lock(gallery_dir):
        _atomic_write_text(txt_path, raw if raw.endswith("\n") else raw + "\n")

        existing_items: list[dict[str, object]] = []
        if manifest_path.exists():
            try:
                loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("pieces"), list):
                    existing_items = [it for it in loaded["pieces"] if isinstance(it, dict)]
            except json.JSONDecodeError:
                existing_items = []

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        entry: dict[str, object] = {
            "id": piece_slug,
            "title": piece.title,
            "author": piece.author,
            "mode": piece.mode,
            "fps": piece.fps,
            "palette": piece.palette,
            "epigraph": piece.epigraph,
            "cols": piece.cols,
            "rows": piece.rows,
            "frame_count": len(piece.frames),
            "file": txt_name,
            "updated_at": now_iso,
            "frames": pad_frame_lines(piece),
        }

        updated = [it for it in existing_items if it.get("id") != piece_slug]
        updated.insert(0, entry)
        payload = {"version": 1, "updated_at": now_iso, "pieces": updated}
        _atomic_write_text(manifest_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

    return txt_path, manifest_path, entry


def cmd_validate(args: argparse.Namespace) -> int:
    _, piece, report = load_from_path(args.file)
    print(
        f"Title: {piece.title} | Author: {piece.author} | Mode: {piece.mode} | "
        f"Palette: {piece.palette} | Envelope: {piece.cols}c x {piece.rows}r | Frames: {len(piece.frames)}"
    )
    for idx, frame in enumerate(piece.frames, start=1):
        widths = [line_cols(ln) for ln in frame.lines]
        min_w = min(widths, default=0)
        print(f"  Frame {idx}: {frame.rows} rows, cols min={min_w} max={frame.cols}, hold={frame.duration_ms or 'fps'}")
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
    frames = pad_frame_lines(piece)
    interactive = sys.stdout.isatty() and not args.plain and len(frames) > 1
    loops = max(1, args.loops)
    for loop_idx in range(loops):
        for f_idx, frame in enumerate(frames, start=1):
            if interactive:
                sys.stdout.write("\033[2J\033[H")
            elif len(frames) > 1:
                print(f"--- frame {f_idx}/{len(frames)} ({frame['duration_ms']}ms) [loop {loop_idx + 1}] ---")
            for ln in frame["lines"]:  # type: ignore[union-attr]
                print(ln.rstrip())
            if piece.epigraph and (not interactive or f_idx == len(frames)):
                print(f"\n  {piece.epigraph}  — {piece.author}")
            sys.stdout.flush()
            if interactive:
                time.sleep(float(frame["duration_ms"]) / 1000.0)  # type: ignore[arg-type]
        if not interactive:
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
    txt_path, manifest_path, entry = deposit_piece(raw, piece, gallery_dir, slug=args.slug, strict=args.strict)
    print(f"Deposited '{entry['title']}' by {entry['author']} ({entry['cols']}x{entry['rows']}, {entry['frame_count']}f)")
    print(f"  Raw plate : {txt_path}")
    print(f"  Manifest  : {manifest_path}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    gallery_dir = Path(args.gallery_dir).expanduser() if args.gallery_dir else default_gallery_dir()
    manifest_path = gallery_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"Gallery empty ({gallery_dir})")
        return 0
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    pieces = data.get("pieces", [])
    if not pieces:
        print(f"Gallery empty ({gallery_dir})")
        return 0
    for it in pieces:
        print(
            f"{it['id']:<28}  {it['cols']:>2}x{it['rows']:<2}  {it['frame_count']}f  "
            f"[{it['mode']}/{it['palette']}]  {it['title']} — {it['author']}"
        )
    return 0


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Howlbox native ASCII gallery validator & depositor")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Check display-column geometry and anti-slop rules")
    p_val.add_argument("file", help="Path to .howl.txt / .txt file (or '-' for stdin)")
    p_val.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    p_val.set_defaults(func=cmd_validate)

    p_prev = sub.add_parser("preview", help="Preview static or multi-frame piece in terminal")
    p_prev.add_argument("file", help="Path to .howl.txt / .txt file")
    p_prev.add_argument("--loops", type=int, default=1, help="Number of playback loops on a TTY")
    p_prev.add_argument("--plain", action="store_true", help="Print frames sequentially without ANSI clear")
    p_prev.set_defaults(func=cmd_preview)

    p_dep = sub.add_parser("deposit", help="Validate and store piece in Howlbox wake gallery")
    p_dep.add_argument("file", help="Path to .howl.txt / .txt file (or '-' for stdin)")
    p_dep.add_argument("--gallery-dir", help="Override gallery directory")
    p_dep.add_argument("--slug", help="Custom file slug")
    p_dep.add_argument("--strict", action="store_true", help="Reject on warnings as well as errors")
    p_dep.set_defaults(func=cmd_deposit)

    p_list = sub.add_parser("list", help="List works currently in the Howlbox wake gallery")
    p_list.add_argument("--gallery-dir", help="Override gallery directory")
    p_list.set_defaults(func=cmd_list)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_cli()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
