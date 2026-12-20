"""The wake screen: a piece of text art that wakes on the screen before the panel takes its place.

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
import threading
import unicodedata

import panel_closing

PAGE = Path(__file__).resolve().parent / "wake" / "index.html"
OWN = Path(__file__).resolve().parent.parent / "gallery"
FOLDER = "HOWLBOX_GALLERY_DIR"
ENDINGS = (".howl.txt", ".txt")

# The largest piece, in columns, rows and bytes.
WIDEST, TALLEST, LARGEST = 240, 160, 512 * 1024
# A character's width for a height of one; the most of the screen a piece may take; the room around it and the
# tallest a line may be, in points. PAD must match `--pad` in wake/wake.css.
CELL, SHARE, PAD, TALL = .56, .92, 48, 18
# The narrowest window, in points: the title and the way on stand side by side under the art.
NARROWEST = 520
# The panel is shown after this many seconds even if the wake screen never says that it is over.
LONGEST = 45
# How long the gallery is searched for a piece, in seconds. A folder that does not answer must not hold up the start.
SEARCH = 3
# The frames a second a piece may ask for.
SLOWEST, FASTEST = .1, 30
# The file, beside the panel's settings, that says which piece woke last.
LAST = "wake-last.txt"

HEAD = re.compile(r"#\s*([a-z_-]+)\s*:\s*(.*)", re.I)
FRAME = re.compile(r"===\s*FRAME(?:\s+(\d+(?:\.\d+)?)\s*(ms|s))?\s*===", re.I)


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
        # The howl-ascii plugin first wrote the name in small letters.
        if not (base / "Howlbox" / "gallery").exists() and (base / "howlbox" / "gallery").exists():
            return base / "howlbox" / "gallery"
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
    frames = _frames(lines, _hold(facts.get("fps", "")))
    if not any(frame["lines"] for frame in frames):
        raise ValueError("nothing to draw")
    cols = max(columns(line) for frame in frames for line in frame["lines"])
    rows = max(len(frame["lines"]) for frame in frames)
    if cols > WIDEST or rows > TALLEST:
        raise ValueError(f"{cols} by {rows} characters, the most is {WIDEST} by {TALLEST}")
    return {"id": name, "title": facts.get("title") or facts.get("name") or re.sub(r"[-_]+", " ", name), "author": facts.get("author", ""),
            "mode": facts.get("mode", "").lower(), "palette": facts.get("palette", "").lower(),
            "wake": facts.get("wake", "").lower(), "frames": frames, "cols": cols, "rows": rows,
            "wide": "".join(sorted(sign for sign in set(text) if _width(sign) == 2)), "page": None, "still": False}


def gallery(own, more=None):
    """Every piece that can be shown, our own first. One that cannot is left out, and the log says why."""
    pieces = {}
    for folder in filter(None, (own, more)):
        for path in sorted(folder.iterdir()) if folder.is_dir() else ():
            ending = next((ending for ending in ENDINGS if path.name.lower().endswith(ending)), None)
            if ending is None or path.name.startswith(".") or not path.is_file():
                continue
            name = path.name[:-len(ending)]
            try:
                piece = _read(path, name)
            except (OSError, ValueError, OverflowError) as error:
                why = "not text" if isinstance(error, UnicodeError) else error if isinstance(error, ValueError) else type(error).__name__
                logging.warning("Wake screen piece %s left out: %s", path.name, why)
                continue
            page = path.with_name(name + ".html")
            if folder == own and page.is_file():
                # A page without a script does not move, and cannot say that it has come to rest.
                piece["page"], piece["still"] = page.as_uri(), b"<script" not in page.read_bytes().lower()
            while piece["id"] in pieces:
                piece["id"] += "+"
            pieces[piece["id"]] = piece
    return list(pieces.values())


def after(pieces, last):
    """The piece that follows `last`, so that each start shows another, or None when there is none."""
    names = [piece["id"] for piece in pieces]
    return pieces[(names.index(last) + 1) % len(pieces) if last in names else 0] if pieces else None


def choose(theirs, before):
    """The piece that follows `before`, or None. `theirs` says whether the user's own gallery is looked at too.

    Raises what went wrong, and TimeoutError if the gallery has not answered after SEARCH seconds.
    """
    found, wrong = [], []

    def search():
        try:
            found.append(after(gallery(OWN, added() if theirs else None), before))
        except Exception as error:
            wrong.append(error)

    searching = threading.Thread(target=search, daemon=True)
    searching.start()
    searching.join(SEARCH)
    if wrong:
        raise wrong[0]
    if not found:
        raise TimeoutError
    return found[0]


def last(folder):
    """The piece that woke last, or None."""
    try:
        return (folder / LAST).read_text("utf8")
    except (OSError, UnicodeError):
        return None


def keep(folder, name):
    """Remember the piece that wakes now. The settings are left alone: another panel may have changed them meanwhile."""
    (folder / LAST).write_text(name, "utf8")


def wanted(prefs, arguments):
    return prefs.get("wake", True) is not False and "--no-wake" not in arguments


def size(cols, rows, screen):
    """The window for a piece: as large as the screen allows, keeping the art's shape."""
    line = min(TALL, (screen.width * SHARE - 2 * PAD) / (cols * CELL), (screen.height * SHARE - 2 * PAD) / rows)
    return max(NARROWEST, round(cols * CELL * line) + 2 * PAD), round(rows * line) + 2 * PAD


class WakeBridge:
    """What the wake page may ask: for its piece, and to give way to the panel."""

    def __init__(self, piece, over):
        self._piece = piece
        self._over = over
        self._lock = threading.Lock()
        self._given_way = False

    def piece(self):
        return self._piece

    def done(self):
        """The piece is over, or was clicked away. Only the first word of it counts."""
        with self._lock:
            first, self._given_way = not self._given_way, True
        if first:
            self._over()
        return True


def open_window(piece, screen, over):
    """Show `piece` in a window of its own in the middle of the screen, and call `over` once when it has ended.

    It ends when the page says so, when its window is closed, and after LONGEST seconds in any case: a page that
    fails must never keep the panel away.
    """
    import webview

    width, height = size(piece["cols"], piece["rows"], screen)

    def end():
        timer.cancel()
        try:
            over()
        finally:
            if not closed.is_set():
                panel_closing.close_soon(window)

    bridge, closed = WakeBridge(piece, end), threading.Event()
    timer = threading.Timer(LONGEST, bridge.done)
    timer.daemon = True
    window = webview.create_window(
        "Agent Inbox", url=PAGE.as_uri() + "?hosted", js_api=bridge, width=width, height=height, screen=screen,
        frameless=True, transparent=True, on_top=True, focus=False, easy_drag=False, resizable=False, shadow=False,
    )

    def gone():
        closed.set()
        bridge.done()

    window.events.closed += gone
    timer.start()
    return window
