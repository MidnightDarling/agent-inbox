"""The macOS backend, exercised anywhere with temporary folders and no real apps."""
from contextlib import nullcontext
import os
from pathlib import Path
import plistlib
import shlex
import stat
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import desktop_feeds
import feeds
import first_place
import languages
from sign_in import NotInstalled, OPTION, SwitchedOff
import system
import system_macos as mac


class Folders(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)

    def bundle(self, folder, name, identifier):
        contents = folder / (name + ".app") / "Contents"
        contents.mkdir(parents=True)
        (contents / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": identifier}))
        return contents.parent

    def test_client_records_and_our_data_live_in_application_support(self):
        self.assertEqual(mac.client_data(), self.home / "Library/Application Support")
        self.assertEqual(mac.data_dir(), self.home / "Library/Application Support/Howlbox")
        self.assertTrue(mac.user())

    def test_apps_are_recognised_by_identifier_not_by_name(self):
        shared, own = self.home / "Shared", self.home / "Applications"
        with patch.object(mac, "_app_folders", return_value=[shared, own]):
            self.assertEqual(mac.app_files(), [None]*len(feeds.NAMES))
            # The ordinary ChatGPT app has the same bundle name as Codex desktop.
            self.bundle(shared, "ChatGPT", "com.openai.chat")
            self.assertEqual(mac.app_files(), [None]*len(feeds.NAMES))
            codex = self.bundle(own, "ChatGPT", "com.openai.codex")
            claude = self.bundle(shared, "Claude", "com.anthropic.claudefordesktop")
            # A damaged bundle is skipped. It must not stop the panel from starting.
            for number, damaged in enumerate((b"not a property list", b"<?xml version='1.0'?><plist><dict><key>CFBundle",
                                              plistlib.dumps(["a list, not a dictionary"]))):
                contents = shared / f"damaged {number}" / "Antigravity.app/Contents"
                contents.mkdir(parents=True)
                (contents / "Info.plist").write_bytes(damaged)
                with patch.object(mac, "_app_folders", return_value=[contents.parent.parent, shared, own]):
                    self.assertEqual(mac.app_files(), [codex, None, claude, None, None, None, None, None])
            antigravity = self.bundle(own, "Antigravity", "com.google.antigravity")
            hermes = self.bundle(own, "Hermes", "any.identifier")
            # Grok is recognised by the identifier of its desktop app, not the browser or terminal version.
            self.bundle(shared, "Grok Bot", "ai.example.other")
            grok = self.bundle(own, "Grok Bot", "com.anysphere.sand")
            muse = self.bundle(shared, "Muse", "com.meta.endo")
            duet = self.bundle(own, "Claude Duet", "com.anthropic.aibo.macOS")
            build = self.bundle(own, "Cursor", "com.todesktop.230313mzl4w4u92")
            self.assertEqual(mac.app_files(), [codex, antigravity, claude, hermes, grok, muse, duet, build])
            self.assertEqual(len(mac.app_files()), len(feeds.NAMES))

    def test_hermes_records_are_found_where_each_system_keeps_them(self):
        import system_other
        import system_windows
        self.assertEqual(mac.hermes_data(), self.home / ".hermes")
        self.assertEqual(system_other.hermes_data(), self.home / ".hermes")
        with patch.dict("os.environ", {"LOCALAPPDATA": str(self.home / "Local")}):
            self.assertEqual(system_windows.hermes_data(), self.home / "Local/hermes")
        with patch.dict("os.environ"):
            os.environ.pop("LOCALAPPDATA", None)
            self.assertEqual(system_windows.hermes_data(), self.home / "AppData/Local/hermes")

    def app_in(self, folder, writable=True):
        """The packaged app at work in `folder`, on a disk that can be written or not. Answers its program."""
        exe = folder / "Howlbox.app/Contents/MacOS/Howlbox"
        # Windows, where these tests run as well, knows neither the question nor its answer.
        disk = {"statvfs": lambda path: SimpleNamespace(f_flag=0 if writable else 1), "ST_RDONLY": 1}
        for patched in (patch.multiple(sys, frozen=True, executable=str(exe), create=True), *(patch.object(mac.os, name, value, create=True) for name, value in disk.items())):
            patched.start()
            self.addCleanup(patched.stop)
        return str(exe)

    def test_sign_in_writes_and_removes_only_our_launch_agent(self):
        agents = self.home / "Library/LaunchAgents"
        other = agents / "com.example.other.plist"
        agents.mkdir(parents=True)
        other.write_bytes(plistlib.dumps({"Label": "com.example.other"}))
        self.assertEqual(mac.current_startup(), "")
        exe = self.app_in(self.home / "Applications")
        mac.set_startup(True)
        ours = agents / (mac.LABEL + ".plist")
        # RunAtLoad starts it once, at sign-in. Without KeepAlive a panel that was put away stays away.
        self.assertEqual(plistlib.loads(ours.read_bytes()), {
            "Label": mac.LABEL, "ProgramArguments": [exe, OPTION], "RunAtLoad": True, "ProcessType": "Interactive",
            "AssociatedBundleIdentifiers": mac.LABEL})
        if sys.platform != "win32":
            # launchd ignores entries that group or others can write.
            self.assertEqual(stat.S_IMODE(ours.stat().st_mode), 0o644)
        self.assertEqual(mac.current_startup(), mac.startup_command())
        self.assertIn("Howlbox.app", mac.startup_command())
        with patch.object(sys, "frozen", False):
            # Started from source, the saved entry points at another program.
            self.assertNotEqual(mac.current_startup(), mac.startup_command())
            self.assertEqual(Path(shlex.split(mac.startup_command())[-2]).name, "app.py")
        mac.set_startup(False)
        mac.set_startup(False)
        self.assertEqual(sorted(p.name for p in agents.iterdir()), [other.name])
        self.assertEqual(mac.current_startup(), "")

    def run_aside(self, first):
        """The packaged app at work from the passing place macOS gives a download, with its `first` place as the system tells it."""
        self.app_in(self.home / "AppTranslocation/11111111/d", writable=False)
        asked = patch.object(first_place, "_asked", lambda app: first)
        asked.start()
        self.addCleanup(asked.stop)

    def test_an_app_in_applications_that_macos_runs_from_a_passing_place_starts_at_sign_in_from_applications(self):
        # This is how one runs that still bears the browser's mark, as when our installer could not take it off.
        self.run_aside(self.home / "Applications/Howlbox.app")
        mac.set_startup(True)
        entry = plistlib.loads((self.home / "Library/LaunchAgents" / (mac.LABEL + ".plist")).read_bytes())
        self.assertEqual(entry["ProgramArguments"], [str(self.home / "Applications/Howlbox.app/Contents/MacOS/Howlbox"), OPTION])

    @unittest.skipIf(sys.platform == "win32", "this account may not make links there")
    def test_applications_is_known_however_the_system_writes_it(self):
        (self.home / "Applications/Howlbox.app").mkdir(parents=True)
        (self.home / "another way").symlink_to(self.home / "Applications")
        self.run_aside(self.home / "another way/Howlbox.app")
        self.assertFalse(mac.not_installed())

    def test_a_download_that_was_never_moved_is_still_refused(self):
        for first in (self.home / "Downloads/Howlbox.app", Path("/Volumes/Howlbox/Howlbox.app"), None):
            with self.subTest(first=first):
                self.run_aside(first)
                with self.assertRaises(NotInstalled):
                    mac.set_startup(True)

    def test_an_app_in_downloads_is_not_installed_though_it_could_be_written_there(self):
        # macOS runs one from a passing place only while it bears the browser's mark and nobody has moved it.
        self.app_in(self.home / "Downloads")
        self.assertTrue(mac.not_installed())
        with self.assertRaises(NotInstalled):
            mac.set_startup(True)
        self.app_in(self.home / "Applications")
        self.assertFalse(mac.not_installed())

    @unittest.skipIf(sys.platform == "win32", "this account may not make links there")
    def test_downloads_is_known_though_it_leads_to_another_disk(self):
        (self.home / "another disk/Howlbox.app").mkdir(parents=True)
        (self.home / "Downloads").symlink_to(self.home / "another disk")
        self.app_in(self.home / "another disk")
        self.assertTrue(mac.not_installed())

    def test_from_source_the_entry_names_no_app_it_belongs_to(self):
        mac.set_startup(True)
        entry = plistlib.loads((self.home / "Library/LaunchAgents" / (mac.LABEL + ".plist")).read_bytes())
        self.assertEqual(set(entry), {"Label", "ProgramArguments", "RunAtLoad", "ProcessType"})

    def test_an_app_that_will_not_be_there_at_the_next_sign_in_is_refused_before_anything_is_written(self):
        # A disk image, or the place from which macOS opens a download that was never moved: neither can be written.
        self.app_in(self.home / "Volumes/Howlbox", writable=False)
        with self.assertRaises(NotInstalled):
            mac.set_startup(True)
        self.assertFalse((self.home / "Library").exists())
        mac.set_startup(False)
        # From source it is Python that lies there. The one macOS brings cannot be written either, and stays.
        with patch.object(sys, "frozen", False):
            mac.set_startup(True)
            self.assertEqual(mac.current_startup(), mac.startup_command())

    def asked(self, status):
        """macOS's own word on our entry, made up. Answers what it was asked about."""
        asked = []
        service = SimpleNamespace(statusForLegacyURL_=lambda address: asked.append(address) or status)
        libraries = {"objc": SimpleNamespace(autorelease_pool=nullcontext, lookUpClass=lambda name: service, error=LookupError),
                     "Foundation": SimpleNamespace(NSBundle=SimpleNamespace(bundleWithPath_=lambda path: SimpleNamespace(load=lambda: True)),
                                                   NSURL=SimpleNamespace(fileURLWithPath_=lambda path: path))}
        patched = patch.dict(sys.modules, libraries)
        patched.start()
        self.addCleanup(patched.stop)
        return asked

    def test_an_entry_the_user_switched_off_in_system_settings_counts_as_none(self):
        mac.set_startup(True)
        ours = self.home / "Library/LaunchAgents" / (mac.LABEL + ".plist")
        # Not registered, on, switched off, not found: the entry lies there all the same, and only one of them keeps macOS from it.
        for status, starts in ((0, True), (1, True), (2, False), (3, True)):
            with self.subTest(status=status):
                asked = self.asked(status)
                self.assertEqual(mac.current_startup(), mac.startup_command() if starts else "")
                self.assertEqual(asked, [str(ours)])

    def test_switching_on_what_is_switched_off_there_says_so_and_leaves_the_entry_for_the_user_to_allow(self):
        self.asked(2)
        with self.assertRaises(SwitchedOff):
            mac.set_startup(True)
        # Without the entry it would not be among the things that can be allowed there.
        self.assertTrue((self.home / "Library/LaunchAgents" / (mac.LABEL + ".plist")).is_file())
        mac.set_startup(False)
        self.assertEqual(list((self.home / "Library/LaunchAgents").iterdir()), [])

    def test_where_macos_cannot_be_asked_the_entry_counts(self):
        mac.set_startup(True)

        def older(name):
            raise LookupError("macOS 12 knows no such class")
        self.asked(2)
        with patch.object(sys.modules["objc"], "lookUpClass", older):
            self.assertEqual(mac.current_startup(), mac.startup_command())
        with patch.dict(sys.modules, {"objc": None, "Foundation": None}):
            self.assertEqual(mac.current_startup(), mac.startup_command())

    @unittest.skipUnless(sys.platform == "darwin", "asks macOS itself")
    def test_macos_itself_says_nothing_against_an_entry_it_does_not_know(self):
        try:
            import objc  # noqa: F401
        except ImportError:
            self.skipTest("without the window library nothing is asked")
        self.assertIs(mac._switched_off(self.home / "Library/LaunchAgents/no.such.entry.plist"), False)

    def test_an_unreadable_sign_in_entry_is_an_error(self):
        # The panel takes an OSError for an entry that starts nothing.
        agents = self.home / "Library/LaunchAgents"
        agents.mkdir(parents=True)
        for damaged in (b"not a property list", b"<?xml version='1.0'?><plist><dict><key>ProgramArguments</key>",
                        plistlib.dumps(["a list"]), plistlib.dumps({"Label": mac.LABEL}),
                        plistlib.dumps({"ProgramArguments": "a string"}), plistlib.dumps({"ProgramArguments": [1]})):
            (agents / (mac.LABEL + ".plist")).write_bytes(damaged)
            with self.assertRaises(OSError):
                mac.current_startup()

    def test_a_failed_save_leaves_no_draft_behind(self):
        agents = self.home / "Library/LaunchAgents"
        with patch.object(Path, "replace", side_effect=PermissionError()), self.assertRaises(OSError):
            mac.set_startup(True)
        self.assertEqual(list(agents.iterdir()), [])


class Commands(unittest.TestCase):
    def run_with(self, returncode=0, error=None):
        seen = []

        def fake(command, **options):
            seen.append((list(command), Path(command[-1]).read_bytes() if command[0].endswith("afplay") else None))
            if error:
                raise error
            return SimpleNamespace(returncode=returncode)
        return seen, patch.object(mac.subprocess, "run", side_effect=fake)

    def test_apps_come_forward_by_identifier(self):
        seen, runner = self.run_with()
        with runner:
            for app in range(len(feeds.NAMES)):
                mac.foreground(app)
        self.assertEqual([command for command, _ in seen], [
            ["/usr/bin/open", "-b", "com.openai.codex"], ["/usr/bin/open", "-b", "com.google.antigravity"],
            ["/usr/bin/open", "-b", "com.anthropic.claudefordesktop"], ["/usr/bin/open", "-a", "Hermes"],
            ["/usr/bin/open", "-b", "com.anysphere.sand"],
            ["/usr/bin/open", "-b", "com.meta.endo"],
            ["/usr/bin/open", "-b", "com.anthropic.aibo.macOS"], ["/usr/bin/open", "-b", "com.todesktop.230313mzl4w4u92"]])
        seen, runner = self.run_with(returncode=1)
        with runner, self.assertRaises(FileNotFoundError):
            mac.foreground(2)

    def test_a_link_can_be_handed_to_one_app(self):
        seen, runner = self.run_with()
        with runner:
            mac.open_in(feeds.NAMES.index("Claude Duet"), "https://claude.ai/duet/chan_1")
        self.assertEqual(seen[0][0], ["/usr/bin/open", "-b", "com.anthropic.aibo.macOS", "https://claude.ai/duet/chan_1"])
        seen, runner = self.run_with(returncode=1)
        with runner, self.assertRaises(OSError):
            mac.open_in(feeds.NAMES.index("Claude Duet"), "https://claude.ai/duet/chan_1")

    def test_links_open_or_report_a_missing_handler(self):
        seen, runner = self.run_with()
        with runner:
            mac.open_uri("codex://threads/abc")
        self.assertEqual(seen[0][0], ["/usr/bin/open", "codex://threads/abc"])
        # The caller falls back to the app window on OSError only.
        for failure in (dict(returncode=1), dict(error=subprocess.TimeoutExpired("open", 10))):
            seen, runner = self.run_with(**failure)
            with runner, self.assertRaises(OSError):
                mac.open_uri("codex://threads/abc")
            seen, runner = self.run_with(**failure)
            with runner, self.assertRaises(FileNotFoundError):
                mac.foreground(0)

    def test_sounds_play_from_a_file_that_is_removed_afterwards(self):
        seen, runner = self.run_with()
        with runner:
            mac.play_wave(b"RIFF wave bytes")
        command, played = seen[0]
        self.assertEqual(command[0], "/usr/bin/afplay")
        self.assertEqual(played, b"RIFF wave bytes")
        self.assertFalse(Path(command[-1]).exists())
        # The player thread only survives RuntimeError and OSError.
        for failure in (dict(returncode=1), dict(error=subprocess.TimeoutExpired("afplay", 10))):
            seen, runner = self.run_with(**failure)
            with runner, self.assertRaises(RuntimeError):
                mac.play_wave(b"RIFF")
            self.assertFalse(Path(seen[0][0][-1]).exists())

    def test_exact_selection_and_view_checks_wait_for_accessibility_support(self):
        self.assertIs(mac.open_antigravity("an-id"), False)
        self.assertIsNone(mac.codex_foreground())
        self.assertEqual(mac.visible_questions(1, {"q": "Question"}), set())


def cursor(width, height, x, y):
    """A shape of the pointer: how large it is, and the spot in it that points."""
    return SimpleNamespace(image=lambda: SimpleNamespace(size=lambda: SimpleNamespace(width=width, height=height)), hotSpot=lambda: SimpleNamespace(x=x, y=y))


TEXT, ARROW, HAND = cursor(23, 22, 12, 11), cursor(28, 40, 5, 5), cursor(32, 32, 16, 17)


class TextBox(unittest.TestCase):
    """Whether the pointer lies in the text box at the foot of Claude's window. The screen is 1000 high, and the window of process 7 ends at 900."""

    def window(self, process=7, layer=0, x=100, y=50, width=800, height=850):
        return {"kCGWindowOwnerPID": process, "kCGWindowLayer": layer, "kCGWindowBounds": {"X": x, "Y": y, "Width": width, "Height": height}}

    def ask(self, x=500, y=840, shape=TEXT, windows=None, screens=1000, **cursors):
        """`x` and `y` count from the screen's upper left, as the windows do. The system counts the pointer's place from the lower left."""
        kinds = {"currentSystemCursor": lambda: shape, "IBeamCursor": lambda: TEXT, **cursors}
        appkit = SimpleNamespace(NSCursor=SimpleNamespace(**{name: one for name, one in kinds.items() if one}),
                                 NSEvent=SimpleNamespace(mouseLocation=lambda: SimpleNamespace(x=x, y=1000 - y)),
                                 NSScreen=SimpleNamespace(screens=lambda: [SimpleNamespace(frame=lambda: SimpleNamespace(size=SimpleNamespace(width=1500, height=screens)))] if screens else []))
        with patch.dict(sys.modules, {"AppKit": appkit, "objc": SimpleNamespace(autorelease_pool=nullcontext)}), \
                patch.object(mac, "_windows", return_value=[self.window()] if windows is None else windows):
            return mac.in_text_box(7)

    def test_a_pointer_with_the_shape_for_text_at_the_foot_of_the_window_is_in_its_box(self):
        self.assertTrue(self.ask())
        self.assertTrue(self.ask(y=780), "the box grows upward with what is written in it")

    def test_over_the_words_further_up_or_beside_the_window_it_is_not(self):
        for name, place in (("above", dict(y=600)), ("under", dict(y=910)), ("left", dict(x=90)), ("right", dict(x=905))):
            self.assertFalse(self.ask(**place), name)

    def test_over_a_button_beside_the_box_it_is_not(self):
        for shape in (ARROW, HAND, None):
            self.assertFalse(self.ask(shape=shape))

    def test_a_pointer_the_user_has_made_larger_is_known_as_well(self):
        self.assertTrue(self.ask(shape=cursor(46, 44, 24, 22)))
        self.assertFalse(self.ask(shape=cursor(64, 64, 32, 34)), "a larger hand is a hand")

    def test_what_lies_over_the_window_there_has_the_pointer(self):
        small = dict(x=400, y=800, width=300, height=100)
        self.assertFalse(self.ask(windows=[self.window(process=8, **small), self.window()]), "a window of another app")
        self.assertFalse(self.ask(windows=[self.window(process=8, layer=3, **small), self.window()]), "a panel that floats")
        self.assertTrue(self.ask(windows=[self.window(process=8, layer=24, x=0, y=0, width=1500, height=1000), self.window()]),
                        "a sheet over the whole screen lets the pointer through")
        self.assertTrue(self.ask(windows=[self.window(process=8, x=0, y=0, width=300, height=300), self.window()]), "one that lies elsewhere")
        self.assertFalse(self.ask(windows=[]))

    def test_where_the_system_does_not_tell_the_answer_is_no(self):
        self.assertFalse(self.ask(currentSystemCursor=None), "a later macOS may not tell the shape")
        self.assertFalse(self.ask(screens=0))
        with patch.dict(sys.modules, {"AppKit": None, "objc": None}):
            self.assertFalse(mac.in_text_box(7))


class InFront(unittest.TestCase):
    """Whether Claude is in front, as macOS tells every program without being asked for leave."""

    def ask(self, identifier):
        app = identifier and SimpleNamespace(bundleIdentifier=lambda: identifier, processIdentifier=lambda: 7)
        workspace = SimpleNamespace(frontmostApplication=lambda: app)
        libraries = {"AppKit": SimpleNamespace(NSWorkspace=SimpleNamespace(sharedWorkspace=lambda: workspace)),
                     "objc": SimpleNamespace(autorelease_pool=nullcontext)}
        with patch.dict(sys.modules, libraries):
            return mac.claude_foreground()

    def test_claude_in_front_is_told_without_a_title(self):
        self.assertEqual(self.ask("com.anthropic.claudefordesktop"), (7, None))

    def test_another_app_or_none_in_front_is_not_claude(self):
        for identifier in ("com.apple.finder", "com.anthropic.claudefordesktop.helper", None):
            self.assertIsNone(self.ask(identifier), identifier)

    def test_without_the_window_library_nothing_is_known(self):
        # The readers also run without it, as in these tests.
        with patch.dict(sys.modules, {"AppKit": None, "objc": None}):
            self.assertIsNone(mac.claude_foreground())

    @unittest.skipUnless(sys.platform == "darwin", "asks macOS itself")
    def test_the_system_says_where_its_windows_lie(self):
        try:
            import objc  # noqa: F401
        except ImportError:
            self.skipTest("without the window library nothing is asked")
        for window in mac._windows():
            self.assertLessEqual({"kCGWindowBounds", "kCGWindowLayer", "kCGWindowOwnerPID"}, set(window))
        self.assertIn(mac.in_text_box(os.getpid()), (True, False))

    @unittest.skipUnless(sys.platform == "darwin", "asks macOS itself")
    def test_the_system_says_when_the_computer_was_last_used(self):
        used, now = mac.last_used(), time.time()
        self.assertLessEqual(used, now)
        self.assertGreater(used, now - 10**8)


class PreferredLanguages(unittest.TestCase):
    """The languages the user has put in order in System Settings."""

    def test_they_come_in_the_users_order(self):
        libraries = {"Foundation": SimpleNamespace(NSLocale=SimpleNamespace(preferredLanguages=lambda: ("zh-Hant-TW", "en-TW"))),
                     "objc": SimpleNamespace(autorelease_pool=nullcontext)}
        with patch.dict(sys.modules, libraries):
            self.assertEqual(mac.preferred_languages(), ["zh-Hant-TW", "en-TW"])

    def test_without_the_window_library_none_are_known(self):
        with patch.dict(sys.modules, {"Foundation": None, "objc": None}):
            self.assertEqual(mac.preferred_languages(), [])

    @unittest.skipUnless(sys.platform == "darwin", "asks macOS itself")
    def test_macos_tells_them(self):
        try:
            import objc  # noqa: F401
        except ImportError:
            self.skipTest("without the window library nothing is asked")
        # macOS lets one program be started as if its user preferred other languages, so whoever runs this may prefer any.
        for told in (["zh-Hans-CN"], ["fr-CH", "de-CH"]):
            asked = subprocess.run([sys.executable, "-B", "-c", "import system_macos; print(*system_macos.preferred_languages())",
                                    "-AppleLanguages", f"({', '.join(told)})"], cwd=Path(mac.__file__).parent, capture_output=True, text=True)
            self.assertEqual((asked.stdout.split(), asked.returncode), (told, 0), asked.stderr)


class OpenAgain(unittest.TestCase):
    """macOS opens at sign-in what was open at sign-out, unless the program says that something else starts it."""

    def tell(self, allowed, app):
        with patch.dict(sys.modules, {"AppKit": SimpleNamespace(NSApp=lambda: app)}):
            return mac.open_again(allowed)

    def test_the_program_says_no_and_takes_it_back(self):
        said = []
        app = SimpleNamespace(disableRelaunchOnLogin=lambda: said.append("no"), enableRelaunchOnLogin=lambda: said.append("yes"))
        self.assertIs(self.tell(False, app), True)
        self.assertIs(self.tell(True, app), True)
        self.assertEqual(said, ["no", "yes"])

    def test_before_there_is_a_window_nobody_can_be_told(self):
        self.assertIs(self.tell(False, None), False)
        with patch.dict(sys.modules, {"AppKit": None}):
            self.assertIs(mac.open_again(False), False)


class OpenAlready(unittest.TestCase):
    """Whether the app is open in another process."""

    def ask(self, *processes):
        asked = []
        apps = [SimpleNamespace(processIdentifier=lambda number=number: number) for number in processes]
        library = SimpleNamespace(NSRunningApplication=SimpleNamespace(runningApplicationsWithBundleIdentifier_=lambda name: asked.append(name) or apps))
        with patch.dict(sys.modules, {"AppKit": library}):
            answer = mac.open_already()
        self.assertEqual(asked, [mac.LABEL])
        return answer

    def test_this_process_is_none_and_any_other_of_the_app_is_one(self):
        self.assertIs(self.ask(), False)
        self.assertIs(self.ask(os.getpid()), False)
        self.assertIs(self.ask(os.getpid(), 1), True)

    def test_without_the_window_library_nothing_is_known(self):
        with patch.dict(sys.modules, {"AppKit": None}):
            self.assertIs(mac.open_already(), False)

    @unittest.skipUnless(sys.platform == "darwin", "asks macOS itself")
    def test_macos_knows_an_app_that_is_open(self):
        try:
            import AppKit  # noqa: F401
        except ImportError:
            self.skipTest("without the window library nothing is asked")
        with patch.object(mac, "LABEL", "com.apple.finder"):
            self.assertIs(mac.open_already(), True)
        with patch.object(mac, "LABEL", "no.such.app"):
            self.assertIs(mac.open_already(), False)


class Wiring(unittest.TestCase):
    def test_macos_selects_this_backend(self):
        if sys.platform == "darwin":
            for name in mac.__all__:
                self.assertIs(getattr(system, name), getattr(mac, name), name)

    def test_the_hermes_source_reads_where_the_backend_points(self):
        self.assertEqual(desktop_feeds.HERMES_DB, system.hermes_data() / "state.db")

    def test_wording_follows_the_system(self):
        tray = "隐藏到系统托盘"
        sign_in = "登录 Windows 后自动启动"
        with patch.object(languages.sys, "platform", "win32"):
            self.assertEqual(languages.translate("zh-CN", tray), tray)
            self.assertEqual(languages.translate("en", sign_in), "Start when I sign in to Windows")
            self.assertIn("∧", languages.translate("en", "从 ∧ 拖出图标即可常显。重新打开程序也能找回面板。"))
        with patch.object(languages.sys, "platform", "darwin"):
            self.assertEqual(languages.translate("zh-CN", tray), "隐藏到菜单栏")
            self.assertEqual(languages.translate("en", tray), "Hide in menu bar")
            for lang in languages.LANGUAGES:
                for source in (tray, sign_in, "从 ∧ 拖出图标即可常显。重新打开程序也能找回面板。"):
                    text = languages.translate(lang, source)
                    self.assertNotIn("Windows", text)
                    self.assertNotIn("∧", text)
                    self.assertNotIn("托盘", text)
                    self.assertNotIn("tray", text.lower())
                    self.assertNotIn("Infobereich", text)
                    self.assertNotIn("Taskleiste", text)


if __name__ == "__main__":
    unittest.main()
