"""The wake screen: a piece from the gallery wakes on the screen before the panel takes its place."""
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
# The file, beside the panel's settings, that says which piece woke last.
LAST = "wake-last.txt"


def after(pieces, last):
    """The piece that follows `last`, so that each start shows another, or None when there is none."""
    names = [piece["id"] for piece in pieces]
    return pieces[(names.index(last) + 1) % len(pieces) if last in names else 0] if pieces else None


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
        self._over = panel_closing.once(over)

    def piece(self):
        return self._piece

    def done(self):
        """The piece is over, or was clicked away."""
        self._over()
        return True


def open_window(piece, screen, over):
    """Show `piece` in a window of its own, and call `over` once when it has ended."""
    return panel_guest.open_window(PAGE, lambda end: WakeBridge(piece, end), size(piece["cols"], piece["rows"], screen), screen, over, LONGEST)
