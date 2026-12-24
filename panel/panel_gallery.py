"""The gallery: finding the pieces of text art and reading them.

Pieces are plain text. Our own live in `gallery/`; pieces the user, or an agent of theirs, adds live in the
user's own gallery folder. A piece starts with lines such as `# title: ...`, then `---`, then the art; art
without such lines is shown as it is. One of our own pieces may have a page of the same name beside it, which
is then played instead. A page in the user's folder is never run: what comes from outside is only ever text.
"""
import datetime
import functools
import hashlib
import logging
import os
from pathlib import Path
import re
import sys
import threading
import unicodedata

OWN = Path(__file__).resolve().parent.parent / "gallery"
FOLDER = "HOWLBOX_GALLERY_DIR"
ENDINGS = (".howl.txt", ".txt")

# App-memory guard in bytes; columns, rows and frame counts have no upper limit.
LARGEST = 2 * 1024 * 1024
# How long the gallery is searched, in seconds. A folder that does not answer must not hold anything up.
SEARCH = 3
# The frames a second a piece may ask for.
SLOWEST, FASTEST = .1, 30

HEAD = re.compile(r"#\s*([a-z_-]+)\s*:\s*(.*)", re.I)
FRAME = re.compile(r"===\s*FRAME(?:\s+(\d+(?:\.\d+)?)\s*(ms|s))?\s*===", re.I)
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def added(platform=sys.platform, environ=os.environ):
    """The folder for pieces the user adds. It need not exist."""
    if environ.get(FOLDER, "").strip():
        return Path(environ[FOLDER].strip()).expanduser()
    if platform == "win32":
        base = Path(environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        named = environ.get("XDG_DATA_HOME", "").strip()
        base = Path(named) if Path(named).is_absolute() else Path.home() / ".local" / "share"
        # The howl plugin first wrote the name in small letters.
        if not (base / "Howlbox" / "gallery").exists() and (base / "howlbox" / "gallery").exists():
            return base / "howlbox" / "gallery"
    return base / "Howlbox" / "gallery"


@functools.cache
def _width(sign):
    """How many columns a character takes: most one, Chinese and the like two, one that only changes another none.

    Looked up once for each kind: a moving piece holds a million characters, of a few dozen kinds, and a start waits for it."""
    if unicodedata.category(sign) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(sign) in "WF" else 1


def columns(line):
    return len(line) if line.isascii() else sum(map(_width, line))


def _parts(text):
    """The header's facts and the lines of the art. Lines that merely look like a header belong to the art."""
    lines, facts = text.split("\n"), {}
    for at, line in enumerate(lines):
        if line.strip() == "---":
            return facts, lines[at + 1:]
        found = HEAD.fullmatch(line.strip())
        # Once a fact was given, a line with only a remark after its # is passed over.
        if not found and line.strip() and not (facts and line.startswith("#")):
            break
        if found:
            facts[found[1].lower()] = found[2].strip()
    return {}, lines


def _hold(fps):
    """How long a frame is shown at `fps` frames a second, in milliseconds, or None if that makes no sense."""
    try:
        speed = float(fps)
    except ValueError:
        return None
    return round(1000 / speed) if SLOWEST <= speed <= FASTEST else None


def _frames(lines, usual):
    """The art as frames, each with how long it is held, in milliseconds: `usual` where the frame does not say."""
    frames = []
    for line in lines:
        mark = FRAME.fullmatch(line.strip())
        if mark:
            hold = round(float(mark[1]) * (1000 if mark[2].lower() == "s" else 1)) if mark[1] else usual
            frames.append({"lines": [], "hold": hold})
        else:
            if not frames:
                frames.append({"lines": [], "hold": usual})
            frames[-1]["lines"].append(line)
    # A frame of spaces is blank on purpose. One without even those is only the gap around a mark.
    meant = [frame for frame in frames if any(frame["lines"])]
    for frame in meant:
        lines = [line.rstrip() for line in frame["lines"]]
        while lines and not lines[-1]:
            lines.pop()
        frame["lines"] = lines
    return meant


def _day(said):
    """The day a piece says it was made, as year-month-day, or nothing if what it says is no such day."""
    if not DAY.fullmatch(said):
        return ""
    try:
        datetime.date.fromisoformat(said)
    except ValueError:
        return ""
    return said


def _read(path, name):
    """One piece. Raises ValueError, saying why, for what cannot be drawn."""
    with path.open("rb") as file:
        data = file.read(LARGEST + 1)
    if len(data) > LARGEST:
        raise ValueError("too large a file")
    text = data.decode("utf-8-sig").replace("\r\n", "\n").expandtabs(4)
    if any(unicodedata.category(sign) == "Cc" and sign != "\n" for sign in set(text)):
        raise ValueError("control characters")
    facts, lines = _parts(text)
    frames = _frames(lines, _hold(facts.get("fps", "")))
    if not any(frame["lines"] for frame in frames):
        raise ValueError("nothing to draw")
    cols = max(columns(line) for frame in frames for line in frame["lines"])
    rows = max(len(frame["lines"]) for frame in frames)
    return {"id": name, "title": facts.get("title") or facts.get("name") or re.sub(r"[-_]+", " ", name), "author": facts.get("author", ""),
            # Whoever the author made it with, and the day: `/howl` writes both down when a piece is left.
            "with": facts.get("with", ""), "date": _day(facts.get("date", "")),
            "mode": facts.get("mode", "").lower(), "palette": facts.get("palette", "").lower(),
            "wake": facts.get("wake", "").lower(), "epigraph": facts.get("epigraph", ""), "note": facts.get("note", ""),
            "frames": frames, "cols": cols, "rows": rows,
            "wide": "".join(sorted(sign for sign in set(text) if _width(sign) == 2)), "page": None, "still": False,
            # What the file holds, in short: the same piece under another name has the same print, a changed one another.
            "print": hashlib.sha256(data).hexdigest()}


def _files(folder):
    try:
        return sorted(folder.iterdir()) if folder.is_dir() else []
    except OSError as error:
        logging.warning("A gallery folder could not be listed: %s", type(error).__name__)
        return []


def _left(path):
    """When a piece was left in the folder, in seconds, or None if the file does not say."""
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def gallery(own, more=None):
    """Every piece that can be shown, our own first. One that cannot is left out, and the log says why."""
    pieces = {}
    for theirs, folder in ((False, own), (True, more)):
        for path in _files(folder) if folder else []:
            ending = next((ending for ending in ENDINGS if path.name.lower().endswith(ending)), None)
            if ending is None or path.name.startswith(".") or not path.is_file():
                continue
            name = path.name[:-len(ending)]
            try:
                piece = _read(path, name)
            except (OSError, ValueError, OverflowError) as error:
                why = "not text" if isinstance(error, UnicodeError) else error if isinstance(error, ValueError) else type(error).__name__
                logging.warning("Piece %s left out: %s", path.name, why)
                continue
            # Whose it is, and for one of theirs when it was left: their newest stands first (`panel_wake.turns`).
            piece["theirs"] = theirs
            piece["at"] = _left(path) if theirs else None
            page = path.with_name(name + ".html")
            if not theirs and page.is_file():
                # A page without a script does not move, and cannot say that it has come to rest.
                piece["page"], piece["still"] = page.as_uri(), b"<script" not in page.read_bytes().lower()
            while piece["id"] in pieces:
                piece["id"] += "+"
            pieces[piece["id"]] = piece
    return list(pieces.values())


def theirs(live):
    """Whether the user's own gallery may be shown. With made-up data it is not, unless they name a folder for it."""
    return live is not None or bool(os.environ.get(FOLDER))


def search(theirs):
    """Every piece that can be shown; `theirs` says whether the user's own gallery is looked at too.

    Raises what went wrong, and TimeoutError if the gallery has not answered after SEARCH seconds.
    """
    found, wrong = [], []

    def look():
        try:
            found.append(gallery(OWN, added() if theirs else None))
        except Exception as error:
            wrong.append(error)

    looking = threading.Thread(target=look, daemon=True)
    looking.start()
    looking.join(SEARCH)
    if wrong:
        raise wrong[0]
    if not found:
        raise TimeoutError
    return found[0]
