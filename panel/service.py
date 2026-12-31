"""The panel's link to the real records.

It reuses what the project already has, unchanged: the readers that find each app's replies,
the store that keeps them, the checks that mark a reply read once it was seen in its own app,
the sounds, and the usage figures. Nothing here draws anything. What it asks of the network is the number of the
newest version (`panel_update.py`) and, once the user switched that on, the week of Muse (`panel_muse_account.py`).

An app is read only once the user has connected it: an app that is not ticked in the setup
view is never read at all.
"""
from contextlib import closing
from functools import partial
import json
import logging
from pathlib import Path
import sys
import threading
import time

# The modules shared with the Qt panel live in src/howlbox, beside the panel's folder.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "howlbox"))

import alerts  # noqa: E402
import duet  # noqa: E402
import feeds  # noqa: E402
import grok  # noqa: E402
import grok_build  # noqa: E402
import muse  # noqa: E402
import system  # noqa: E402
import usage  # noqa: E402,F401
import usage_claude  # noqa: E402,F401
import usage_grok  # noqa: E402,F401
import usage_hermes  # noqa: E402,F401
import usage_ledger_hermes  # noqa: E402,F401
from desktop_feeds import hermes  # noqa: E402
from questions import Questions  # noqa: E402
from receipts import Receipts  # noqa: E402

from panel_links import address, jump  # noqa: E402,F401
from panel_asking import Asked, LastAnswer  # noqa: E402
from panel_shapes import bot_looks, fresher, reply, usage_entry  # noqa: E402
from panel_duet import EARLIER_NEWS, newest_news  # noqa: E402
from panel_handed import HANDED, NEWEST, SAID  # noqa: E402
from panel_hermes import Faces  # noqa: E402
from panel_muse import OWN, Portrait  # noqa: E402
from panel_photos import Photos  # noqa: E402
from panel_keeping import Kept  # noqa: E402
from panel_moving import Move  # noqa: E402
from panel_steps import Steps  # noqa: E402
from panel_leave import Leave  # noqa: E402
from panel_update import Updates, is_version  # noqa: E402
from panel_startup import Startup  # noqa: E402
from panel_accounts import Accounts  # noqa: E402
from panel_sources import ACCOUNTS, ASKING, DAYS, FIGURES, HELPLESS, LEDGERS, TOLD, TOOLS, aside as _aside  # noqa: E402
from panel_prefs import HELD, IDS, RECENT, WITHIN, allowed as _allowed, connected as _connected, listed, page_settings  # noqa: E402

GROK = IDS.index("grok")
HERMES = IDS.index("hermes")
MUSE = IDS.index("muse")
DUET = IDS.index("duet")
# Seconds between two looks at the records, as in the old panel.
PAUSE = 2.5
# After how many seconds without news the page is told who is at work all the same. Told anything, it works out anew how long ago everybody spoke.
SILENCE = 60
DAY = 86400
LONGEST_KEY = 400


def _new_reply(before, after, started):
    """Whether a reply arrived after the panel started, even when read-receipt sync already marked it read."""
    known = {note.key for note in before}
    return any(note.at >= started and note.key not in known for note in after)


def readers():
    """What finds each app's replies, in the order of feeds.NAMES."""
    return (feeds.gpt, feeds.antigravity, feeds.Claude().scan, hermes, grok.Grok().scan, muse.Muse().scan, duet.scan, grok_build.Reader().scan)


def _key(value):
    if not isinstance(value, str) or not 0 < len(value) <= LONGEST_KEY:
        raise ValueError("not a reply's key")
    return value


def _since(recent):
    """The moment from which on the conversations of the chosen range are shown."""
    days = RECENT[recent]
    return 0 if days is None else time.time() - days * DAY


def _on(choices):
    """The apps, by their place in feeds.NAMES, for which a list of yes and no says yes."""
    return {app for app, on in enumerate(choices) if on}


def _leave(prefs):
    """The apps, by their place in feeds.NAMES, whose vendor may be asked by these settings: connected, and allowed to."""
    return _on(_connected(prefs)) & _on(_allowed(prefs))


class Service(Steps, Leave, Kept):
    """The records behind one panel.

    `folder` holds the panel's history and settings; `figures` maps an app to what reads its usage from this
    computer, `asking` an app to what asks its vendor for it, `tools` such an app to what finds the vendor's
    tool, `roster` reads Grok's bots, `faces` finds the faces of Hermes's agents by their names, `portrait`
    that of the user's Muse, `channels` the icons, colours and folders of Duet's channels, and `startup` knows
    whether the system starts the panel at sign-in.
    """

    def __init__(self, folder=None, figures=None, roster=grok.bots, asking=None, tools=None, faces=None,
                 photos=None, days=None, ledgers=None, startup=None, portrait=None, accounts=None, channels=None):
        default_folder = folder is None
        folder = Path(folder) if folder else system.data_dir()
        folder.mkdir(parents=True, exist_ok=True)
        self.started = time.time()
        self._move = Move(folder, self.started, default_folder)
        super().__init__(folder, Startup() if startup is None and figures is None else startup)
        self._errors = {}
        # The apps as the page was last told of them. One can be installed, or go, while the panel runs.
        self._apps = listed()
        self._usage = None
        # Which apps were connected at the last look, and since when each app connected later has been.
        self._was = None
        self._since = {}
        # The questions of GPT that the user has not answered yet, as last looked at.
        self._unanswered = frozenset()
        self._figures = FIGURES if figures is None else figures
        self._roster = roster
        self._looks = {}
        self._faces = Faces() if faces is None else faces
        self._photos = Photos() if photos is None else photos
        self._portrait = Portrait() if portrait is None else portrait
        self._channels = duet.looks if channels is None else channels
        self._days = _aside(DAYS, days, figures is None)
        self._ledgers = _aside(LEDGERS, ledgers, figures is None)
        accounts = {app: make(folder) for app, make in (ACCOUNTS if asking is None else {}).items()} if accounts is None else accounts
        self._accounts = Accounts(accounts, self._signed_in, lambda: page_settings(self.prefs())["language"])
        self._asking = {app: Asked(reader, failed=f"Usage of {feeds.NAMES[app]} could not be asked for: %s", check=self._may_ask, kept=LastAnswer(folder / TOLD.format(feeds.NAMES[app].lower()),
                                                                                partial(self._while_allowed, app)))
                        for app, reader in ({**ASKING, **{app: account.ask for app, account in accounts.items()}} if asking is None else asking).items()}
        self._tools = (TOOLS if asking is None else {}) if tools is None else tools
        self._updates = Updates(folder)
        # When the last look began that could read the settings.
        self._looked = self.started
        self.stopped = threading.Event()
        self._player = alerts.Player(lambda text: logging.warning("%s", text))
        # The reply that is open on the page, as the store had it when it was opened.
        self._open, self._reading = None, threading.Lock()

    def _settle(self):
        """Called before anything of our own is begun or changed, the history or the settings. An OSError while neither may
        begin, because what an earlier version kept is not here and not even that could be noted (`Move`)."""
        self._move.settle(self.load_again)

    def store(self):
        """A connection to the reply store, for the thread that asks for it."""
        self._settle()
        return feeds.Store(self.folder / "inbox.sqlite")

    def snapshot(self):
        """Everything the page shows, for the connected apps only, by the settings as their file holds them now."""
        self.follow()
        prefs, settings = self.for_page(snapshot=True)
        connected = _on(_connected(prefs))
        self._let_go(connected)
        unanswered = self._unanswered
        with closing(self.store().c) as connection:
            rows = [connection.execute(HANDED, (app, NEWEST, _since(settings["recent"]), SAID, json.dumps([*unanswered]))).fetchall() for app in sorted(connected)]
        bots = self._bots() if GROK in connected else {}
        portrait = self._attempt(MUSE, "face", self._portrait) if any(row[0] == MUSE for group in rows for row in group) else None
        channels = (self._attempt(DUET, "channels", self._channels) or {}) if DUET in connected else {}
        replies = newest_news(sorted((reply(feeds.Note(*row), bots, portrait, channels, unanswered) for group in rows for row in group), key=lambda item: -item["at"]))
        # Each face once, for all the replies of its agent: a picture is too large to hand over with every reply.
        named = {item["agent"]["face"] for item in replies if item["agent"]}
        faces = (self._attempt(HERMES, "faces", lambda: self._faces(named)) or {}) if named else {}
        shown = {item["bot"]["face"] for item in replies if item["app"] == IDS[GROK] and item["bot"].get("face")}
        faces = {**faces, **((self._attempt(GROK, "photos", lambda: self._photos(shown)) or {}) if shown else {}), **({OWN: portrait} if portrait else {})}
        figures = self._usages(connected)
        latest = self.prefs()
        now_connected = connected & _on(_connected(latest))
        may = _on(_allowed(latest)) & now_connected
        can_ask = {app for app in self._asking if app in now_connected and self._able(app)}
        helpless = {app: why for app, why in self._helpless().items() if app in may & can_ask}
        entries = {}
        for app in sorted(now_connected):
            days, ledger = self._week(app)
            entries[IDS[app]] = usage_entry(figures.get(app, ()), on_request=app in (may & can_ask), askable=app in (can_ask - may),
                                            days=days, ledger=ledger, helpless=helpless.get(app))
        return {
            "version": alerts.VERSION,
            "apps": listed(),
            "replies": replies,
            "working": self.working(),
            "faces": faces,
            "usage": {name: entry for name, entry in entries.items() if entry},
            # Figures an app leaves on this computer need no further permission; an unallowed hybrid app with none yet waits for its switch.
            "usageAllowed": {IDS[app]: True for app in [*self._figures, *may]
                             if app not in (can_ask - may) or figures.get(app)},
            "defaults": {"tones": dict(zip(IDS, alerts.DEFAULT_TONES))},
            # The sounds this program can play; the page offers no others.
            "tones": list(alerts.TONE_NAMES),
            "settings": settings,
            "update": self._updates.told(prefs.get("skipped")),
            "pinned": prefs.get("pinned", True) is not False,
        }

    def _bots(self):
        """Each bot's look. Grok rewrites its list after every change, so a list caught half-written keeps the looks we have."""
        looks = self._attempt(GROK, "bots", lambda: bot_looks(self._roster()))
        with self._lock:
            if looks is not None:
                self._looks = looks
            return self._looks

    def _usages(self, connected):
        """The usage figures of each connected app, by the app's place in feeds.NAMES.

        Figures an app leaves on this computer are read. A vendor is only asked when the user has allowed it for that
        app, and no more often than the asking allows.
        """
        local = {app: tuple(self._attempt(app, "usage", reader) or ()) for app, reader in self._figures.items() if app in connected}
        may = self._may_ask()
        told = {app: self._asking[app].get(turn) for app, turn in may.items() if app in connected and self._able(app)}
        # An answer is kept between two questions, so each look leaves out what has gone out of date since it was given.
        now = time.time()
        return {app: fresher(local.get(app, ()), told.get(app, ()), now) for app in {*local, *told}}

    def _helpless(self):
        """The apps whose vendor could not be asked the last time until the user does something, each with what the page is told of it."""
        failed = {app: why for app, asking in self._asking.items() for kind, why in HELPLESS.items() if asking.failed_with(kind)}
        return {**failed, **dict.fromkeys(self._accounts.signing(), "signingIn")}

    def _may_ask(self):
        """The apps whose vendor may be asked by what the settings' file says now, each with the turn of its asking (`Asked`).

        Another panel may have taken the leave back, so this is looked up just before a question, and again when its
        answer has come. Where the file cannot be read, no vendor may be asked.
        """
        turns = {app: asking.turn for app, asking in self._asking.items()}
        prefs, sure = self.follow()
        return {app: turns[app] for app in self._with_leave(prefs)} if sure else {}

    def _with_leave(self, prefs):
        """The apps whose vendor may be asked, by settings that are sure. What the others were told is forgotten: it is kept for only as long as the leave."""
        leave = _leave(prefs)
        for app in self._asking.keys() - leave:
            self._asking[app].forget()
        self._accounts.follow(lambda: _leave(self.prefs()))
        return self._asking.keys() & leave

    def _while_allowed(self, app, write):
        """Call `write` if the settings' file says now that the app's vendor may be asked, while no panel can take that back.

        A panel that takes it back writes the settings first, and deletes what was kept after that. So it deletes all
        that was written before, and nothing is written later.
        """
        self.undisturbed(lambda prefs: write() if app in _leave(prefs) else None)

    def _by_day(self, app):
        """An app's tokens of the last days as last added up. Asking for them starts the next sum when it is due."""
        return self._days[app].get() if app in self._days else ()

    def _week(self, app):
        """An app's tokens of the last days and who took them, both from the same sum. The latter is None where its records do not tell."""
        if app not in self._ledgers:
            return self._by_day(app), None
        ledger = next(iter(self._ledgers[app].get()), None)
        return (ledger["days"] if ledger else ()), ledger

    def _able(self, app):
        """Whether the vendor's tool an app would ask through is on this computer."""
        tool = self._tools.get(app)
        return tool is None or tool() is not None

    def usage_route(self, name):
        """How an app's usage is had: "here" on this computer, "asks" via its vendor's tool, "both" when both exist, else None."""
        app = IDS.index(name)
        here = app in self._figures or app in self._ledgers
        asks = app in self._asking and self._able(app)
        return "both" if here and asks else "here" if here else "asks" if asks else None

    def _signed_in(self, app, windows):
        """The window to sign in to an app's account is gone. What it learned is shown at once; else the vendor is asked."""
        may = self._may_ask()
        if app in may and windows is not None:
            self._asking[app].take(windows, may[app])
        elif app in may:
            self._asking[app].refresh(may[app])

    def refresh(self, name):
        """Ask one allowed app's vendor for fresh usage figures ahead of schedule."""
        if not isinstance(name, str) or name not in IDS or IDS.index(name) not in self._asking:
            raise ValueError("not an app that asks for its usage")
        app = IDS.index(name)
        may = self._may_ask()
        return app in may and self._able(app) and self._asking[app].refresh(may[app])

    def look(self):
        """Look now for a newer version, and answer what the snapshot says of one, or False where no answer could be had."""
        return self._updates.look_until(self.stopped) and {"update": self._updates.told(self.prefs().get("skipped"))}

    def skip(self, version):
        """Say no more of this version. The one after it is told of again."""
        if not is_version(version):
            raise ValueError("not a version")
        self.remember("skipped", version)
        return True

    def read(self, key):
        """Mark one reply read."""
        with closing(self.store().c) as connection, connection:
            connection.execute("update notes set unread=0 where k=?", (_key(key),))
            if key.startswith(duet.NEWS):
                # The page has the newest news of a Project alone, so that is read for all before it.
                connection.execute(EARLIER_NEWS, {"key": key, "news": duet.NEWS})
        return True

    def reading(self, key):
        """Take note of the reply that is open on the page, or with None that none is.

        Opening a reply reads it, and the store drops an old read reply beyond its app's newest hundred as soon as a new
        one comes in. The open reply must lead to its conversation all the same, so it is kept here as the store has
        it now: on its own, whatever else is read with it or after it, until it is shut, another is opened in its
        place or its app is disconnected. It is held in memory only.
        """
        row = None
        if key is not None:
            with closing(self.store().c) as connection:
                row = connection.execute("select * from notes where k=?", (_key(key),)).fetchone()
        with self._reading:
            # Said to be open once more after the store dropped it, it is the reply that is kept already.
            if row or not (self._open and self._open.key == key):
                self._open = feeds.Note(*row) if row else None
        return True

    def open(self, key):
        """Mark a reply read and open its conversation in its own app. The reply open on the page leads there even
        when the store has dropped it since."""
        with closing(self.store().c) as connection:
            row = connection.execute("select * from notes where k=?", (_key(key),)).fetchone()
        note = feeds.Note(*row) if row else self._being_read(key) or self._note_at_work(key)
        if not note:
            return False
        if row:
            self.read(key)
        threading.Thread(target=jump, args=(note,), daemon=True).start()
        return True

    def _let_go(self, connected):
        """Forget the reply open on the page if its app is not among the `connected`: connected again, it is not back.

        Called wherever the settings are saved or followed, so that it does not wait for someone to ask for the reply.
        """
        with self._reading:
            if self._open and self._open.app not in connected:
                self._open = None

    def _being_read(self, key):
        """The reply open on the page, if `key` is its key and its app is connected."""
        self._let_go(_on(_connected(self.prefs())))
        with self._reading:
            return self._open if self._open and self._open.key == key else None

    def change(self, alter):
        """Keep the settings as `Kept.change` does, and let go at once of what the new ones no longer allow to be held."""
        self._settle()
        had = []
        kept = super().change(lambda prefs: had.append(_leave(prefs)) or alter(prefs))
        self._let_go(_on(_connected(kept)))
        self._with_leave(kept)
        # Only where the user has just given the leave does a window open, and not in another panel that hears of it.
        for app in _leave(kept) - had[-1]:
            self._accounts.sign_in(app)
        return kept

    def _attempt(self, app, step, call):
        """Run one step of looking at an app. A step that fails must not stop the others: say so once, and go on."""
        try:
            result = call()
        except Exception as error:
            if self._errors.get((app, step)) != type(error).__name__:
                logging.warning("%s, %s: %s", feeds.NAMES[app], step, type(error).__name__)
            self._errors[app, step] = type(error).__name__
            return None
        self._errors.pop((app, step), None)
        return result

    def _reconnect(self, store, connected, now, sure):
        """An app connected while the panel runs starts afresh: what it said while it was not read does not flood in as unread.

        Where another panel has begun afresh with it already, after this one's last look, its beginning counts:
        what the app has said since then is new. A look that could not read the settings (not `sure`) does not count
        as one, for the app may have been connected by then.
        """
        for app in connected - (self._was if self._was is not None else connected):
            with store.c:
                store.c.execute("delete from sync where app=? and born<=?", (app, self._looked))
            self._since[app] = now
        self._was, self._looked = connected, now if sure else self._looked

    def _look(self, store, app, reader, receipts, questions, sync):
        """Look at one app's records. Returns the replies before and after when something changed, else None."""
        before = self._attempt(app, "history", lambda: store.items(app))
        if before is None:
            return None
        found = self._attempt(app, "replies", lambda: store.collect(app, reader, self._since.get(app, self.started)))
        if sync and receipts:
            found = self._attempt(app, "read state", lambda: receipts.sync(store, app)) or found
        if app == 0 and questions:
            found = self._attempt(app, "questions", lambda: questions.poll(store, sync)) or found
        after = self._attempt(app, "history", lambda: store.items(app)) if found else None
        return (before, after) if after is not None else None

    def _follow_questions(self, questions):
        """Whether other questions of GPT wait for an answer than at the last look. The history does not say when a read one is answered."""
        before = self._unanswered
        self._unanswered = frozenset(questions.unanswered()) if questions else before
        return self._unanswered != before

    def scan(self, store, readers, receipts, questions):
        """Look once at every connected app's records. Returns whether any reply or usage figure has changed.

        The settings are read from their file first: another panel may have changed them since the last look.
        """
        now = time.time()
        prefs, sure = self.follow()
        sync = prefs.get("sync_reads", True) is not False
        connected = _on(_connected(prefs))
        self._let_go(connected)
        self._reconnect(store, connected, now, sure)
        self._prepare_sounds(connected, prefs)
        store.hold = None if RECENT[page_settings(prefs)["recent"]] is None else HELD * DAY
        # A newer version is looked for only while the settings say so, and never by settings that could not be read.
        changed = self._updates.daily(sure and page_settings(prefs)["updates"])
        apps = listed()
        if apps != self._apps:
            self._apps, changed = apps, True
        fresh = set()
        for app in sorted(connected):
            lists = self._look(store, app, readers[app], receipts, questions, sync)
            changed = (app == 0 and self._follow_questions(questions)) or changed
            if lists:
                changed = True
                self._ring(app, *lists, prefs)
                if _new_reply(*lists, self.started):
                    fresh.add(app)
        for app, turn in (self._may_ask() if fresh else {}).items():
            if app in fresh and self._able(app):
                self._asking[app].refresh(turn)
        figures = self._usages(connected), {app: self._week(app) for app in sorted(connected)}, self._helpless()
        if figures != self._usage:
            self._usage, changed = figures, True
        return changed

    def _prepare_sounds(self, connected, prefs):
        sound, tones, _ = alerts.read_options(prefs)
        if sound:
            self._player.prepare({tones[IDS.index(WITHIN.get(IDS[app], IDS[app]))] for app in connected})

    def _ring(self, app, before, after, prefs):
        sound, tones, volume = alerts.read_options(prefs)
        if sound and alerts.fresh_reply(before, after, self.started):
            # Apps that stand under one name have one sound.
            self._player.play(tones[IDS.index(WITHIN.get(IDS[app], IDS[app]))], volume)

    def watch(self, push, pause=PAUSE):
        """Keep looking at the records until stopped, and hand `push` a new snapshot whenever something changed.

        Nothing that goes wrong in one look may end the watch: it is written down and the next look goes ahead.
        """
        store, sources, receipts, questions = None, readers(), Receipts(), Questions()
        due, moved, told, failure = True, False, 0, None
        while not self.stopped.is_set():
            try:
                # Opening the history is part of the look: one that cannot be opened just now is tried again at the next.
                store = store or self.store()
                due = self.scan(store, sources, receipts, questions) or due or self.page_is_behind()
                moved = self.follow_work(questions) or moved or not 0 <= time.time() - told < SILENCE
                if due or moved:
                    # Somebody at work moves on every few seconds: the page is told of that alone.
                    push(self.snapshot() if due else {"working": self.working()})
                    told = time.time()
                due = moved = False
                failure = None
            except Exception as error:
                if failure != type(error).__name__:
                    logging.warning("Looking at the records failed: %s", type(error).__name__)
                failure = type(error).__name__
            self.stopped.wait(pause)
        if store:
            store.c.close()
