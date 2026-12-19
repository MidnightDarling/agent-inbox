"""The panel's window.

A window with no frame and no background that floats above the others, does not take the
keyboard, and shows `index.html` drawn by the system's own web engine (WKWebView on macOS,
WebView2 on Windows, both through `pywebview`). The window is cropped to the panel and
follows its height.

The page is not connected to the real records yet: it shows made-up data.
"""
import math
from pathlib import Path
import sys

PAGE = Path(__file__).parent / "index.html"
# The panel's own width, and the room kept around it for its shadows, in points.
# Both must match the page: `.shell` and `--margin` in styles/.
PANEL_WIDTH = 392
MARGIN = 40
WIDTH = PANEL_WIDTH + 2 * MARGIN
# Distance of the panel from the top right corner of the screen, in points.
INSET = 24
# The compact panel is only its header and the app bar.
LOWEST = 2 * MARGIN + 52
OPTIONS = {"--demo": "demo", "--rich": "motion=rich"}

MEASURE = "Math.ceil(document.getElementById('stage').getBoundingClientRect().height)"
ROOM = "document.documentElement.style.setProperty('--room', '%dpx')"


def address(arguments):
    """The page's address, with the options the command line asked for."""
    asked = [query for flag, query in OPTIONS.items() if flag in arguments]
    return PAGE.as_uri() + "?" + "&".join(["hosted", *asked])


def window_height(asked, tallest):
    """The height to give the window for a height the page asked for, in points.

    The page is not trusted to send a sensible number: anything that is not a finite number is
    refused, and the rest is kept between the compact panel and the screen.
    """
    if isinstance(asked, bool) or not isinstance(asked, (int, float)) or not math.isfinite(asked):
        raise ValueError(f"not a height: {asked!r}")
    return max(LOWEST, min(int(tallest), round(asked)))


class Bridge:
    """What the page may ask of the window. Only the public methods can be called from the page."""

    def __init__(self):
        self._window = None
        self._tallest = LOWEST

    def _attach(self, window, tallest):
        self._window = window
        self._tallest = tallest

    def fit(self, height):
        """Make the window as tall as the panel has become. Answers False until the window is in place."""
        if self._window is None:
            return False
        self._window.resize(WIDTH, window_height(height, self._tallest))
        return True

    def pin(self, on):
        """Keep the window above the others, or let them cover it."""
        self._window.on_top = on is True
        return True

    def put_away(self):
        """Take the panel off the screen.

        Nothing can bring it back yet (there is no menu bar icon), so for now this ends the program.
        """
        self._window.destroy()
        return True

    def quit(self):
        """End the program."""
        self._window.destroy()
        return True


def place(window, bridge, screen, left):
    """Crop the window to the panel, put it in a top corner of the screen, and show it."""
    room = screen.height - INSET
    window.evaluate_js(ROOM % room)
    bridge._attach(window, room)
    window.resize(WIDTH, window_height(window.evaluate_js(MEASURE), room))
    window.move(INSET - MARGIN if left else screen.width - WIDTH - INSET + MARGIN, INSET)
    window.show()


def main(arguments):
    import webview

    if not PAGE.is_file():
        print(f"{PAGE} is missing.", file=sys.stderr)
        return 1
    # Only the bare header drags the window, not the keys that sit on it.
    webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True
    bridge = Bridge()
    window = webview.create_window(
        "Agent Inbox", url=address(arguments), js_api=bridge, width=WIDTH, height=900, hidden=True,
        frameless=True, transparent=True, on_top=True, focus=False, easy_drag=False, resizable=False,
        shadow=False,
    )
    window.events.loaded += lambda: place(window, bridge, webview.screens[0], "--left" in arguments)
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
