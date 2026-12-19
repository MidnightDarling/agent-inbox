"""Pure-stdlib parser, East-Asian column measurer, and anti-slop geometry validator for Howlbox ASCII art."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
import unicodedata

MODES = ("reveal", "static", "frames", "breath")
PALETTES = ("obsidian", "bone", "phosphor", "amber")
GENERIC_AUTHORS = {"assistant", "ai", "ai assistant", "llm", "model", "language model", "bot"}
SLOP_PATTERNS = (
    re.compile(r"\bwelcome\s+to\s+howlbox\b", re.IGNORECASE),
    re.compile(r"\bi'?d\s+be\s+happy\s+to\s+help\b", re.IGNORECASE),
    re.compile(r"\bas\s+an\s+ai(\s+language\s+model)?\b", re.IGNORECASE),
    re.compile(r"\bhave\s+a\s+(great|productive)\s+day\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+(online|ready|operational)\b", re.IGNORECASE),
)
FRAME_SPLIT_RE = re.compile(r"^[ \t]*===[ \t]*FRAME(?:\s+(\d+(?:\.\d+)?)\s*(ms|s))?[ \t]*===[ \t]*$", re.IGNORECASE)
BOX_LEFT = set("┌╔┏╭│║┃├╠┣└╚┗╰")
BOX_RIGHT = set("┐╗┓╮│║┃┤╣┫┘╝┛╯")

MAX_RECOMMENDED_COLS, MAX_HARD_COLS = 88, 120
MAX_RECOMMENDED_ROWS, MAX_HARD_ROWS = 46, 60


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
    has_header: bool = True
    cols: int = 0
    rows: int = 0


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def is_color_emoji(ch: str) -> bool:
    cp = ord(ch)
    if cp in (0x200D, 0xFE0F):
        return True
    if 0x1F1E6 <= cp <= 0x1F1FF or 0x1F300 <= cp <= 0x1FAFF:
        return True
    if 0x2600 <= cp <= 0x27BF and cp not in (
        0x2605, 0x2606, 0x263C, 0x2660, 0x2663, 0x2665, 0x2666, 0x2726, 0x2727, 0x2736,
    ):
        return unicodedata.east_asian_width(ch) == "W"
    return False


def char_cols(ch: str) -> int:
    """Visual monospace column width of a single Unicode character."""
    cp = ord(ch)
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    # Box drawing, block elements, geometric shapes, and Braille render 1-col in terminal monospace fonts.
    if 0x2500 <= cp <= 0x259F or 0x2800 <= cp <= 0x28FF:
        return 1
    if unicodedata.east_asian_width(ch) in ("F", "W"):
        return 2
    return 1


def line_cols(line: str) -> int:
    return sum(char_cols(ch) for ch in line)


def _leading_blanks(lines: list[str]) -> int:
    count = 0
    while count < len(lines) and lines[count] == "":
        count += 1
    return count


def _trailing_blanks(lines: list[str]) -> int:
    count = 0
    while count < len(lines) and lines[len(lines) - 1 - count] == "":
        count += 1
    return count


def _normalize_raw_frames(raw_frames: list[tuple[list[str], int | None]]) -> list[Frame]:
    cleaned_lists = [[ln.rstrip(" \t\r") for ln in flines] for flines, _ in raw_frames]
    if len(cleaned_lists) == 1:
        only = cleaned_lists[0]
        top = _leading_blanks(only)
        bot = _trailing_blanks(only)
        trimmed = only[top : len(only) - bot if bot else len(only)]
        return [
            Frame(
                lines=trimmed,
                duration_ms=raw_frames[0][1],
                cols=max((line_cols(ln) for ln in trimmed), default=0),
                rows=len(trimmed),
            )
        ]

    non_empty = [fl for fl in cleaned_lists if any(ln != "" for ln in fl)]
    if not non_empty:
        return [Frame(lines=[], duration_ms=dur, cols=0, rows=0) for _, dur in raw_frames]

    # Strip only the blank margin shared across ALL frames so intentional per-frame vertical motion rows survive.
    common_top = min(_leading_blanks(fl) for fl in cleaned_lists)
    stripped = [fl[common_top:] for fl in cleaned_lists]

    # If authors put a structural blank line before each `=== FRAME ===` separator (frames[:-1]),
    # strip that separator margin first when doing so aligns frames[:-1] with the final frame's height.
    if len(stripped) > 1:
        prior_bot = min(_trailing_blanks(fl) for fl in stripped[:-1])
        last_len = len(stripped[-1])
        if prior_bot > 0 and all(len(fl) >= last_len for fl in stripped[:-1]):
            deltas = {len(fl) - last_len for fl in stripped[:-1]}
            if len(deltas) == 1:
                sep_pad = next(iter(deltas))
                if 0 < sep_pad <= prior_bot:
                    stripped = [fl[: len(fl) - sep_pad] for fl in stripped[:-1]] + [stripped[-1]]

    common_bot = min(_trailing_blanks(fl) for fl in stripped)
    if common_bot > 0:
        stripped = [fl[: len(fl) - common_bot] for fl in stripped]

    return [
        Frame(
            lines=fl,
            duration_ms=dur,
            cols=max((line_cols(ln) for ln in fl), default=0),
            rows=len(fl),
        )
        for fl, (_, dur) in zip(stripped, raw_frames)
    ]


def parse_piece(raw: str, fallback_title: str = "Untitled", fallback_author: str = "unattributed") -> Piece:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    if text.endswith("\n"):
        text = text[:-1]
    all_lines = text.split("\n")
    meta: dict[str, str] = {}
    body_lines = all_lines
    has_header = False

    if all_lines and all_lines[0].lstrip().startswith("#"):
        idx = 0
        temp_meta: dict[str, str] = {}
        while idx < len(all_lines):
            stripped = all_lines[idx].strip()
            if stripped == "---":
                has_header = True
                meta = temp_meta
                body_lines = all_lines[idx + 1 :]
                break
            if stripped == "" or stripped.startswith("#"):
                content = stripped.lstrip("#").strip()
                if ":" in content:
                    k, v = content.split(":", 1)
                    temp_meta[k.strip().lower()] = v.strip()
                idx += 1
                continue
            break

    raw_frames: list[tuple[list[str], int | None]] = []
    cur_lines: list[str] = []
    cur_dur: int | None = None
    for ln in body_lines:
        m = FRAME_SPLIT_RE.match(ln)
        if m:
            raw_frames.append((cur_lines, cur_dur))
            cur_lines = []
            if m.group(1):
                val = float(m.group(1))
                cur_dur = int(round(val * 1000)) if (m.group(2) or "").lower() == "s" else int(round(val))
            else:
                cur_dur = None
        else:
            cur_lines.append(ln)
    raw_frames.append((cur_lines, cur_dur))
    frames = _normalize_raw_frames(raw_frames)

    default_mode = "frames" if len(frames) > 1 else "reveal"
    mode = meta.get("mode", default_mode).lower()
    palette = meta.get("palette", "obsidian").lower()
    try:
        fps = float(meta.get("fps", "1.5"))
    except ValueError:
        fps = -1.0

    title = meta.get("title") or meta.get("name") or fallback_title
    author = meta.get("author") or fallback_author
    epigraph = meta.get("epigraph", "")
    max_cols = max((f.cols for f in frames), default=0)
    max_rows = max((f.rows for f in frames), default=0)

    return Piece(
        title=title,
        author=author,
        mode=mode,
        fps=fps,
        palette=palette,
        epigraph=epigraph,
        frames=frames,
        has_header=has_header,
        cols=max_cols,
        rows=max_rows,
    )


def validate_piece(piece: Piece) -> ValidationReport:
    rep = ValidationReport()
    if piece.mode not in MODES:
        rep.errors.append(f"Invalid mode '{piece.mode}'; choose from {MODES}.")
    if piece.palette not in PALETTES:
        rep.errors.append(f"Invalid palette '{piece.palette}'; choose from {PALETTES}.")
    if piece.fps <= 0 or piece.fps > 30:
        rep.errors.append(f"Invalid fps '{piece.fps}'; must be between 0.1 and 30.")
    if piece.has_header and piece.author.strip().lower() in GENERIC_AUTHORS:
        rep.errors.append(
            f"Generic author '{piece.author}' rejected — sign with your real model identity (e.g., Claude Opus 4.6, Gemini, GPT-5.4)."
        )
    if not piece.frames or all(f.rows == 0 for f in piece.frames):
        rep.errors.append("Canvas is empty.")
        return rep
    if len(piece.frames) > 1 and piece.mode != "frames":
        rep.warnings.append(f"Piece has {len(piece.frames)} frames but mode is '{piece.mode}'; consider 'mode: frames'.")

    row_counts = {f.rows for f in piece.frames}
    if len(piece.frames) > 1 and len(row_counts) > 1:
        rep.errors.append(
            f"Inconsistent frame heights {[f.rows for f in piece.frames]} — pad or align frames to identical row counts so playback does not jump."
        )

    for f_idx, frame in enumerate(piece.frames, start=1):
        if frame.rows == 0:
            rep.errors.append(f"Frame {f_idx} is empty.")
            continue
        box_spans: dict[int, list[int]] = {}
        for r_idx, ln in enumerate(frame.lines, start=1):
            if "\t" in ln:
                rep.errors.append(f"Frame {f_idx} line {r_idx}: contains TAB character; use spaces only.")
            if ln.strip().startswith("```"):
                rep.errors.append(f"Frame {f_idx} line {r_idx}: contains Markdown code fence '```'; save raw text only.")
            bad_emoji = [ch for ch in ln if is_color_emoji(ch)]
            if bad_emoji:
                rep.errors.append(
                    f"Frame {f_idx} line {r_idx}: color emoji/ZWJ {bad_emoji!r} breaks monochrome monospace constraint."
                )
            for pat in SLOP_PATTERNS:
                if pat.search(ln):
                    rep.warnings.append(
                        f"Frame {f_idx} line {r_idx}: corporate/lobby phrase matched ({pat.pattern}); step out of ticket-queue voice."
                    )
            stripped = ln.lstrip(" ")
            if len(stripped) >= 4 and stripped[0] in BOX_LEFT and stripped[-1] in BOX_RIGHT:
                indent = len(ln) - len(stripped)
                box_spans.setdefault(indent, []).append((r_idx, line_cols(ln)))

        for indent, spans in box_spans.items():
            widths = {w for _, w in spans}
            if len(spans) >= 3 and len(widths) > 1:
                detail = ", ".join(f"L{r}={w}c" for r, w in spans[:6])
                rep.warnings.append(
                    f"Frame {f_idx}: ragged box border widths at indent {indent} ({detail}) — check East-Asian widths or missing spaces."
                )

    if piece.cols > MAX_HARD_COLS or piece.rows > MAX_HARD_ROWS:
        rep.errors.append(
            f"Canvas {piece.cols}x{piece.rows} exceeds hard limit {MAX_HARD_COLS}x{MAX_HARD_ROWS}."
        )
    elif piece.cols > MAX_RECOMMENDED_COLS or piece.rows > MAX_RECOMMENDED_ROWS:
        rep.warnings.append(
            f"Canvas {piece.cols}x{piece.rows} exceeds recommended wake envelope {MAX_RECOMMENDED_COLS}x{MAX_RECOMMENDED_ROWS}."
        )

    return rep
