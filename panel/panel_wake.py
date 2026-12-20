"""The wake screen: a piece from the gallery wakes on the screen before the panel takes its place."""
import json
from pathlib import Path

import panel_closing
import panel_guest

PAGE = Path(__file__).resolve().parent / "wake" / "index.html"

# A character's width for a height of one; the most of the screen a piece may take; the room around it and the
# tallest a line may be, in points. PAD must match `--pad` in wake/wake.css, CELL the one in wake/draw.js.
CELL, SHARE, PAD, TALL = .56, .92, 48, 18
# The narrowest window, in points: the title and the way on stand side by side under the art.
NARROWEST = 520
# The panel is shown after this many seconds even if the wake screen never says that it is over.
LONGEST = 45
# The files, beside the panel's settings, that say which piece woke last and which of the user's own have woken.
LAST, SEEN = "wake-last.txt", "wake-seen.json"


def after(pieces, last):
    """The piece that follows `last`, so that each start shows another, or None when there is none."""
    names = [piece["id"] for piece in pieces]
    return pieces[(names.index(last) + 1) % len(pieces) if last in names else 0] if pieces else None


def turns(pieces):
    """The pieces that take turns waking, as a new list.

    Ours hold every place until the user leaves a piece of their own. Each of theirs then takes the place of one
    of ours, the newest of theirs first, until only theirs wake. Ours all stay in the hall.
    """
    theirs = sorted((piece for piece in pieces if piece.get("theirs")), key=lambda piece: piece.get("at") or 0, reverse=True)
    ours = [piece for piece in pieces if not piece.get("theirs")]
    return theirs + ours[len(theirs):]


def following(pieces, last, seen):
    """The piece that wakes now, or None when there is none.

    A piece of the user's own whose print is not in `seen` has never woken, and wakes before anyone's turn, the
    newest of them first. Otherwise it is the turn of the one after `last`. What has woken is told by what a piece
    holds, not by its name or its file's date: a name can be used again, a piece copied in keeps an old date, and
    a clock can be wrong.
    """
    line = turns(pieces)
    unseen = [piece for piece in line if piece.get("theirs") and piece.get("print") not in seen]
    return unseen[0] if unseen else after(line, last)


def last(folder):
    """The piece that woke last, or None."""
    try:
        return (folder / LAST).read_text("utf8")
    except (OSError, UnicodeError):
        return None


def keep(folder, name):
    """Remember the piece that wakes now. The settings are left alone: another panel may have changed them meanwhile."""
    (folder / LAST).write_text(name, "utf8")


def woken(folder):
    """The prints of the user's own pieces that have woken. None have, if the file does not say so in so many words."""
    try:
        prints = json.loads((folder / SEEN).read_text("utf8"))
    except (OSError, ValueError):
        return frozenset()
    return frozenset(prints) if isinstance(prints, list) and all(isinstance(one, str) for one in prints) else frozenset()


def remember(folder, prints):
    """Write down which of the user's own pieces have woken."""
    (folder / SEEN).write_text(json.dumps(sorted(prints), ensure_ascii=False), "utf8")


def choose(pieces, folder):
    """The piece whose turn it is at this start, or None when there is none. Nothing is written: `record` does that.

    `folder` is where the panel keeps its files. Without one, as with made-up data, nothing is read either.
    """
    if folder is None:
        return following(pieces, None, frozenset())
    return following(pieces, last(folder), woken(folder))


def record(folder, piece):
    """Write down that `piece` has woken. For once its page has asked for it: a piece that was never drawn has not woken."""
    if folder is None:
        return
    keep(folder, piece["id"])
    seen = woken(folder)
    if piece.get("theirs") and piece.get("print") not in seen:
        remember(folder, seen | {piece["print"]})


def wanted(prefs, arguments):
    return prefs.get("wake", True) is not False and "--no-wake" not in arguments


def size(cols, rows, screen):
    """The window for a piece: as large as the screen allows, keeping the art's shape."""
    line = min(TALL, (screen.width * SHARE - 2 * PAD) / (cols * CELL), (screen.height * SHARE - 2 * PAD) / rows)
    return max(NARROWEST, round(cols * CELL * line) + 2 * PAD), round(rows * line) + 2 * PAD


class WakeBridge:
    """What the wake page may ask: for its piece, and to give way to the panel."""

    def __init__(self, piece, over, asked=lambda: None):
        self._piece = piece
        self._over = panel_closing.once(over)
        self._asked = panel_closing.once(asked)

    def piece(self):
        # The page is there and about to draw: only now has the piece woken.
        self._asked()
        return self._piece

    def done(self):
        """The piece is over, or was clicked away."""
        self._over()
        return True


def open_window(piece, screen, over, asked=lambda: None):
    """Show `piece` in a window of its own. `asked` is called once when its page asks for the piece, `over` once when it has ended."""
    return panel_guest.open_window(PAGE, lambda end: WakeBridge(piece, end, asked), size(piece["cols"], piece["rows"], screen), screen, over, LONGEST)
