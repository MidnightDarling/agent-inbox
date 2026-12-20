#!/usr/bin/env python3
"""Zero-dependency CLI to validate, preview, deposit, sync, show, and list Howlbox wake-screen ASCII pieces."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import random
import sys
import time

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from howl_parser import (  # noqa: E402
    Piece,
    line_cols,
    safe_echo,
)
from howl_store import (  # noqa: E402
    _gallery_lock,
    _reconcile_locked,
    compile_frames,
    default_gallery_dir,
    deposit_piece,
    deposit_piece_status,
    derive_unique_slug,
    infer_fallback_title,
    load_from_path,
    preview_moment_overrides,
    validate_explicit_slug,
)

__all__ = [
    "build_cli",
    "compile_frames",
    "default_gallery_dir",
    "deposit_piece",
    "deposit_piece_status",
    "derive_unique_slug",
    "infer_fallback_title",
    "load_from_path",
    "main",
    "validate_explicit_slug",
]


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
    raw, piece, _ = load_from_path(args.file)
    _, report = preview_moment_overrides(raw, piece, with_whom=args.with_whom, date=args.date)
    for w in report.warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    if not report.ok or (args.strict and report.warnings):
        for e in report.errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    gallery_dir = Path(args.gallery_dir).expanduser() if args.gallery_dir else default_gallery_dir()
    txt_path, manifest_path, entry, wrote = deposit_piece_status(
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
    if not wrote:
        print(
            f"Already in gallery (unchanged): '{safe_echo(str(entry['title']))}' by {byline} -> id={entry['id']}"
        )
        return 0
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
    candidates: list[tuple[Path, str, str]] = []
    source_note = ""

    if gallery_dir.exists():
        with _gallery_lock(gallery_dir):
            pieces, _ = _reconcile_locked(gallery_dir)
        for entry in pieces:
            candidate = gallery_dir / str(entry.get("file", ""))
            if candidate.is_file():
                candidates.append((candidate, str(entry.get("author", "")), str(entry.get("title", ""))))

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
        candidates = [(p, "", "") for p in shuffled_pool]
        source_note = f"  [personal gallery is empty — showing a piece from the {pool_label}]"
    elif args.random:
        random.shuffle(candidates)

    def _try_load(path_obj: Path, manifest_title: str, first_errors: list[str]) -> Piece | None:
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
        if not piece_obj.has_header and manifest_title.strip():
            piece_obj.title = manifest_title.strip()
        return piece_obj

    first_piece: Piece | None = None
    first_idx = -1
    first_errors: list[str] = []
    for idx, (path_obj, _, manifest_title) in enumerate(candidates):
        loaded = _try_load(path_obj, manifest_title, first_errors)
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
        for path_obj, _, manifest_title in rest:
            loaded = _try_load(path_obj, manifest_title, first_errors)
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
    p_dep.add_argument("--with", dest="with_whom", help="Optional human companion name for '# with:' (pass '' with --replace to remove)")
    p_dep.add_argument("--date", help="Optional ISO calendar date YYYY-MM-DD for '# date:' (defaults to today's local date)")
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
