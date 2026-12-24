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
import panel_frame
import panel_gallery
import panel_hall
import panel_log
import panel_wake
import panel_windows

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "howlbox"))
import languages  # noqa: E402
import panel_first  # noqa: E402
import panel_update  # noqa: E402
import sign_in  # noqa: E402
import system  # noqa: E402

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
OPTIONS = {"--mock": "mock", "--demo": "demo", "--rich": "motion=rich", "--update": "update"}
DATA = "--data="
# The language the made-up data is to speak. With the real records the saved setting stands.
LANGUAGE = "--language="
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


def right_edge(home, panel, screens, level=None):
    """Where the window's right edge belongs, in points across all screens, for a panel `panel` wide.

    `home` is where that edge is when nothing stands in the way. The panel hangs from the window's right end, with
    the margin beside it, and grows to its left. Where the screen it is on has no room for that, the panel is kept
    on the screen and grows to its right instead: its left edge stops at the screen's. Shrinking again it comes home.

    The screen it is on is the one its right end is on. Screens that lie one above the other share their place from
    left to right: `level`, a height in the window's top row counted as the screens count theirs, tells them apart.
    """
    end = home - MARGIN
    across = [screen for screen in screens if screen.x <= end - 1 < screen.x + screen.width]
    around = [screen for screen in across if level is not None and screen.y <= level < screen.y + screen.height]
    on = next(iter(around or across), None)
    return home if on is None else max(home, on.x + panel + MARGIN)


def screens():
    """The screens, as the window library knows them."""
    import webview

    return webview.screens


def data_folder(arguments):
    """The folder named by `--data=`, for trying the panel without touching the real history, or None."""
    named = [argument[len(DATA):] for argument in arguments if argument.startswith(DATA)]
    return named[-1] if named and named[-1] else None


class Bridge(panel_update.Asks):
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

        `panel` is how wide the panel itself is: a panel with no room to grow to its left is kept on its screen.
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
                return True
            if size == self._size:
                return True
        # Not under the lock: on macOS this waits for the thread that draws the windows.
        return self._resize(size)

    def _resize(self, size, hidden=False):
        """Give the window the size the page asked for. Answers whether it was given whole."""
        if sys.platform != "darwin":
            self._window.resize(*size[:2])
            self._size = size
            self._keep(size[2])
            return True
        given = panel_frame.on_gui(lambda: self._stand(size, hidden)) is True
        # Not given whole, the window may have the new height with the old width, or be given the size yet: it is
        # not known to have any size, and the next one asked for is passed on, whichever it is.
        self._size = size if given else None
        return given

    def _belongs(self, right, panel, level, slack=0):
        """Where the window's right edge belongs when nothing stands in the way, and where it is to be now."""
        # The edge was put somewhere else than it belongs, and is still there, give or take `slack`: it belongs where
        # it did. Anywhere else, the user has dragged the window, and where it is now is where it belongs.
        home = self._home[0] if self._home and abs(self._home[1] - right) <= slack else right
        return home, right_edge(home, panel, screens(), level)

    def _keep(self, panel):
        """Elsewhere than on macOS: move the window so that a panel `panel` wide is on its screen.

        There the window keeps its whole width and the panel hangs from its right end inside it: a row dragged to the
        left of the screen has most of its window off the screen, and would open there. The move takes no keyboard and
        brings no window forward (`panel_windows.py`). A window that is being dragged goes on by the pointer: with
        every move of it the window library sets its place anew from where the pointer is.
        """
        window = self._window
        # A window that was never shown is where it was first put, and asking for its place would wait until it is shown.
        if not window.events.shown.is_set():
            return
        right = window.x + WIDTH
        # On a scaled screen a place is set in whole pixels and read in points: it may come back a point off.
        home, wanted = self._belongs(right, panel, window.y, slack=1)
        self._home = (home, wanted)
        if abs(wanted - right) > 1:
            window.move(wanted - WIDTH, window.y)

    def _stand(self, size, hidden=False):
        """On the thread that draws the windows: the size, and the place that keeps the panel on its screen, in one step.

        The pointer's button is looked at here, between reading where the window stands and saying where it is to
        stand, so that no press can come between the look and the change. While it is down, a window that would have
        to move its left edge gets only its new height, and the answer is False. A `hidden` window is held by no
        pointer, and gets its size whatever the button does.
        """
        width, height, panel = size
        native = self._window.native
        left, has = panel_frame.edges(native)
        right = left + has
        home, wanted = self._belongs(right, panel, panel_frame.top(native) - 1)
        if (width != has or wanted != right) and not hidden and panel_frame.pressed():
            panel_frame.put(native, left, has, height)
            return False
        self._home = (home, wanted)
        panel_frame.put(native, wanted - width, width, height)
        return True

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
            asked, self._aside, self._asked = self._asked, False, None
        if asked is not None:
            # The page was told yes when it asked, and will not ask again: this must not wait for the pointer's button.
            self._resize(asked, hidden=True)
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

    def reading(self, key):
        """Say which reply is open on the page, or None: the way to its conversation is kept for as long as it is."""
        return self._service.reading(key) if self._service else None

    def steps(self, key):
        """What was done on the way to a reply that was just opened, or None."""
        return self._service.steps(key) if self._service else None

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
        named = data_folder(arguments)
        folder = Path(named) if named else system.data_dir()
        folder.mkdir(parents=True, exist_ok=True)
        # Before the service is made: that carries over what an earlier version kept, and what goes wrong there is written down, too.
        panel_log.begin(folder)
        live = Service(named)
    bridge = Bridge(live)
    pinned = live.prefs().get("pinned", True) is not False if live else True
    window = panel_windows.create_window(
        "Howlbox", url=address(arguments), js_api=bridge, width=WIDTH, height=900, hidden=True,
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


def language_of(live):
    """The language the wake screen and the hall speak: the panel's. With made-up data the computer is not asked for one."""
    return languages.language(live.prefs().get("language")) if live else languages.DEFAULT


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

        panel_wake.open_window({**piece, "language": language_of(live)}, webview.screens[0], then, woke)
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

        try:
            room = panel_hall.open_window(language_of(live), panel_gallery.theirs(live), webview.screens[0], aside, back)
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
    if sign_in.OPTION in arguments and system.open_already():
        return 0
    _, live = create(arguments)
    panel_dock.dress()
    panel_windows.start()
    if live:
        live.stopped.set()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
