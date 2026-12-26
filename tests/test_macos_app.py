"""The finished Howlbox.app and its disk image, checked from outside.

These run only when HOWLBOX_APP names a built app; build_macos.py sets it, and HOWLBOX_DMG for the disk image:

    HOWLBOX_APP=dist/Howlbox.app HOWLBOX_DMG=dist/Howlbox-2.1.0-arm64.dmg panel/.venv/bin/python -B -m unittest -v tests.test_macos_app

HOWLBOX_KIND, if set, is the kind of Mac the app was built for (arm64, x86_64 or universal2).

The app is asked with `--self-check`, which opens no window and reads no app's records, in an empty environment
and from another folder, as when it is opened from the Finder. The history and settings it is shown are made up.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import alerts
import build_macos
import disk_window
import feeds

ROOT = Path(__file__).resolve().parent.parent
APP = Path(os.environ["HOWLBOX_APP"]).resolve() if os.environ.get("HOWLBOX_APP") else None
DMG = Path(os.environ["HOWLBOX_DMG"]).resolve() if os.environ.get("HOWLBOX_DMG") else None
ZIP = Path(os.environ["HOWLBOX_ZIP"]).resolve() if os.environ.get("HOWLBOX_ZIP") else None
KIND = os.environ.get("HOWLBOX_KIND")
# The processors an app for each kind of Mac runs on, as `lipo` names them.
PROCESSORS = {"arm64": {"arm64"}, "x86_64": {"x86_64"}, "universal2": {"arm64", "x86_64"}}
SHARED = {"alerts", "claude_steps", "claude_views", "claude_way", "desktop_feeds", "feeds", "grok", "languages", "questions", "receipts", "system", "tones",
          "system_macos", "usage", "usage_antigravity", "usage_claude", "usage_codex", "usage_grok", "usage_hermes", "vendor_tool"}
# The first bytes of a program or library for a Mac, of one kind of processor or of several.
MACH_O = {bytes.fromhex(magic) for magic in ("cffaedfe", "cefaedfe", "cafebabe", "cafebabf")}
# Where a library may come from: the app itself, or the system.
OWN_OR_SYSTEM = ("@rpath/", "@loader_path/", "@executable_path/", "/usr/lib/", "/System/Library/")


def program(app):
    return app / "Contents" / "MacOS" / build_macos.NAME


def ask(command, *arguments):
    """What `--self-check` reports, asked with nothing in the environment and from the top folder."""
    asked = subprocess.run([*map(str, command), "--self-check", *arguments], capture_output=True, text=True, env={}, cwd="/")
    if asked.returncode:
        raise AssertionError(f"the check ended with {asked.returncode}: {asked.stderr}")
    return json.loads(asked.stdout)


def from_source(*arguments):
    return ask([sys.executable, "-B", ROOT / "panel" / "packaged.py"], *arguments)


def inside(path, folder):
    return Path(path).resolve().is_relative_to(folder)


@unittest.skipUnless(APP, "HOWLBOX_APP names no built app")
class InsideTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.source = ask([program(APP)]), from_source()
        cls.resources = APP / "Contents" / "Resources"

    def test_it_knows_that_it_is_packaged_and_carries_this_version(self):
        self.assertTrue(self.report["packaged"])
        self.assertEqual(self.report["version"], alerts.VERSION)
        self.assertTrue(inside(self.report["home"], APP))

    def test_every_place_the_panel_looks_for_is_there_inside_the_app(self):
        self.assertEqual(set(self.report["places"]), set(self.source["places"]))
        for name, place in self.report["places"].items():
            self.assertTrue(place["there"], name)
            self.assertTrue(inside(place["path"], APP), name)

    def test_the_places_lie_as_they_lie_in_the_repository(self):
        def lying(report):
            return {name: Path(place["path"]).relative_to(report["home"]).as_posix() for name, place in report["places"].items()}
        self.assertEqual(lying(self.report), lying(self.source))

    def test_our_own_modules_are_the_same_as_from_source_and_are_read_inside_the_app(self):
        self.assertEqual(set(self.report["modules"]), set(self.source["modules"]))
        self.assertEqual(SHARED - set(self.report["modules"]), set())
        self.assertEqual([name for name, file in self.report["modules"].items() if not inside(file, APP)], [])

    def test_what_draws_the_window_can_be_loaded(self):
        self.assertEqual(self.report["window"], {"webview": True, "webview.platforms.cocoa": True})

    def test_in_a_folder_that_can_be_written_it_starts_the_panel_and_not_its_installer(self):
        self.assertEqual((self.report["installer"], self.source["installer"]), (False, False))

    def test_every_piece_of_the_gallery_hangs(self):
        self.assertTrue(self.report["pieces"])
        self.assertEqual(self.report["pieces"], self.source["pieces"])

    def test_the_app_holds_the_tracked_files_and_switzer_as_they_lie_here_and_no_others_beside_them(self):
        files = build_macos.shipped(build_macos.tracked(*build_macos.FOLDERS, *build_macos.ALONE))
        self.assertEqual(build_macos.switzer.wrong(self.resources), [], "Switzer is known by its SHA-256, so it need not lie here")
        self.assertEqual([name for name in files if not (self.resources / name).is_file()
                          or (self.resources / name).read_bytes() != (ROOT / name).read_bytes()], [])
        held = {path.relative_to(self.resources).as_posix() for folder in build_macos.FOLDERS
                for path in (self.resources / folder).rglob("*") if path.is_file()}
        self.assertEqual(held, {name for name in (*files, *build_macos.switzer.FILES) if name.startswith(tuple(f"{folder}/" for folder in build_macos.FOLDERS))})

    def test_the_shared_modules_beside_the_panel_are_tracked_ones_and_unchanged(self):
        beside = sorted(path.relative_to(self.resources).as_posix() for path in (self.resources / "src" / "howlbox").glob("*.py"))
        self.assertEqual(SHARED - {Path(name).stem for name in beside}, set())
        self.assertEqual(set(beside) - set(build_macos.tracked()), set())
        self.assertEqual([name for name in beside if (self.resources / name).read_bytes() != (ROOT / name).read_bytes()], [])

    @unittest.skipUnless(KIND, "HOWLBOX_KIND names no kind of Mac")
    def test_the_program_is_for_the_kind_of_mac_it_was_built_for(self):
        told = subprocess.run(["/usr/bin/lipo", "-archs", str(program(APP))], capture_output=True, text=True, check=True).stdout
        self.assertEqual(set(told.split()), PROCESSORS[KIND])
        oldest = plistlib.loads((APP / "Contents" / "Info.plist").read_bytes())["LSMinimumSystemVersion"]
        self.assertEqual(oldest == "11.0", KIND == "arm64")

    def test_the_marks_the_style_sheet_names_are_in_the_app(self):
        sheet = (self.resources / "panel" / "styles" / "marks.css").read_text("utf8")
        named = set(re.findall(r"url\(\.\./app-marks/([\w-]+\.png)\)", sheet))
        self.assertIn("claude.png", named)
        self.assertEqual({path.name for path in (self.resources / "panel" / "app-marks").iterdir()}, named)

    def test_the_folder_for_a_users_own_marks_is_not_in_the_app(self):
        self.assertFalse((self.resources / "panel" / "marks").exists())

    def test_the_app_says_who_it_is(self):
        about = plistlib.loads((APP / "Contents" / "Info.plist").read_bytes())
        self.assertEqual((about["CFBundleIdentifier"], about["CFBundleName"]), (build_macos.IDENTIFIER, build_macos.NAME))
        self.assertEqual((about["CFBundleShortVersionString"], about["CFBundleVersion"]), (alerts.VERSION, alerts.VERSION))
        self.assertTrue(program(APP).is_file())
        self.assertTrue((self.resources / about["CFBundleIconFile"]).is_file())
        self.assertTrue(about["LSMinimumSystemVersion"])

    def test_the_licences_of_what_it_holds_travel_with_it(self):
        # The file opens with THIRD_PARTY.md, which names every library; what counts is each library's own part.
        parts = (self.resources / "Notices.txt").read_text("utf8").split("=" * 80)
        versions = {build_macos.canonical(name): version for name, version in build_macos.pins(build_macos.PINS.read_text("utf8")).items()}
        own = {}
        for part in parts:
            head = re.match(r"\s*(\S+) (\S+)\nLicence: (.+)\n", part)
            if head:
                own[build_macos.canonical(head[1])] = (head[2], head[3], part)
        self.assertEqual({name: own.get(name, ("missing",))[0] for name in map(build_macos.canonical, build_macos.BUNDLED)},
                         {name: versions[name] for name in map(build_macos.canonical, build_macos.BUNDLED)})
        self.assertEqual([name for name, (_, licence, _) in own.items() if licence == "not named"], [])
        for name, words in (("pywebview", "Redistribution and use in source and binary forms"), ("pyinstaller", "GNU GENERAL PUBLIC LICENSE"),
                            ("bottle", "Permission is hereby granted"), ("pyobjc-framework-cocoa", "Permission is hereby granted")):
            self.assertIn(words, own[name][2], name)
        self.assertTrue(any(part.lstrip().startswith("CPython 3.") and "PYTHON SOFTWARE FOUNDATION LICENSE" in part for part in parts))

    def test_nothing_in_it_needs_a_library_from_outside_the_app_and_the_system(self):
        foreign = []
        for path in (APP / "Contents").rglob("*"):
            if path.is_symlink() or not path.is_file():
                continue
            with path.open("rb") as file:
                if file.read(4) not in MACH_O:
                    continue
            lines = subprocess.run(["/usr/bin/otool", "-L", str(path)], capture_output=True, text=True, check=True).stdout.splitlines()
            foreign += [f"{path.name}: {line.split()[0]}" for line in lines if line.startswith("\t") and not line.strip().startswith(OWN_OR_SYSTEM)]
        self.assertEqual(foreign, [])

    def test_it_is_sealed_but_signed_by_nobody(self):
        told = subprocess.run(["/usr/bin/codesign", "-dv", str(APP)], capture_output=True, text=True).stderr
        self.assertIn("Signature=adhoc", told)
        self.assertIn("TeamIdentifier=not set", told)

    def test_the_seal_still_holds_after_the_app_has_run(self):
        ask([program(APP)])
        self.assertEqual([str(path) for path in APP.rglob("__pycache__")], [])
        sealed = subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(APP)], capture_output=True, text=True)
        self.assertEqual((sealed.returncode, sealed.stderr), (0, ""))


@unittest.skipUnless(APP, "HOWLBOX_APP names no built app")
class WhatWasThereBefore(unittest.TestCase):
    """An upgrade: the app is shown the history and the settings an earlier version left. All of it is made up."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "Howlbox"
        self.folder.mkdir()
        store = feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            for app in range(len(feeds.NAMES)):
                for number in range(app + 1):
                    store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (app, f"made-up-{app}-{number}", f"conversation-{app}",
                                    f"Made-up title {app}", f"Made-up reply {number} of app {app}.", 1000.0 + app * 10 + number, number % 2))
                store.c.execute("insert into sync values(?,?,?)", (app, 2000.0, 900.0))
        store.c.close()

    def keep(self, name, settings):
        (self.folder / name).write_text(json.dumps(settings), "utf8")

    def both(self):
        """What the source and the app each show of a copy of the folder."""
        copy = self.folder.with_name("copy")
        shutil.copytree(self.folder, copy)
        return from_source(f"--data={self.folder}")["shown"], ask([program(APP)], f"--data={copy}")["shown"]

    def test_history_and_settings_of_an_earlier_install_load_as_they_do_from_source(self):
        self.keep("settings.json", {"pos": [40, 60], "compact": False, "pinned": False, "rows": 5, "sound": True, "volume": 30,
                                    "tones": ["off", "water", "glass", "drum", "glass", "flute", "pulse"],
                                    "visible": [*feeds.NAMES[:5], "ZCode", "Kimi"], "sync_reads": False, "language": "zh-CN"})
        source, app = self.both()
        self.assertEqual(app, source)
        self.assertEqual(app["connected"], ["gpt", "ag", "claude", "hermes", "grok"])
        self.assertEqual(app["replies"], {"gpt": 1, "ag": 2, "claude": 3, "hermes": 4, "grok": 5})
        self.assertEqual(app["unread"], {"gpt": 0, "ag": 1, "claude": 1, "hermes": 2, "grok": 2})
        self.assertEqual((app["settings"]["language"], app["settings"]["volume"], app["settings"]["sync"], app["pinned"]), ("zh-CN", 30, False, False))

    def test_the_web_panels_own_settings_load_as_they_do_from_source(self):
        self.keep("settings.json", {"visible": list(feeds.NAMES), "language": "en"})
        self.keep("panel.json", {"visible": ["Claude Code", "Hermes"], "usage_allowed": [], "language": "de", "motion": "rich",
                                 "wake": False, "pinned": True, "welcomed": True})
        source, app = self.both()
        self.assertEqual(app, source)
        self.assertEqual(app["connected"], ["claude", "hermes"])
        self.assertEqual(app["replies"], {"claude": 3, "hermes": 4})
        self.assertEqual((app["settings"]["language"], app["settings"]["motion"], app["settings"]["wake"]), ("de", "rich", False))

    def test_looking_at_the_folder_changes_nothing_in_it(self):
        self.keep("settings.json", {"visible": list(feeds.NAMES)})
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        shown = ask([program(APP)], f"--data={self.folder}")["shown"]
        self.assertEqual(len(shown["connected"]), len(feeds.NAMES))
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)

    def test_a_reply_written_but_not_yet_folded_into_the_history_file_is_counted(self):
        # A panel that is running may hold replies beside the history file. The file alone would be one reply short.
        self.keep("settings.json", {"visible": list(feeds.NAMES)})
        writer = sqlite3.connect(self.folder / "inbox.sqlite")
        self.addCleanup(writer.close)
        writer.execute("pragma journal_mode=wal")
        writer.execute("pragma wal_autocheckpoint=0")
        with writer:
            writer.execute("insert into notes values(?,?,?,?,?,?,?)", (0, "made-up-late", "conversation-0", "Made-up title 0", "A made-up reply written last.", 5000.0, 1))
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        self.assertIn("inbox.sqlite-wal", before)
        app = ask([program(APP)], f"--data={self.folder}")["shown"]
        self.assertEqual((app["replies"]["gpt"], app["unread"]["gpt"]), (2, 1))
        self.assertEqual(app, from_source(f"--data={self.folder}")["shown"])
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "the leave to look into a folder cannot be taken from this account")
    def test_a_folder_that_may_not_be_looked_into_is_told_as_unreadable_and_not_as_empty(self):
        self.keep("settings.json", {"visible": list(feeds.NAMES)})
        self.folder.chmod(0o600)
        self.addCleanup(self.folder.chmod, 0o700)
        asked = subprocess.run([str(program(APP)), "--self-check", f"--data={self.folder}"], capture_output=True, text=True, env={}, cwd="/")
        self.assertEqual((asked.returncode, asked.stdout), (4, ""))
        self.assertIn("could not be read", asked.stderr)

    def test_a_folder_with_no_history_is_shown_as_a_first_start_and_stays_empty(self):
        empty = self.folder.with_name("empty")
        empty.mkdir()
        shown = ask([program(APP)], f"--data={empty}")["shown"]
        self.assertEqual((shown["connected"], shown["replies"]), ([], {}))
        self.assertEqual(list(empty.iterdir()), [])


@unittest.skipUnless(APP and DMG, "HOWLBOX_APP and HOWLBOX_DMG name no built app and disk image")
class TheDiskImage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mounted = Path(cls.enterClassContext(tempfile.TemporaryDirectory())) / "image"
        cls.mounted.mkdir()
        subprocess.run(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", str(cls.mounted), str(DMG)],
                       capture_output=True, check=True)
        cls.addClassCleanup(subprocess.run, ["/usr/bin/hdiutil", "detach", "-force", str(cls.mounted)], capture_output=True)
        cls.app = cls.mounted / APP.name

    def test_it_holds_the_app_and_a_link_to_the_applications_folder(self):
        self.assertEqual({path.name for path in self.mounted.iterdir() if not path.name.startswith(".")}, {APP.name, "Applications"})
        self.assertEqual(os.readlink(self.mounted / "Applications"), "/Applications")

    def test_its_window_opens_with_our_layout_and_the_picture_the_layout_names_is_there(self):
        self.assertEqual((self.mounted / ".DS_Store").read_bytes(), disk_window.layout(build_macos.NAME, APP.name))
        self.assertEqual((self.app / "Contents" / "Resources" / "window.png").read_bytes(), disk_window.PICTURE.read_bytes())

    def test_nothing_hidden_lies_on_it_that_the_finder_would_show_to_whoever_shows_hidden_files(self):
        # The Finder never shows .DS_Store itself. Anything else hidden would stand in the window, over the picture.
        self.assertEqual({path.name for path in self.mounted.iterdir() if path.name.startswith(".")}, {".DS_Store"})

    def test_the_app_on_it_is_the_app_that_was_built_with_its_seal_whole(self):
        seal = Path("Contents") / "_CodeSignature" / "CodeResources"
        self.assertEqual((self.app / seal).read_bytes(), (APP / seal).read_bytes())
        sealed = subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(self.app)], capture_output=True, text=True)
        self.assertEqual((sealed.returncode, sealed.stderr), (0, ""))

    def test_the_app_finds_everything_when_run_from_the_image_which_cannot_be_written(self):
        self.assertFalse(os.access(self.mounted, os.W_OK))
        report = ask([program(self.app)])
        self.assertEqual({name for name, place in report["places"].items() if not place["there"]}, set())
        self.assertTrue(all(inside(place["path"], self.mounted.resolve()) for place in report["places"].values()))
        self.assertEqual(report["window"], {"webview": True, "webview.platforms.cocoa": True})

    def test_opened_from_the_image_it_starts_its_installer(self):
        self.assertTrue(ask([program(self.app)])["installer"])

    def test_the_checksum_beside_it_is_its_own_and_can_be_checked_with_shasum(self):
        beside = DMG.with_name(DMG.name + ".sha256")
        self.assertEqual(beside.read_bytes(), f"{sha256(DMG.read_bytes()).hexdigest()}  {DMG.name}\n".encode("ascii"))
        checked = subprocess.run(["/usr/bin/shasum", "-a", "256", "-c", beside.name], cwd=DMG.parent, capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)


@unittest.skipUnless(APP and ZIP, "HOWLBOX_APP and HOWLBOX_ZIP name no built app and archive")
class TheArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.folder = cls.home / "Downloads"
        # Not Apple's own tool, which would hide the files another one leaves beside the app.
        subprocess.run(["/usr/bin/unzip", "-q", str(ZIP), "-d", str(cls.folder)], check=True, capture_output=True)
        cls.app = cls.folder / APP.name

    def test_it_holds_the_app_and_nothing_else(self):
        self.assertEqual([path.name for path in self.folder.iterdir()], [APP.name])

    def test_the_app_in_it_is_the_app_that_was_built_with_its_seal_whole(self):
        seal = Path("Contents") / "_CodeSignature" / "CodeResources"
        self.assertEqual((self.app / seal).read_bytes(), (APP / seal).read_bytes())
        sealed = subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(self.app)], capture_output=True, text=True)
        self.assertEqual((sealed.returncode, sealed.stderr), (0, ""))

    def test_opened_where_it_was_unpacked_it_starts_its_installer(self):
        asked = subprocess.run([program(self.app), "--self-check"], capture_output=True, text=True, env={"HOME": str(self.home)}, cwd="/", check=True)
        self.assertTrue(json.loads(asked.stdout)["installer"])

    def test_the_checksum_beside_it_can_be_checked_with_shasum(self):
        checked = subprocess.run(["/usr/bin/shasum", "-a", "256", "-c", ZIP.name + ".sha256"], cwd=ZIP.parent, capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)


if __name__ == "__main__":
    unittest.main()
