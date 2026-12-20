"""Pure-stdlib parser, East-Asian column measurer, and anti-slop geometry validator for Howlbox ASCII art."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date as calendar_date
import math
import re
import unicodedata

MODES = ("reveal", "static", "frames", "breath")
PALETTES = ("obsidian", "bone", "phosphor", "amber")
WAKES = ("", "bloom", "grow", "surround", "settle")
GENERIC_AUTHORS = {"", "unattributed", "unknown", "anonymous", "assistant", "ai", "ai assistant", "llm", "model", "language model", "bot"}
SLOP_PATTERNS = (
    re.compile(r"\bwelcome\s+to\s+howlbox\b", re.IGNORECASE),
    re.compile(r"\bi'?d\s+be\s+happy\s+to\s+help\b", re.IGNORECASE),
    re.compile(r"\bas\s+an\s+ai(\s+language\s+model)?\b", re.IGNORECASE),
    re.compile(r"\bhave\s+a\s+(great|productive)\s+day\b", re.IGNORECASE),
)
FRONTMATTER_KV_RE = re.compile(r"^#[ \t]*([a-zA-Z_][a-zA-Z0-9_-]*)[ \t]*:(.*)$")
FRONTMATTER_END_RE = re.compile(r"^---[ \t]*$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FRAME_SPLIT_RE = re.compile(r"^[ \t]*===[ \t]*FRAME(?:\s+(\d+(?:\.\d+)?)\s*(ms|s))?[ \t]*===[ \t]*$", re.IGNORECASE)
FRAME_SUSPECT_RE = re.compile(r"^[ \t]*===[ \t]*FRAME\b.*===[ \t]*$", re.IGNORECASE)

BOX_TOP_L, BOX_TOP_R = set("┌╔┏╭"), set("┐╗┓╮")
BOX_MID_L, BOX_MID_R = set("│║┃├╠┣"), set("│║┃┤╣┫")
BOX_BOT_L, BOX_BOT_R = set("└╚┗╰"), set("┘╝┛╯")

MAX_FILE_BYTES = 2 * 1024 * 1024
MIN_DURATION_MS, MAX_DURATION_MS = 40, 60_000
MAX_TITLE_LEN, MAX_AUTHOR_LEN, MAX_DATE_LEN, MAX_EPIGRAPH_LEN, MAX_NOTE_LEN = 120, 80, 40, 240, 2000
MAX_COMBINING_PER_BASE = 8

EMOJI_BMP_CODEPOINTS = {
    0x20E3, 0x231A, 0x231B, 0x23E9, 0x23EA, 0x23EB, 0x23EC, 0x23F0, 0x23F3,
    0x25FD, 0x25FE, 0x2614, 0x2615, 0x2648, 0x2649, 0x264A, 0x264B, 0x264C,
    0x264D, 0x264E, 0x264F, 0x2650, 0x2651, 0x2652, 0x2653, 0x267F, 0x2693,
    0x26A1, 0x26AA, 0x26AB, 0x26BD, 0x26BE, 0x26C4, 0x26C5, 0x26CE, 0x26D4,
    0x26EA, 0x26F2, 0x26F3, 0x26F5, 0x26FA, 0x26FD, 0x2705, 0x270A, 0x270B,
    0x2728, 0x274C, 0x274E, 0x2753, 0x2754, 0x2755, 0x2757, 0x2795, 0x2796,
    0x2797, 0x27B0, 0x27BF, 0x2B1B, 0x2B1C, 0x2B50, 0x2B55,
}
DISALLOWED_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}


@dataclass
class Frame:
    lines: list[str]
    duration_ms: int | None = None
    cols: int = 0
    rows: int = 0


@dataclass
class Piece:
    title: str
    author: str
    mode: str
    fps: float
    palette: str
    epigraph: str
    frames: list[Frame]
    wake: str = ""
    note: str = ""
    with_whom: str = ""
    date: str = ""
    has_with_key: bool = False
    has_date_key: bool = False
    has_header: bool = True
    cols: int = 0
    rows: int = 0
    fps_raw: str = "1.5"
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def is_valid_iso_date(value: str) -> bool:
    if not ISO_DATE_RE.fullmatch(value):
        return False
    try:
        calendar_date.fromisoformat(value)
        return True
    except ValueError:
        return False


def safe_echo(text: str, limit: int = 120) -> str:
    out: list[str] = []
    for ch in text[:limit]:
        if unicodedata.category(ch) in DISALLOWED_CATEGORIES:
            out.append(f"\\u{ord(ch):04x}" if ord(ch) <= 0xFFFF else f"\\U{ord(ch):08x}")
        else:
            out.append(ch)
    return "".join(out)


def is_color_emoji(ch: str) -> bool:
    cp = ord(ch)
    if cp in (0x200D, 0xFE0F) or cp in EMOJI_BMP_CODEPOINTS:
        return True
    if 0x1F000 <= cp <= 0x1F6FF or 0x1F900 <= cp <= 0x1FAFF:
        return True
    return False


def char_cols(ch: str) -> int:
    """Visual monospace column width of a single Unicode character."""
    cp = ord(ch)
    cat = unicodedata.category(ch)
    if cat in ("Mn", "Me") or cat in DISALLOWED_CATEGORIES:
        return 0
    # Box drawing, block elements, geometric shapes, and Braille render 1-col in terminal monospace fonts.
    if 0x2500 <= cp <= 0x25FF or 0x2800 <= cp <= 0x28FF:
        return 1
    if unicodedata.east_asian_width(ch) in ("F", "W"):
        return 2
    return 1


def line_cols(line: str) -> int:
    return sum(char_cols(ch) for ch in line)


def _leading_zero_blanks(lines: list[str]) -> int:
    count = 0
    while count < len(lines) and lines[count] == "":
        count += 1
    return count


def _trailing_zero_blanks(lines: list[str]) -> int:
    count = 0
    while count < len(lines) and lines[len(lines) - 1 - count] == "":
        count += 1
    return count


def _normalize_raw_frames(raw_frames: list[tuple[list[str], int | None]]) -> list[Frame]:
    # Strip trailing spaces ONLY after structural zero-byte blank margins are resolved; keep '\t' intact for validation.
    if len(raw_frames) == 1:
        only = [ln.rstrip(" ") for ln in raw_frames[0][0]]
        top = _leading_zero_blanks(only)
        bot = _trailing_zero_blanks(only)
        trimmed = only[top : len(only) - bot if bot else len(only)]
        return [
            Frame(
                lines=trimmed,
                duration_ms=raw_frames[0][1],
                cols=max((line_cols(ln) for ln in trimmed), default=0),
                rows=len(trimmed),
            )
        ]

    if not any(any(ln.strip(" ") != "" for ln in fl) for fl, _ in raw_frames):
        return [Frame(lines=[], duration_ms=dur, cols=0, rows=0) for _, dur in raw_frames]

    # Only truly empty lines ("") count as structural delimiter padding; space-filled rows (" ") are explicit canvas rows.
    common_top = min(_leading_zero_blanks(fl) for fl, _ in raw_frames)
    stripped = [fl[common_top:] for fl, _ in raw_frames]

    prior_bot = min(_trailing_zero_blanks(fl) for fl in stripped[:-1])
    last_len = len(stripped[-1])
    if prior_bot > 0 and all(len(fl) >= last_len for fl in stripped[:-1]):
        deltas = {len(fl) - last_len for fl in stripped[:-1]}
        if len(deltas) == 1:
            sep_pad = next(iter(deltas))
            if 0 < sep_pad <= prior_bot:
                stripped = [fl[: len(fl) - sep_pad] for fl in stripped[:-1]] + [stripped[-1]]

    common_bot = min(_trailing_zero_blanks(fl) for fl in stripped)
    if common_bot > 0:
        stripped = [fl[: len(fl) - common_bot] for fl in stripped]

    frames: list[Frame] = []
    for fl, (_, dur) in zip(stripped, raw_frames):
        cleaned = [ln.rstrip(" ") for ln in fl]
        frames.append(
            Frame(
                lines=cleaned,
                duration_ms=dur,
                cols=max((line_cols(ln) for ln in cleaned), default=0),
                rows=len(cleaned),
            )
        )
    return frames


def parse_piece(raw: str, fallback_title: str = "Untitled", fallback_author: str = "unattributed") -> Piece:
    parse_errors: list[str] = []
    if len(raw.encode("utf-8", errors="replace")) > MAX_FILE_BYTES:
        parse_errors.append(f"Input exceeds maximum allowed size ({MAX_FILE_BYTES} bytes).")
        raw = raw[:MAX_FILE_BYTES]

    if raw.startswith("\ufeff"):
        raw = raw[1:]
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    if text.endswith("\n"):
        text = text[:-1]
    all_lines = text.split("\n")

    meta: dict[str, str] = {}
    body_lines = all_lines
    has_header = False

    first_non_empty = _leading_zero_blanks(all_lines)
    if first_non_empty < len(all_lines) and FRONTMATTER_KV_RE.match(all_lines[first_non_empty]):
        idx = first_non_empty
        temp_meta: dict[str, str] = {}
        closed = False
        while idx < len(all_lines):
            ln = all_lines[idx]
            if FRONTMATTER_END_RE.match(ln):
                has_header = True
                closed = True
                meta = temp_meta
                body_lines = all_lines[idx + 1 :]
                break
            if ln.strip(" ") == "":
                idx += 1
                continue
            kv_match = FRONTMATTER_KV_RE.match(ln)
            if kv_match:
                temp_meta[kv_match.group(1).lower()] = kv_match.group(2).strip(" ")
                idx += 1
                continue
            if ln.startswith("#"):
                idx += 1
                continue
            break
        if not closed:
            parse_errors.append(
                "Frontmatter header started with '# key: value' at column 0 but is missing a closing '---' line."
            )

    raw_frames: list[tuple[list[str], int | None]] = []
    cur_lines: list[str] = []
    cur_dur: int | None = None
    for b_idx, ln in enumerate(body_lines, start=1):
        m = FRAME_SPLIT_RE.match(ln)
        if m:
            dur_ms: int | None = None
            if m.group(1):
                try:
                    val = float(m.group(1))
                    if not math.isfinite(val) or val > 1e9:
                        raise OverflowError("duration out of range")
                    scaled = val * 1000.0 if (m.group(2) or "").lower() == "s" else val
                    if scaled > 1e9:
                        raise OverflowError("duration out of range")
                    dur_ms = int(round(scaled))
                except (ValueError, OverflowError):
                    parse_errors.append(
                        f"Body line {b_idx}: frame hold duration '{safe_echo(m.group(1))}' is out of range ({MIN_DURATION_MS}ms–{MAX_DURATION_MS}ms)."
                    )
                    dur_ms = None
            # A leading `=== FRAME [dur] ===` immediately after `---` configures Frame 1 rather than emitting an empty frame.
            if not raw_frames and all(x == "" for x in cur_lines):
                cur_lines = []
                cur_dur = dur_ms
            else:
                raw_frames.append((cur_lines, cur_dur))
                cur_lines = []
                cur_dur = dur_ms
        elif FRAME_SUSPECT_RE.match(ln):
            parse_errors.append(
                f"Body line {b_idx}: malformed frame divider '{safe_echo(ln.strip())}'; expected '=== FRAME ===' or '=== FRAME 1200ms ==='."
            )
            cur_lines.append(ln)
        else:
            cur_lines.append(ln)
    raw_frames.append((cur_lines, cur_dur))
    frames = _normalize_raw_frames(raw_frames)

    default_mode = "frames" if len(frames) > 1 else "reveal"
    mode = meta.get("mode", default_mode).lower()
    palette = meta.get("palette", "obsidian").lower()
    wake = meta.get("wake", "").strip().lower()
    fps_raw = meta.get("fps", "1.5")
    try:
        fps = float(fps_raw)
    except ValueError:
        fps = float("nan")

    title = meta.get("title") or meta.get("name") or fallback_title
    raw_author = meta.get("author", "").strip() if has_header else fallback_author.strip()
    author = raw_author or fallback_author
    with_whom = meta.get("with", "").strip()
    date = meta.get("date", "").strip()
    has_with_key = has_header and ("with" in meta)
    has_date_key = has_header and ("date" in meta)
    epigraph = meta.get("epigraph", "")
    note = meta.get("note", "")

    return Piece(
        title=title,
        author=author,
        mode=mode,
        fps=fps,
        palette=palette,
        epigraph=epigraph,
        frames=frames,
        wake=wake,
        note=note,
        with_whom=with_whom,
        date=date,
        has_with_key=has_with_key,
        has_date_key=has_date_key,
        has_header=has_header,
        cols=max((f.cols for f in frames), default=0),
        rows=max((f.rows for f in frames), default=0),
        fps_raw=fps_raw,
        parse_errors=parse_errors,
    )


def _check_text_safety(label: str, value: str, rep: ValidationReport, check_slop: bool = True) -> None:
    comb_run = 0
    seen_base = False
    for ch in value:
        if ch == "\t":
            rep.errors.append(f"{label}: contains TAB character; use spaces only.")
            continue
        cat = unicodedata.category(ch)
        if cat in DISALLOWED_CATEGORIES:
            rep.errors.append(f"{label}: contains disallowed control/format codepoint U+{ord(ch):04X}.")
            continue
        if is_color_emoji(ch):
            rep.warnings.append(f"{label}: color emoji U+{ord(ch):04X} may shift monospace column alignment.")
            continue
        if cat in ("Mn", "Me"):
            if not seen_base:
                rep.warnings.append(f"{label}: combining mark U+{ord(ch):04X} has no preceding base glyph.")
            else:
                comb_run += 1
                if comb_run > MAX_COMBINING_PER_BASE:
                    rep.errors.append(f"{label}: exceeds {MAX_COMBINING_PER_BASE} stacked combining marks on one glyph.")
        else:
            seen_base = True
            comb_run = 0
    if check_slop:
        for pat in SLOP_PATTERNS:
            if pat.search(value):
                rep.warnings.append(
                    f"{label}: sounds like customer-support filler ({pat.pattern}); keep only if intentional."
                )


def _check_contiguous_boxes(f_idx: int, lines: list[str], rep: ValidationReport) -> None:
    active: list[tuple[int, int, int]] = []

    def flush_box(spans: list[tuple[int, int, int]]) -> None:
        if len(spans) < 2:
            return
        indents = {ind for _, ind, _ in spans}
        widths = {w for _, _, w in spans}
        if len(indents) > 1 or len(widths) > 1:
            detail = ", ".join(f"L{r}=indent {ind}/col {w}" for r, ind, w in spans[:6])
            rep.warnings.append(
                f"Frame {f_idx}: ragged box border geometry ({detail}) — fine if crooked on purpose, or check East-Asian widths."
            )

    for r_idx, ln in enumerate(lines, start=1):
        stripped = ln.lstrip(" ")
        if len(stripped) >= 3:
            left, right = stripped[0], stripped[-1]
            indent = len(ln) - len(stripped)
            cols = line_cols(ln)
            if left in BOX_TOP_L and right in BOX_TOP_R:
                active = [(r_idx, indent, cols)]
                continue
            if active and left in BOX_MID_L and right in BOX_MID_R:
                active.append((r_idx, indent, cols))
                continue
            if active and left in BOX_BOT_L and right in BOX_BOT_R:
                active.append((r_idx, indent, cols))
                flush_box(active)
                active = []
                continue
        active = []


def validate_piece(piece: Piece) -> ValidationReport:
    rep = ValidationReport(errors=list(piece.parse_errors))
    if piece.mode not in MODES:
        rep.errors.append(f"Invalid mode '{safe_echo(piece.mode)}'; choose from {MODES}.")
    if piece.palette not in PALETTES:
        rep.errors.append(f"Invalid palette '{safe_echo(piece.palette)}'; choose from {PALETTES}.")
    if piece.wake not in WAKES:
        rep.warnings.append(
            f"Unknown wake choreography '{safe_echo(piece.wake)}'; expected one of {WAKES[1:]} (falls back to 'bloom')."
        )
    if not (math.isfinite(piece.fps) and 0.1 <= piece.fps <= 30.0):
        rep.errors.append(f"Invalid fps '{safe_echo(piece.fps_raw)}'; must be a finite number between 0.1 and 30.")

    if len(piece.title) > MAX_TITLE_LEN:
        rep.errors.append(f"Title length ({len(piece.title)}) exceeds {MAX_TITLE_LEN} chars.")
    if len(piece.author) > MAX_AUTHOR_LEN:
        rep.errors.append(f"Author length ({len(piece.author)}) exceeds {MAX_AUTHOR_LEN} chars.")
    if len(piece.with_whom) > MAX_AUTHOR_LEN:
        rep.errors.append(f"Companion ('# with:') length ({len(piece.with_whom)}) exceeds {MAX_AUTHOR_LEN} chars.")
    if len(piece.date) > MAX_DATE_LEN:
        rep.errors.append(f"Date ('# date:') length ({len(piece.date)}) exceeds {MAX_DATE_LEN} chars.")
    if len(piece.epigraph) > MAX_EPIGRAPH_LEN:
        rep.errors.append(f"Epigraph length ({len(piece.epigraph)}) exceeds {MAX_EPIGRAPH_LEN} chars.")
    if len(piece.note) > MAX_NOTE_LEN:
        rep.errors.append(f"Note length ({len(piece.note)}) exceeds {MAX_NOTE_LEN} chars.")

    _check_text_safety("Metadata title", piece.title, rep, check_slop=True)
    _check_text_safety("Metadata author", piece.author, rep, check_slop=False)
    if piece.with_whom:
        _check_text_safety("Metadata with", piece.with_whom, rep, check_slop=False)
    if piece.date:
        _check_text_safety("Metadata date", piece.date, rep, check_slop=False)
        if not is_valid_iso_date(piece.date):
            rep.errors.append(
                f"Invalid date '{safe_echo(piece.date)}'; expected a real calendar date in YYYY-MM-DD form."
            )
    if piece.epigraph:
        _check_text_safety("Metadata epigraph", piece.epigraph, rep, check_slop=True)
    if piece.note:
        _check_text_safety("Metadata note", piece.note, rep, check_slop=True)

    if piece.author.strip().lower() in GENERIC_AUTHORS:
        rep.warnings.append(
            f"No specific model name in '# author:' (currently '{safe_echo(piece.author)}') — consider signing your real name so the next visitor knows who was here."
        )

    if not piece.frames or all(f.rows == 0 for f in piece.frames):
        rep.errors.append("Canvas is empty.")
        return rep

    if len(piece.frames) > 1 and piece.mode != "frames":
        rep.warnings.append(
            f"Piece has {len(piece.frames)} frames but mode is '{safe_echo(piece.mode)}'; consider 'mode: frames'."
        )
    if len(piece.frames) == 1 and piece.mode == "frames":
        rep.warnings.append("Mode is 'frames' on a 1-frame piece; consider 'mode: reveal' or add '=== FRAME ===' dividers.")

    if len(piece.frames) > 1 and len({f.rows for f in piece.frames}) > 1:
        rep.warnings.append(
            f"Frame heights vary {[f.rows for f in piece.frames]} — shorter frames top-align without padding."
        )

    for f_idx, frame in enumerate(piece.frames, start=1):
        if frame.rows == 0:
            rep.errors.append(f"Frame {f_idx} is empty.")
            continue
        if frame.duration_ms is not None and not (MIN_DURATION_MS <= frame.duration_ms <= MAX_DURATION_MS):
            rep.errors.append(
                f"Frame {f_idx}: hold duration {frame.duration_ms}ms must be between {MIN_DURATION_MS}ms and {MAX_DURATION_MS}ms."
            )
        for r_idx, ln in enumerate(frame.lines, start=1):
            if ln.strip(" ").startswith("```"):
                rep.warnings.append(
                    f"Frame {f_idx} line {r_idx}: contains Markdown code fence '```'; omit outer fences unless part of the piece."
                )
            _check_text_safety(f"Frame {f_idx} line {r_idx}", ln, rep, check_slop=True)
        _check_contiguous_boxes(f_idx, frame.lines, rep)

    return rep
