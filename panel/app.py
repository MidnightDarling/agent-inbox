"""The panel's window.

A window with no frame and no background that floats above the others, does not take the
keyboard, and shows `index.html` drawn by the system's own web engine (WKWebView on macOS,
WebView2 on Windows, both through `pywebview`). The window is cropped to the panel and
follows its height.

By default the page shows the real records, read through `service.py`. With `--mock` it shows
made-up data and nothing is read.

Before the panel, a piece from the gallery wakes in a window of its own (`panel_wake.py`). The very first
time, HOWL is recited in its place and the apps are connected (`panel_first.py`).
"""
import json
import logging
import math
from pathlib import Path
import sys
import threading

import panel_closing
import panel_dock
import panel_gallery
import panel_hall
import panel_wake
import panel_windows

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "howlbox"))
import languages  # noqa: E402
import panel_first  # noqa: E402

PAGE = Path(__file__).parent / "index.html"
# The panel's own width, and the room kept around it for its shadows, in points.
# Both must match the page: `.shell` and `--margin` in styles/.
PANEL_WIDTH = 392
MARGIN = 40
WIDTH = PANEL_WIDTH + 2 * MARGIN
# Distance of the panel from the top right corner of the screen, in points.
INSET = 24
# The compact panel is one row, as high as `.shell.small .rail` in styles/fold.css, and never shorter than `.shell.small` there.
# It lies close under the window's top edge (`.stage:has(.shell.small)` there), with the usual room below it.
FOLDED_TOP = 6
LOWEST = FOLDED_TOP + 44 + MARGIN
NARROWEST = 2 * MARGIN + 104
OPTIONS = {"--mock": "mock", "--demo": "demo", "--rich": "motion=rich"}
DATA = "--data="
# The language the made-up data is to speak. With the real records the saved setting stands.
LANGUAGE = "--language="
LOG = "panel.log"
RECEIVE = "window.agentInbox && window.agentInbox.receive(%s)"

MEASURE = "Math.ceil(document.getElementById('stage').getBoundingClientRect().height)"
ROOM = "document.documentElement.style.setProperty('--room', '%dpx')"


def address(arguments):
    """The page's address, with the options the command line asked for.

    They follow a `#`, not a `?`. On Windows the window is handed its address through .NET, which takes what
    follows a `?` in the address of a file for part of the file's name, and then finds no such file.
    """
    asked = [query for flag, query in OPTIONS.items() if flag in arguments]
    # Only a language the panel speaks is passed on, so nothing typed on the command line reaches the address as it is.
    spoken = [given[len(LANGUAGE):] for given in arguments if given.startswith(LANGUAGE) and given[len(LANGUAGE):] in languages.LANGUAGES]
    return PAGE.as_uri() + "#" + "&".join(["hosted", *asked, *(f"lang={code}" for code in spoken[-1:])])


def window_height(asked, tallest):
    """The height to give the window for a height the page asked for, in points.

    The page is not trusted to send a sensible number: anything that is not a finite number is
    refused, and the rest is kept between the compact panel and the screen.
    """
    if isinstance(asked, bool) or not isinstance(asked, (int, float)) or not math.isfinite(asked):
        raise ValueError(f"not a height: {asked!r}")
    return max(LOWEST, min(int(tallest), round(asked)))


def window_width(asked, platform):
    """The width to give the window for a width the page asked for, in points.

    A panel folded into its row is shorter than the full panel, and its window is cropped to it: the see-through
    rest of a wider window would lie over whatever is beside the row and take its clicks. No width asked for is
    the full width. So is every width anywhere but on macOS for now: cropping has not been tried on Windows, where
    a window that changes its width may flicker or come forward.
    """
    if asked is None or platform != "darwin":
        return WIDTH
    if isinstance(asked, bool) or not isinstance(asked, (int, float)) or not math.isfinite(asked):
        raise ValueError(f"not a width: {asked!r}")
    return max(NARROWEST, min(WIDTH, round(asked)))


def panel_width(asked):
    """The width of the panel itself for a width the page says it has, in points; the full panel's where it says none."""
    if asked is None:
        return PANEL_WIDTH
    if isinstance(asked, bool) or not isinstance(asked, (int, float)) or not math.isfinite(asked):
        raise ValueError(f"not a width: {asked!r}")
    return max(NARROWEST - 2 * MARGIN, min(PANEL_WIDTH, round(asked)))


def right_edge(home, panel, screens):
    """Where the window's right edge belongs, in points across all screens, for a panel `panel` wide.

    `home` is where that edge is when nothing stands in the way. The panel hangs from the window's right end, with
    the margin beside it, and grows to its left. Where the screen it is on has no room for that, the panel is kept
    on the screen and grows to its right instead: its left edge stops at the screen's. Shrinking again it comes home.
    """
    end = home - MARGIN
    on = next((screen for screen in screens if screen.x <= end - 1 < screen.x + screen.width), None)
    return home if on is None else max(home, on.x + panel + MARGIN)


def pressed(platform):
    """Whether the pointer's main button is down at this moment. Only asked on macOS, where the window's width changes.

    A window is dragged by where the pointer took hold of it, counted from the window's left edge. A width that
    changed meanwhile would move that edge and make the window jump under the pointer. The page holds its own
    requests back while it is held, but one sent just before can still be on its way here: this is where it is known
    for certain whether the button is down when the width would change.
    """
    if platform != "darwin":
        return False
    import AppKit

    return bool(AppKit.NSEvent.pressedMouseButtons() & 1)


def screens():
    """The screens, as the window library knows them."""
    import webview

    return webview.screens


def corner(platform):
    """The corner of the window that stays where it is when its size changes.

    On macOS it is the top right one: the panel hangs from the window's right end, and a window cropped to the
    folded panel loses its left. Elsewhere the width never changes, and the corner is the top left one as before.
    """
    from webview.window import FixPoint

    return FixPoint.NORTH | (FixPoint.EAST if platform == "darwin" else FixPoint.WEST)


def left_corner():
    """The top left corner of the window, for moving its right edge alone."""
    from webview.window import FixPoint

    return FixPoint.NORTH | FixPoint.WEST


def data_folder(arguments):
    """The folder named by `--data=`, for trying the panel without touching the real history, or None."""
    named = [argument[len(DATA):] for argument in arguments if argument.startswith(DATA)]
    return named[-1] if named and named[-1] else None


class Bridge:
    """What the page may ask of the window. Only the public methods can be called from the page.

    `service` is the link to the real records, or None when the page shows made-up data.
    """

    def __init__(self, service=None):
        self._window = None
        self._tallest = LOWEST
        self._service = service
        self._visit = None
        # While the panel has stepped aside for the hall, the height its page asks for waits here.
        self._aside = False
        self._asked = None
        # The size the page last got for the window: asking for it again changes nothing, and is not passed on.
        self._size = None
        # Where the window's right edge belongs, and where it was last put to keep the panel on its screen.
        self._home = None
        self._turn = threading.Lock()

    def _attach(self, window, tallest):
        self._window = window
        self._tallest = tallest

    def fit(self, height, width=None, panel=None):
        """Make the window as tall as the panel has become and as wide as it needs.

        `panel` is how wide the panel itself is: on macOS a panel with no room to grow to its left is kept on its screen.
        Answers False until the window is in place, and while the pointer's button is down and the window's left edge
        would have to move: then only the height is given, and the page asks again.
        """
        if self._window is None:
            return False
        size = window_width(width, sys.platform), window_height(height, self._tallest), panel_width(panel)
        with self._turn:
            if self._aside:
                # On Windows a new size would also bring the panel back on screen.
                self._asked = size
            elif size != self._size:
                sideways = self._size is not None and size[::2] != self._size[::2]
                if sideways and pressed(sys.platform):
                    if size[1] != self._size[1]:
                        self._resize((self._size[0], size[1], self._size[2]))
                    return False
                self._resize(size)
        return True

    def _resize(self, size):
        """Give the window the size the page asked for, and on macOS the place that keeps its panel on the screen."""
        width, height, panel = size
        window = self._window
        self._size = size
        if sys.platform != "darwin":
            window.resize(width, height, corner(sys.platform))
            return
        left = window.x
        right = left + window.width
        # The edge was put somewhere else than it belongs, and is still there: it belongs where it did. Anywhere
        # else, the user has dragged the window, and where it is now is where it belongs.
        home = self._home[0] if self._home and self._home[1] == right else right
        wanted = right_edge(home, panel, screens())
        self._home = (home, wanted)
        if wanted != right and wanted - left >= 1:
            # The right edge moves first, alone; then the window takes its width from that edge. Done with two
            # changes of size because a size is counted the same on every screen, and a place is not.
            window.resize(wanted - left, height, left_corner())
        window.resize(width, height, corner(sys.platform))

    def _place(self, size):
        """Give the window a size the page did not ask for, and know that it has it."""
        self._window.resize(*size)
        self._size = (*size, None)
        self._home = None

    def _step_aside(self):
        with self._turn:
            self._aside = True
            self._window.hide()

    def _come_back(self):
        with self._turn:
            if self._asked is not None:
                self._resize(self._asked)
            self._aside, self._asked = False, None
            self._window.show()

    def pin(self, on):
        """Keep the window above the others, or let them cover it."""
        # Kept first: when that fails the page's light goes back, and the window has not changed.
        if self._service:
            self._service.remember("pinned", on is True)
        self._window.on_top = on is True
        return True

    def snapshot(self):
        """Everything the page shows, or None when it is to use made-up data."""
        return self._service.snapshot() if self._service else None

    def read(self, key):
        """Mark one reply read."""
        return self._service.read(key) if self._service else None

    def open(self, key):
        """Open a reply's conversation in its own app."""
        return self._service.open(key) if self._service else None

    def save(self, settings):
        """Keep what was changed in the page's settings, and answer them as they are kept now."""
        return self._service.save(settings) if self._service else None

    def allow(self, app):
        """Let one app ask its vendor for its usage: the user has switched it on."""
        return self._service.allow(app) if self._service else None

    def refresh(self, app):
        """Ask one allowed app's vendor for fresh usage figures now."""
        return self._service.refresh(app) if self._service else None

    def hall(self):
        """Go to the hall. The panel steps aside and is back when the visitor leaves."""
        return self._visit() if self._visit else False

    def put_away(self):
        """Take the panel off the screen.

        Nothing can bring it back yet (there is no menu bar icon), so for now this ends the program.
        """
        return self.quit()

    def quit(self):
        """End the program."""
        if self._service:
            self._service.stopped.set()
        panel_closing.close_soon(self._window)
        return True


def place(window, bridge, screen, left, show=True):
    """Crop the window to the panel, put it in a top corner of the screen, and show it, unless it has to wait."""
    room = screen.height - INSET
    window.evaluate_js(ROOM % room)
    bridge._attach(window, room)
    # Told to the bridge: a page that then asks for the size it had before must get it, not be taken to have it.
    bridge._place((WIDTH, window_height(window.evaluate_js(MEASURE), room)))
    window.move(INSET - MARGIN if left else screen.width - WIDTH - INSET + MARGIN, INSET)
    if show:
        window.show()
    else:
        # On Windows, placing a window also shows it.
        window.hide()


def create(arguments):
    """The window with its bridge and, unless made-up data was asked for, its link to the real records."""
    import webview

    # Only the bare header drags the window, not the keys that sit on it.
    webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True
    live = None
    if "--mock" not in arguments:
        from service import Service
        live = Service(data_folder(arguments))
        # What goes wrong while reading is written beside the panel's history. Only kinds of error are written, never what a record says.
        logging.basicConfig(filename=live.folder / LOG, level=logging.WARNING, format="%(asctime)s %(message)s", encoding="utf8")
    bridge = Bridge(live)
    pinned = live.prefs().get("pinned", True) is not False if live else True
    window = panel_windows.create_window(
        "Agent Inbox", url=address(arguments), js_api=bridge, width=WIDTH, height=900, hidden=True,
        frameless=True, transparent=True, on_top=pinned, focus=False, easy_drag=False, resizable=False,
        shadow=False,
    )
    # The panel is shown once its page is ready and the wake screen is over, whichever comes last.
    loaded, over, one = threading.Event(), threading.Event(), threading.Lock()

    def appear():
        with one:
            if loaded.is_set():
                place(window, bridge, webview.screens[0], "--left" in arguments, over.is_set())

    def after(event):
        def then():
            event.set()
            appear()
        return then

    def again():
        # What was connected on the first run reaches the panel's page by loading it again; it is shown once it is there.
        # A page that has not loaded yet will take it in anyway, and one that cannot be loaded again is shown as it is.
        with one:
            was = loaded.is_set()
            if live and was:
                loaded.clear()
        try:
            if live and was:
                window.evaluate_js("location.reload()")
        except Exception as error:
            logging.warning("The panel's page could not be asked to load again: %s", type(error).__name__)
            try:
                # The page itself did not answer, so the window is given its address anew.
                window.load_url(address(arguments))
            except Exception as second:
                logging.warning("The panel's page could not be loaded again: %s", type(second).__name__)
                loaded.set()
        finally:
            after(over)()

    window.events.loaded += after(loaded)
    if not panel_first.opening(arguments, live, again) and not wake(arguments, live, after(over)):
        over.set()
    bridge._visit = visits(window, bridge, live)
    if live:
        window.events.loaded += panel_closing.once(threading.Thread(target=live.watch, args=(hand_over(window),), daemon=True).start)
    return window, live


def wake(arguments, live, then):
    """Open the wake screen and answer True, with `then` called once it is over, or answer False if there is none.

    It is an extra: whatever goes wrong with it is written down, and the panel is shown without it.
    """
    import webview

    prefs = live.prefs() if live else {}
    if not panel_wake.wanted(prefs, arguments):
        return False
    try:
        pieces = panel_gallery.search(panel_gallery.theirs(live))
        folder = live.folder if live else None
        piece = panel_wake.choose(pieces, folder)
        if piece is None:
            return False

        def woke():
            # Called when the page asks for its piece. A window that was made but never drew has shown nothing.
            try:
                panel_wake.record(folder, piece)
            except Exception as error:
                # The page is drawing by now: a note that cannot be written must not cost it its piece.
                logging.warning("Which piece woke could not be written down: %s", type(error).__name__)

        panel_wake.open_window({**piece, "language": languages.language(prefs.get("language"))}, webview.screens[0], then, woke)
    except Exception as error:
        logging.warning("No wake screen this time: %s", type(error).__name__)
        return False
    return True


def visits(window, bridge, live):
    """The function that opens the hall in place of the panel. While someone is in there, it does nothing."""
    import webview

    inside, quitting, rooms = threading.Lock(), threading.Event(), []

    def closed():
        # The program ends with its last window, so the hall goes with the panel.
        quitting.set()
        for room in rooms:
            panel_closing.close_soon(room)

    window.events.closed += closed

    def visit():
        if not inside.acquire(blocking=False):
            return True
        over, turn = threading.Event(), threading.Lock()

        def aside():
            with turn:
                if not over.is_set():
                    bridge._step_aside()

        def back():
            with turn:
                over.set()
                rooms.clear()
                if not quitting.is_set():
                    bridge._come_back()
            inside.release()

        language = languages.language(live.prefs().get("language") if live else None)
        try:
            room = panel_hall.open_window(language, panel_gallery.theirs(live), webview.screens[0], aside, back)
        except Exception as error:
            logging.warning("The hall could not be opened: %s", type(error).__name__)
            inside.release()
            return False
        rooms.append(room)
        if quitting.is_set():
            closed()
        return True
    return visit


def hand_over(window):
    """The function that gives the page a new snapshot whenever the records have changed."""
    return lambda snapshot: window.evaluate_js(RECEIVE % json.dumps(snapshot))


def main(arguments):
    if not PAGE.is_file():
        print(f"{PAGE} is missing.", file=sys.stderr)
        return 1
    _, live = create(arguments)
    panel_dock.dress()
    panel_windows.start()
    if live:
        live.stopped.set()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
