"""The gallery: finding the pieces of text art and reading them.

Pieces are plain text. Our own live in `gallery/`; pieces the user, or an agent of theirs, adds live in the
user's own gallery folder. A piece starts with lines such as `# title: ...`, then `---`, then the art; art
without such lines is shown as it is. One of our own pieces may have a page of the same name beside it, which
is then played instead. A page in the user's folder is never run: what comes from outside is only ever text.
"""
import logging
import os
from pathlib import Path
import re
import sys
import unicodedata

OWN = Path(__file__).resolve().parent.parent / "gallery"
FOLDER = "HOWLBOX_GALLERY_DIR"
ENDINGS = (".howl.txt", ".txt")

# The largest piece, in columns, rows and bytes.
WIDEST, TALLEST, LARGEST = 240, 160, 512 * 1024

HEAD = re.compile(r"#\s*([a-z_-]+)\s*:\s*(.*)", re.I)
FRAME = re.compile(r"===\s*FRAME\b\s*(?:(\d+(?:\.\d+)?)\s*(ms|s))?\s*===\s*", re.I)


def added(platform=sys.platform, environ=os.environ):
    """The folder for pieces the user adds. It need not exist."""
    if environ.get(FOLDER, "").strip():
        return Path(environ[FOLDER].strip()).expanduser()
    if platform == "win32":
        base = Path(environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "Howlbox" / "gallery"


def _width(sign):
    """How many columns a character takes: most one, Chinese and the like two, one that only changes another none."""
    if unicodedata.category(sign) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(sign) in "WF" else 1


def columns(line):
    return sum(map(_width, line))


def _parts(text):
    """The header's facts and the lines of the art. Lines that merely look like a header belong to the art."""
    lines, facts = text.split("\n"), {}
    for at, line in enumerate(lines):
        if line.strip() == "---":
            return facts, lines[at + 1:]
        found = HEAD.fullmatch(line.strip())
        if not found and line.strip():
            break
        if found:
            facts[found[1].lower()] = found[2].strip()
    return {}, lines


def _frames(lines):
    """The art as frames, each with how long it is held, in milliseconds, or None where the piece does not say."""
    frames = []
    for line in lines:
        mark = FRAME.fullmatch(line.strip())
        if mark:
            hold = round(float(mark[1]) * (1000 if mark[2].lower() == "s" else 1)) if mark[1] else None
            frames.append({"lines": [], "hold": hold})
        else:
            if not frames:
                frames.append({"lines": [], "hold": None})
            frames[-1]["lines"].append(line.rstrip())
    for frame in frames:
        while frame["lines"] and not frame["lines"][-1]:
            frame["lines"].pop()
    return [frame for frame in frames if frame["lines"]]


def _read(path, name):
    """One piece. Raises ValueError, saying why, for what cannot be drawn."""
    with path.open("rb") as file:
        data = file.read(LARGEST + 1)
    if len(data) > LARGEST:
        raise ValueError("too large a file")
    text = data.decode("utf-8-sig").replace("\r\n", "\n").expandtabs(4)
    if any(unicodedata.category(sign) == "Cc" and sign != "\n" for sign in text):
        raise ValueError("control characters")
    facts, lines = _parts(text)
    frames = _frames(lines)
    if not frames:
        raise ValueError("nothing to draw")
    cols = max(columns(line) for frame in frames for line in frame["lines"])
    rows = max(len(frame["lines"]) for frame in frames)
    if cols > WIDEST or rows > TALLEST:
        raise ValueError(f"{cols} by {rows} characters, the most is {WIDEST} by {TALLEST}")
    return {"id": name, "title": facts.get("title") or re.sub(r"[-_]+", " ", name), "author": facts.get("author", ""),
            "mode": facts.get("mode", "").lower(), "palette": facts.get("palette", "").lower(),
            "wake": facts.get("wake", "").lower(), "epigraph": facts.get("epigraph", ""), "note": facts.get("note", ""),
            "frames": frames, "cols": cols, "rows": rows,
            "wide": "".join(sorted(sign for sign in set(text) if _width(sign) == 2)), "page": None, "still": False}


def _files(folder):
    try:
        return sorted(folder.iterdir()) if folder.is_dir() else []
    except OSError as error:
        logging.warning("A gallery folder could not be listed: %s", type(error).__name__)
        return []


def gallery(own, more=None):
    """Every piece that can be shown, our own first. One that cannot is left out, and the log says why."""
    pieces = {}
    for folder in filter(None, (own, more)):
        for path in _files(folder):
            ending = next((ending for ending in ENDINGS if path.name.lower().endswith(ending)), None)
            if ending is None or path.name.startswith("."):
                continue
            name = path.name[:-len(ending)]
            try:
                piece = _read(path, name)
            except (OSError, ValueError, OverflowError) as error:
                why = "not text" if isinstance(error, UnicodeError) else error if isinstance(error, ValueError) else type(error).__name__
                logging.warning("Piece %s left out: %s", path.name, why)
                continue
            page = path.with_name(name + ".html")
            if folder == own and page.is_file():
                # A page without a script does not move, and cannot say that it has come to rest.
                piece["page"], piece["still"] = page.as_uri(), b"<script" not in page.read_bytes().lower()
            while piece["id"] in pieces:
                piece["id"] += "+"
            pieces[piece["id"]] = piece
    return list(pieces.values())
