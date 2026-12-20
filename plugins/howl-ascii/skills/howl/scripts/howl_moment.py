"""Moment-metadata helpers: local calendar dates, byte-preserving header stamping, legacy gallery fallback, and duplicate matching."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from howl_parser import (
    FRONTMATTER_END_RE,
    FRONTMATTER_KV_RE,
    Piece,
    ValidationReport,
    is_valid_iso_date,
    parse_piece,
    safe_echo,
    validate_piece,
)


def local_today_iso() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d")


def mtime_local_date(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone().strftime("%Y-%m-%d")
    except OSError:
        return ""


def mtime_utc_iso(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OSError:
        return ""


def iso_ts_to_local_date(ts: str) -> str:
    text = ts.strip()
    if not text:
        return ""
    if is_valid_iso_date(text[:10]) and len(text) == 10:
        return text
    try:
        normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is not None:
            dt = dt.astimezone()
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return text[:10] if is_valid_iso_date(text[:10]) else ""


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


def _remove_header_kv(header_lines: list[str], key: str) -> list[str]:
    out: list[str] = []
    for ln in header_lines:
        m = FRONTMATTER_KV_RE.match(ln)
        if m and m.group(1).lower() == key:
            continue
        out.append(ln)
    return out


def _ensure_leading_header_kv(header_lines: list[str], fallback_title: str) -> list[str]:
    """Keep a '# key: value' line on the first non-empty row so parse_piece never demotes frontmatter to art body."""
    first_non_empty = next((i for i, ln in enumerate(header_lines) if ln != ""), None)
    if first_non_empty is None:
        return [f"# title: {fallback_title}"]
    if FRONTMATTER_KV_RE.match(header_lines[first_non_empty]):
        return header_lines
    first_kv = next((i for i, ln in enumerate(header_lines) if FRONTMATTER_KV_RE.match(ln)), None)
    if first_kv is None:
        return [
            *header_lines[:first_non_empty],
            f"# title: {fallback_title}",
            *header_lines[first_non_empty:],
        ]
    kv_line = header_lines[first_kv]
    rest = header_lines[:first_kv] + header_lines[first_kv + 1 :]
    return [*rest[:first_non_empty], kv_line, *rest[first_non_empty:]]


def normalize_raw_text(raw: str) -> str:
    cleaned = raw[1:] if raw.startswith("\ufeff") else raw
    return cleaned.replace("\r\n", "\n").replace("\r", "\n")


def split_header_and_body(cleaned: str, has_header: bool) -> tuple[list[str], str, str] | None:
    """Split header lines, closing '---' line, and exact untouched body substring below it."""
    if not has_header:
        return None
    pos = 0
    header_lines: list[str] = []
    while pos <= len(cleaned):
        nl = cleaned.find("\n", pos)
        if nl == -1:
            line = cleaned[pos:]
            rest = ""
            next_pos = len(cleaned) + 1
        else:
            line = cleaned[pos:nl]
            rest = cleaned[nl + 1 :]
            next_pos = nl + 1
        if FRONTMATTER_END_RE.match(line):
            return header_lines, line, rest
        header_lines.append(line)
        pos = next_pos
    return None


def stamp_header_fields(
    raw: str,
    piece: Piece,
    *,
    target_with: str | None = None,
    target_date: str = "",
) -> str:
    """Update '# with:' / '# date:' in header while preserving the art body below '---' byte for byte."""
    cleaned = normalize_raw_text(raw)
    split = split_header_and_body(cleaned, piece.has_header)
    if split is not None:
        header_lines, divider_line, body_after = split
        changed = False
        if target_with is not None:
            header_lines = _upsert_header_kv(header_lines, "with", target_with) if target_with else _remove_header_kv(header_lines, "with")
            header_lines = _ensure_leading_header_kv(header_lines, piece.title)
            changed = True
        elif piece.has_with_key and not piece.with_whom:
            header_lines = _remove_header_kv(header_lines, "with")
            header_lines = _ensure_leading_header_kv(header_lines, piece.title)
            changed = True
        if target_date:
            header_lines = _upsert_header_kv(header_lines, "date", target_date)
            header_lines = _ensure_leading_header_kv(header_lines, piece.title)
            changed = True
        if not changed:
            return cleaned if cleaned.endswith("\n") else cleaned + "\n"
        if body_after and not body_after.endswith("\n"):
            body_after = body_after + "\n"
        return "\n".join(header_lines) + "\n" + divider_line + "\n" + body_after

    if (target_with is not None and target_with != "") or target_date:
        header_lines = [f"# title: {piece.title}"]
        if piece.author and piece.author != "unattributed":
            header_lines.append(f"# author: {piece.author}")
        if target_with:
            header_lines.append(f"# with: {target_with}")
        if target_date:
            header_lines.append(f"# date: {target_date}")
        header_lines.append("---")
        body = cleaned if cleaned.endswith("\n") else cleaned + "\n"
        return "\n".join(header_lines) + "\n" + body

    return cleaned if cleaned.endswith("\n") else cleaned + "\n"


def extract_art_body(raw: str, has_header: bool) -> str:
    cleaned = normalize_raw_text(raw)
    split = split_header_and_body(cleaned, has_header)
    body = split[2] if split is not None else cleaned
    return body if (not body or body.endswith("\n")) else body + "\n"


def preview_moment_overrides(
    raw: str,
    piece: Piece,
    *,
    with_whom: str | None = None,
    date: str | None = None,
) -> tuple[Piece, ValidationReport]:
    for label, val in (("--with", with_whom), ("--date", date)):
        if val is not None and ("\n" in val or "\r" in val):
            raise ValueError(f"Invalid {label}: value must be a single line.")
    cli_with = with_whom.strip() if with_whom is not None else ""
    cli_date = date.strip() if date is not None else ""
    if cli_date and not is_valid_iso_date(cli_date):
        raise ValueError(f"Invalid --date '{safe_echo(cli_date)}'; expected a real calendar date in YYYY-MM-DD form.")
    preview_raw = stamp_header_fields(
        raw,
        piece,
        target_with=cli_with if with_whom is not None else None,
        target_date=cli_date,
    )
    preview_piece = parse_piece(preview_raw, fallback_title=piece.title, fallback_author=piece.author)
    if piece.parse_errors:
        seen_errs = set(piece.parse_errors)
        preview_piece.parse_errors = [
            *piece.parse_errors,
            *(e for e in preview_piece.parse_errors if e not in seen_errs),
        ]
    if piece.has_header and not preview_piece.has_header:
        raise ValueError("Frontmatter header could not be preserved after applying moment overrides.")
    return preview_piece, validate_piece(preview_piece)


def resolve_prior_moment(
    prior_entry: dict[str, object] | None,
    prior_path: Path | None,
    now_iso: str,
    today_local: str,
    loader: Callable[[str], tuple[str, Piece, ValidationReport]],
) -> tuple[str, str, str]:
    """Return (prior_with, prior_date, created_iso) for an existing gallery piece, including pre-#28 galleries."""
    if prior_entry is None and (prior_path is None or not prior_path.is_file()):
        return "", "", now_iso

    prior_disk_piece: Piece | None = None
    if prior_path is not None and prior_path.is_file():
        try:
            _, prior_disk_piece, _ = loader(str(prior_path))
        except (OSError, UnicodeDecodeError, ValueError):
            prior_disk_piece = None

    prior_with = str(prior_entry.get("with", "")).strip() if prior_entry else ""
    if not prior_with and prior_disk_piece is not None:
        prior_with = prior_disk_piece.with_whom
    if "\n" in prior_with or "\r" in prior_with:
        prior_with = prior_with.splitlines()[0].strip()

    entry_date = str(prior_entry.get("date", "")).strip() if prior_entry else ""
    disk_header_date = prior_disk_piece.date if prior_disk_piece is not None else ""
    disk_mtime_date = mtime_local_date(prior_path) if (prior_path is not None and prior_path.is_file()) else ""
    entry_ts_date = (
        iso_ts_to_local_date(str(prior_entry.get("created_at") or prior_entry.get("updated_at") or ""))
        if prior_entry
        else ""
    )
    prior_date = next(
        (d for d in (entry_date, disk_header_date, disk_mtime_date, entry_ts_date) if is_valid_iso_date(d)),
        today_local,
    )

    entry_created = str(prior_entry.get("created_at", "")).strip() if prior_entry else ""
    disk_created = mtime_utc_iso(prior_path) if (prior_path is not None and prior_path.is_file()) else ""
    entry_updated = str(prior_entry.get("updated_at", "")).strip() if prior_entry else ""
    created_iso = entry_created or disk_created or entry_updated or now_iso
    return prior_with, prior_date, created_iso


def _header_signature(
    header_lines: list[str],
    *,
    ignore_date: bool = False,
    ignore_with: bool = False,
) -> tuple[dict[str, str], list[str]]:
    kvs: dict[str, str] = {}
    remarks: list[str] = []
    for ln in header_lines:
        if ln.strip(" ") == "":
            continue
        m = FRONTMATTER_KV_RE.match(ln)
        if m:
            k = m.group(1).lower()
            v = m.group(2).strip(" ")
            if k == "date" and ignore_date:
                continue
            if k == "with" and (ignore_with or v == ""):
                continue
            kvs[k] = v
        else:
            remarks.append(ln)
    return kvs, remarks


def find_unchanged_entry(
    raw: str,
    piece: Piece,
    gallery_dir: Path,
    existing_items: list[dict[str, object]],
    *,
    explicit_slug: str | None,
    with_whom: str | None,
    cli_with: str,
    cli_date: str,
    loader: Callable[[str], tuple[str, Piece, ValidationReport]],
) -> tuple[Path, dict[str, object]] | None:
    """Return (existing_path, entry) if an identical piece is already stored in the gallery."""
    incoming_body = extract_art_body(raw, piece.has_header)
    desired_with = cli_with if with_whom is not None else piece.with_whom
    desired_date = cli_date or piece.date
    ignore_with = with_whom is None and not piece.has_with_key
    ignore_date = not bool(desired_date)
    expects_header = piece.has_header or bool(desired_with) or bool(cli_date)

    incoming_sig: tuple[dict[str, str], list[str]] | None = None
    if expects_header:
        preview_raw = stamp_header_fields(
            raw,
            piece,
            target_with=cli_with if with_whom is not None else None,
            target_date=cli_date,
        )
        preview_split = split_header_and_body(normalize_raw_text(preview_raw), True)
        if preview_split is not None:
            incoming_sig = _header_signature(
                preview_split[0],
                ignore_date=ignore_date,
                ignore_with=ignore_with,
            )

    fallback_companion_match: tuple[Path, dict[str, object]] | None = None
    for it in existing_items:
        pid = str(it.get("id", "")).lower()
        if explicit_slug is not None and pid != explicit_slug:
            continue
        fname = str(it.get("file", ""))
        existing_path = gallery_dir / fname
        if not existing_path.is_file():
            continue
        try:
            existing_raw, existing_piece, existing_rep = loader(str(existing_path))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        if not existing_rep.ok:
            continue
        if extract_art_body(existing_raw, existing_piece.has_header) != incoming_body:
            continue

        stored_title = str(it.get("title", "")).strip() or existing_piece.title
        stored_author = str(it.get("author", "")).strip() or existing_piece.author
        if stored_title != piece.title or stored_author != piece.author:
            continue

        if expects_header:
            if not existing_piece.has_header or incoming_sig is None:
                continue
            existing_split = split_header_and_body(normalize_raw_text(existing_raw), True)
            if existing_split is None:
                continue
            existing_sig = _header_signature(
                existing_split[0],
                ignore_date=ignore_date,
                ignore_with=ignore_with,
            )
            if existing_sig != incoming_sig:
                continue
        else:
            if existing_piece.has_header:
                if not ignore_with:
                    continue
                existing_split = split_header_and_body(normalize_raw_text(existing_raw), True)
                if existing_split is None:
                    continue
                raw_kvs, raw_remarks = _header_signature(existing_split[0])
                if raw_remarks or not raw_kvs.get("with") or not set(raw_kvs).issubset({"title", "with", "date"}):
                    continue

        existing_date = existing_piece.date or str(it.get("date", "")).strip()
        if desired_date and desired_date != existing_date:
            continue
        existing_with = existing_piece.with_whom or str(it.get("with", "")).strip()
        if existing_with == desired_with:
            return existing_path, it
        if fallback_companion_match is None:
            fallback_companion_match = (existing_path, it)
    return fallback_companion_match
