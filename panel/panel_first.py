"""The first run: before the panel is ever shown, HOWL is recited, and then the apps found on this computer
are offered, to be connected one by one.

Connecting is the user's own act and is the leave to read: nothing here opens an app's records. To know which
apps to offer, only whether each one's records are there is asked.
"""
import logging
from pathlib import Path

import panel_closing
import panel_guest
from panel_prefs import IDS, MOTIONS, SHOWN, WITHIN, allowed, allowing, choosing, connected, kin, shown_here

PAGE = Path(__file__).resolve().parent / "first" / "index.html"
# The poem the page recites. It stays where it is cited from, at the top of the repository.
POEM = Path(__file__).resolve().parent.parent / "HOWL.md"

# The file, beside the panel's settings, that says the first run has been seen, and the options that ask for it again or go past it.
SEEN = "first-run-seen.txt"
AGAIN, PAST = "--first", "--no-wake"
# The largest the page's window is, in points; the most of the screen it takes; the seconds it is given to show itself.
WIDEST, TALLEST, SHARE, PATIENCE = 1080, 800, .92, 12
# The language of the made-up panel (`scripts/data/mock.js`), and the option that asks for the rich motion with it.
MADE_UP_LANGUAGE, RICH = "zh-CN", "--rich"
# How the made-up apps have their usage, so that every kind of line can be looked at.
MADE_UP_ROUTES = {"claude": "here", "gpt": "both", "ag": "both", "grok": "here", "hermes": "both", "muse": "asks"}


def seen(folder):
    """Whether the first run has been seen, by the note kept beside the panel's settings."""
    try:
        return (folder / SEEN).is_file()
    except OSError:
        return False


def mark(folder):
    """Note that the first run was seen. The settings are left alone: another panel may have changed them meanwhile."""
    (folder / SEEN).write_text("seen\n", "utf8")


def wanted(was_seen, arguments, live):
    """Whether this start begins with the first run: until it has been seen, or when it is asked for again.

    Made-up data goes straight to the panel unless the first run is asked for.
    """
    if AGAIN in arguments:
        return True
    return live and PAST not in arguments and not was_seen


def places():
    """Where each app, in the order of feeds.NAMES, leaves its records on this computer.

    Who uses Grok only in a terminal has no records here that are read, but a tool that can be asked for the usage.
    """
    import desktop_feeds
    import duet
    import feeds
    import grok
    import grok_build
    import muse
    import usage_grok

    tool = usage_grok.find()
    return ((feeds.CODEX / "thread_history_1.sqlite",), (feeds.AG,), (feeds.CLAUDE, feeds.DESKTOP),
            (desktop_feeds.HERMES_DB, desktop_feeds.HERMES_DB.parent / "profiles"), (grok.RECORDS, *([tool] if tool else [])),
            (muse.CACHE / muse.TALK,) if muse.CACHE else (),
            # Not what is inside that folder: macOS guards it, and may ask the user about whoever looks there.
            (duet.LIBRARY.parent,) if duet.LIBRARY else (), (grok_build.RECORD,))


def _there(path):
    try:
        return path.exists()
    except OSError:
        return False


def found(where=None):
    """Whether each app, in the order of feeds.NAMES, has records on this computer. Nothing is opened to find out."""
    return [any(_there(path) for path in paths) for paths in (places() if where is None else where)]


def offered(prefs, there, route=lambda name: None):
    """The apps the page offers, in its own order: those with records here, and one without beside another of its name that has some.

    Each says whether it is connected, how its usage is had (`route`: "here", "asks" or None), and whether it may
    already ask its vendor.
    """
    import feeds

    on, asking = connected(prefs), allowed(prefs)
    return [{"id": name, "name": feeds.NAMES[at], "connected": on[at], "usage": route(name), "asking": asking[at],
             **({"within": WITHIN[name]} if name in WITHIN else {}), **({} if there[at] else {"missing": True})}
            for name, at in ((name, IDS.index(name)) for name in shown_here()) if any(there[IDS.index(other)] for other in kin(name))]


def poem():
    """HOWL, as its file has it. A file that is not set as the page reads it (a title, then two rules) is refused here,
    so that the panel is shown without the first run instead of behind an empty page."""
    text = POEM.read_text("utf8")
    if not text.startswith("# ") or text.split("\n").count("---") != 2:
        raise ValueError("the poem is not set as a head, a body and a signature")
    return text


def size(screen):
    """The window for the page: large enough to read in, never larger than it needs."""
    return min(WIDEST, round(screen.width * SHARE)), min(TALLEST, round(screen.height * SHARE))


def _asking(prefs, app):
    """`prefs` with a connected app allowed to ask its vendor. An app that is not connected in them is allowed nothing."""
    return allowing(prefs, app) if connected(prefs)[app] else prefs


class FirstBridge:
    """What the first-run page may ask: for the poem and the apps, to connect one, to let one ask for its usage,
    and to give way to the panel.

    `service` is the link to the real records, or None with made-up data, when nothing is saved. `there` says
    which apps have records on this computer.
    """

    def __init__(self, service, text, there, arrived, over, motion=MOTIONS[0]):
        self._service = service
        self._text = text
        self._there = there
        self._arrived = arrived
        self._over = panel_closing.once(over)
        # With made-up data there are no settings: the page speaks as the made-up panel does, in the motion asked for.
        self._made_up = {"language": MADE_UP_LANGUAGE, "motion": motion}

    def _apps(self):
        prefs = self._service.prefs() if self._service else {}
        route = self._service.usage_route if self._service else MADE_UP_ROUTES.get
        try:
            return offered(prefs, self._there(), route)
        except Exception as error:
            logging.warning("No apps are offered on the first run: %s", type(error).__name__)
            return []

    def first(self):
        """The poem, and the apps that can be connected."""
        import languages

        if not self._service:
            return {**self._made_up, "poem": self._text, "apps": self._apps()}
        prefs = self._service.prefs()
        motion = prefs.get("motion")
        return {"language": languages.language(prefs.get("language")), "motion": motion if motion in MOTIONS else MOTIONS[0],
                "poem": self._text, "apps": self._apps()}

    def here(self):
        """The page can be seen."""
        self._arrived()
        return True

    def connect(self, name, on, asking=False):
        """Connect one of the offered apps, or disconnect an app: the user has pressed it.

        With `asking` the app may also ask its vendor's own tool for its usage. That choice belongs to this
        connection: both are written together, into the settings as their file holds them now, and only this
        app's choice is changed there. An app can be disconnected even when its records are no longer here.
        Answers what is kept now, `connected` and `asking`, and whether the settings could be written (`saved`).
        """
        if not isinstance(name, str) or name not in SHOWN or type(on) is not bool or type(asking) is not bool:
            raise ValueError("not an app that can be connected here")
        offered = {app["id"]: app for app in self._apps()} if on else {}
        if on and (name not in offered or "missing" in offered[name]):
            raise ValueError("not an app that can be connected here")
        may = on and asking and offered[name]["usage"] in ("asks", "both")
        if not self._service:
            return {"connected": on, "asking": may, "saved": True}
        app = IDS.index(name)
        return self._kept(app, lambda prefs: choosing(prefs, app, on, may))

    def _kept(self, app, alter):
        """Make one app's change to the settings, and answer what is kept for that app now.

        When nothing could be written the page is told what the file still says, so that it shows no leave that
        was not taken back. When the file cannot even be read there is no answer to give: the error goes to the
        page, which then shows the app as it last knew it.
        """
        try:
            prefs, saved = self._service.change(alter), True
        except OSError as error:
            logging.warning("A choice made on the first run could not be kept: %s", type(error).__name__)
            prefs, saved = self._service.on_file(), False
        return {"connected": connected(prefs)[app], "asking": allowed(prefs)[app], "saved": saved}

    def allow(self, name):
        """Let one connected app ask its vendor's own tool for its usage: the user has switched that line on.

        Answers as `connect` does. An app that is no longer connected in the settings is allowed nothing.
        """
        if not isinstance(name, str) or not any(app["id"] == name and app["usage"] in ("asks", "both") for app in self._apps()):
            raise ValueError("not an app that asks for its usage here")
        if not self._service:
            return {"connected": True, "asking": True, "saved": True}
        app = IDS.index(name)
        return self._kept(app, lambda prefs: _asking(prefs, app))

    def done(self):
        """The user has left the page: it has been seen, and the panel follows."""
        try:
            if self._service:
                mark(self._service.folder)
        except OSError as error:
            # It could not be written down, so the page is shown once more next time. The panel follows all the same.
            logging.warning("The first run could not be marked as seen: %s", type(error).__name__)
        finally:
            self._renewed()
            self._over()
        return True

    def _renewed(self):
        """The panel that follows goes by the settings as their file holds them now, not as they were when the page opened."""
        try:
            if self._service:
                self._service.renew()
        except (OSError, ValueError) as error:
            logging.warning("The settings could not be read again after the first run: %s", type(error).__name__)


def open_window(bridge, screen, over):
    """Show the page in a window of its own, and call `over` once when it has ended.

    `bridge` makes what the page may ask, given what to call when the page can be seen and what ends it.
    """
    there = []
    return panel_guest.open_window(PAGE, lambda end: bridge(lambda: there.append(True), end), size(screen), screen, over, PATIENCE,
                                   stuck=lambda: not there, focus=True)


def opening(arguments, live, over):
    """Begin with the first run and answer True, with `over` called once it has ended, or answer False when this is no first run.

    Whatever goes wrong with it is written down, and the panel is shown without it.
    """
    import webview

    if not wanted(seen(live.folder) if live else False, arguments, live is not None):
        return False
    try:
        text = poem()
        # With made-up data every app is offered, so the whole page can be looked at.
        there = found if live else lambda: [True] * len(IDS)
        motion = MOTIONS[RICH in arguments]
        open_window(lambda arrived, end: FirstBridge(live, text, there, arrived, end, motion), webview.screens[0], over)
    except Exception as error:
        logging.warning("No first run this time: %s", type(error).__name__)
        return False
    return True
