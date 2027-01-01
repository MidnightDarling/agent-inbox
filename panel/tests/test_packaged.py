"""How the packaged app starts the panel, checked from the source files with made-up records."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

PANEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PANEL))
import app
import packaged
import panel_aside
import service

SHARED_READERS = {"alerts", "antigravity_steps", "claude_steps", "claude_views", "claude_way", "desktop_feeds", "feeds", "gpt_steps", "grok", "grok_build", "grok_steps", "hermes_steps", "languages", "links", "muse_steps", "questions", "receipts", "system", "tones",
                  "usage", "usage_antigravity", "usage_claude", "usage_codex", "usage_grok", "usage_hermes", "vendor_tool", "way"}


# Where the shared modules lie, those of them that work something out from where they lie, and how many lines of each do so.
# Neither needs a extra file in the app: system_macos names panel/app.py only when it is not packaged;
# system_windows names the Windows helpers and is never loaded on a Mac.
SHARED = PANEL.parent / "src" / "howlbox"
KNOWN = {"system_macos": 1, "system_windows": 3}


class Places(unittest.TestCase):
    def test_no_shared_module_finds_a_file_from_where_it_lies_but_the_ones_known(self):
        found = {}
        for path in SHARED.glob("*.py"):
            if path.name.startswith("._"):
                continue
            lines = sum("__file__" in line for line in path.read_text("utf8").splitlines())
            if lines:
                found[path.stem] = lines
        self.assertEqual(found, KNOWN, "a shared module finds a file from where it lies: give that file to the app "
                                            "in build_macos.py and check it there, or say here why it needs none")

    def test_every_place_worked_out_from_where_a_file_lies_is_listed(self):
        found = Counter()
        for path in PANEL.glob("*.py"):
            if path.name != "packaged.py" and not path.name.startswith("._"):
                found[path.stem] = sum("__file__" in line for line in path.read_text("utf8").splitlines())
        listed = Counter(module for module, _ in packaged.PLACES) + Counter(packaged.SHARED)
        self.assertEqual(+found, listed, "a module finds something from where it lies: list it in packaged.py, "
                                         "so that the build checks it inside the app")

    def test_from_source_every_place_is_found_in_the_repository(self):
        report = packaged.report()
        self.assertFalse(report["packaged"])
        self.assertEqual(Path(report["home"]), PANEL.parent)
        self.assertEqual({name for name, place in report["places"].items() if not place["there"]}, set())
        self.assertEqual(len(report["places"]), len(packaged.PLACES))

    def test_the_shared_readers_are_in_use_and_each_is_told_with_its_file(self):
        modules = packaged.report()["modules"]
        self.assertEqual(SHARED_READERS - set(modules), set())
        self.assertEqual(Path(modules["feeds"]), SHARED / "feeds.py")
        self.assertEqual(Path(modules["service"]), PANEL / "service.py")

    def test_the_gallerys_pieces_are_named(self):
        pieces = packaged.report()["pieces"]
        self.assertIn("continued", pieces)
        self.assertEqual(len(pieces), len(set(pieces)))

    def test_inside_an_app_the_panel_is_given_the_real_folder_and_not_a_link_to_it(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (folder / "resources" / "panel").mkdir(parents=True)
        (folder / "frameworks").mkdir()
        try:
            (folder / "frameworks" / "panel").symlink_to(folder / "resources" / "panel", target_is_directory=True)
        except OSError:
            self.skipTest("this account may not make links")
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", str(folder / "frameworks"), create=True):
            self.assertEqual(packaged.home(), folder / "resources")

    def test_a_part_of_the_window_that_cannot_be_loaded_is_named_with_its_kind_of_error(self):
        with patch.dict(packaged.WINDOW, {"": ("json", "no_such_module_at_all")}):
            self.assertEqual(packaged.window("elsewhere"), {"json": True, "no_such_module_at_all": "ModuleNotFoundError"})


class Shown(unittest.TestCase):
    """What the check says of a data folder. The replies are made up."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def note(self, app_index, key, unread, body="a made-up reply"):
        store = service.feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (app_index, key, "target", "a made-up title", body, 1000.0, int(unread)))
        store.c.close()

    def connect(self, *names):
        (self.folder / "settings.json").write_text(json.dumps({"visible": list(names)}), "utf8")

    def test_it_tells_figures_and_never_what_a_reply_says(self):
        self.connect("Claude Code", "Hermes")
        self.note(2, "claude-1", True)
        self.note(2, "claude-2", False)
        self.note(3, "hermes-1", True)
        shown = packaged.shown(self.folder)
        self.assertEqual(shown["connected"], ["claude", "hermes"])
        self.assertEqual((shown["replies"], shown["unread"]), ({"claude": 2, "hermes": 1}, {"claude": 1, "hermes": 1}))
        said = json.dumps(shown, ensure_ascii=False)
        self.assertNotIn("made-up", said)
        self.assertNotIn("claude-1", said)

    def test_what_it_says_depends_on_the_folder_alone_and_not_on_the_faces_hermes_keeps(self):
        self.connect("Hermes")
        store = service.feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (3, "h:scout:s1:1", "scout/s1", "a made-up title", "a made-up reply", 1000.0, 1))
        store.c.close()
        asked = []
        with unittest.mock.patch.object(service, "Faces", lambda: lambda names: asked.append(names) or {"scout": {"color": "#123456"}}):
            shown = packaged.shown(self.folder)
        self.assertEqual(asked, [])
        self.assertEqual(shown["replies"], {"hermes": 1})

    def test_nor_on_the_picture_the_user_gave_their_muse(self):
        self.connect("Muse")
        self.note(service.MUSE, "m:a1", True)
        asked = []
        with unittest.mock.patch.object(service, "Portrait", lambda: lambda: asked.append(1) or {"picture": "data:"}):
            shown = packaged.shown(self.folder)
        self.assertEqual((asked, shown["replies"]), ([], {"muse": 1}))

    def test_nor_on_the_channels_of_the_users_duet(self):
        self.connect("Claude Duet")
        self.note(service.DUET, "duet:a1", True)
        asked = []
        with unittest.mock.patch.object(service.duet, "looks", lambda: asked.append(1) or {"target": {"icon": "globe"}}):
            shown = packaged.shown(self.folder)
        self.assertEqual((asked, shown["replies"]), ([], {"duet": 1}))

    def test_an_app_that_is_not_connected_is_not_counted(self):
        self.connect("Claude Code")
        self.note(3, "hermes-1", True)
        self.assertEqual(packaged.shown(self.folder)["replies"], {})

    def test_the_fingerprint_is_the_same_for_the_same_records_and_changes_with_one_reply(self):
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        first = packaged.shown(self.folder)["fingerprint"]
        self.assertEqual(packaged.shown(self.folder)["fingerprint"], first)
        self.note(2, "claude-2", True, body="another made-up reply")
        self.assertNotEqual(packaged.shown(self.folder)["fingerprint"], first)

    def test_looking_leaves_the_folder_as_it_was(self):
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        packaged.shown(self.folder)
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)

    def test_a_folder_with_no_history_is_shown_as_empty_and_gets_none(self):
        shown = packaged.shown(self.folder)
        self.assertEqual((shown["connected"], shown["replies"]), ([], {}))
        self.assertEqual(list(self.folder.iterdir()), [])

    def writing(self):
        """A connection that keeps the history open with a reply written beside it, not yet folded into the file."""
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        writer = service.feeds.Store(self.folder / "inbox.sqlite").c
        self.addCleanup(writer.close)
        writer.execute("pragma journal_mode=wal")
        writer.execute("pragma wal_autocheckpoint=0")
        with writer:
            writer.execute("insert into notes values(?,?,?,?,?,?,?)", (2, "claude-2", "target", "a made-up title", "a made-up reply", 1001.0, 1))
        self.assertGreater((self.folder / "inbox.sqlite-wal").stat().st_size, 0)
        return writer

    def test_a_reply_written_but_not_yet_folded_into_the_history_file_is_counted(self):
        writer = self.writing()
        self.assertEqual(writer.execute("select count(*) from notes").fetchone()[0], 2)
        self.assertEqual(packaged.shown(self.folder)["replies"], {"claude": 2})

    def test_looking_at_a_history_that_is_being_written_changes_nothing_in_the_folder(self):
        self.writing()
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        packaged.shown(self.folder)
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)

    def test_the_count_is_the_same_once_the_writer_has_folded_its_replies_in(self):
        writer = self.writing()
        writer.execute("pragma wal_checkpoint(truncate)")
        self.assertEqual(packaged.shown(self.folder)["replies"], {"claude": 2})

    def test_a_history_that_may_only_be_read_is_looked_at_in_a_copy_that_can_be_written(self):
        # Folding in what lies beside the history writes to the copy. The copy is ours, whatever the folder allows.
        self.writing()
        kept = sorted(path for path in self.folder.iterdir() if not path.name.endswith("-shm"))
        for path in kept:
            path.chmod(0o444)
            self.addCleanup(path.chmod, 0o644)
        writable, real = [], service.Service

        def watching(folder, **options):
            writable.append({path.name: os.access(path, os.W_OK) for path in Path(folder).iterdir()})
            return real(folder, **options)
        with patch.object(service, "Service", side_effect=watching):
            shown = packaged.shown(self.folder)
        self.assertEqual(writable, [{path.name: True for path in kept}])
        self.assertEqual(shown["replies"], {"claude": 2})
        self.assertEqual([os.access(path, os.W_OK) for path in kept], [False] * len(kept), "the folder's own files are as they were")

    def test_a_history_rewritten_at_the_same_size_and_time_while_it_was_copied_is_copied_again(self):
        # Some disks keep the time of a change only to two seconds, so size and time cannot tell that a file was
        # rewritten. Here the history gains a reply right after it was copied and keeps both its size and its time.
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        history = self.folder / "inbox.sqlite"
        before, first = history.read_bytes(), history.stat()
        self.note(2, "claude-2", True)
        after = history.read_bytes()
        history.write_bytes(before)
        os.utime(history, ns=(first.st_atime_ns, first.st_mtime_ns))
        self.assertEqual(len(after), len(before), "the made-up history keeps its size when it gains a reply")
        copied = []

        def copy(real):
            def then(source, target, **options):
                result = real(source, target, **options)
                copied.append(Path(source).name)
                if copied == ["inbox.sqlite"]:
                    history.write_bytes(after)
                    os.utime(history, ns=(first.st_atime_ns, first.st_mtime_ns))
                return result
            return then
        with patch.object(shutil, "copyfile", side_effect=copy(shutil.copyfile)):
            shown = packaged.shown(self.folder)
        self.assertEqual(shown["replies"], {"claude": 2}, "the check told of a history that was no longer there")
        self.assertEqual(copied.count("inbox.sqlite"), 2)

    def test_a_history_that_changes_every_time_it_is_copied_is_not_reported_as_settled(self):
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        with patch.object(panel_aside, "same", return_value=False) as compared:
            with self.assertRaises(panel_aside.Unsettled):
                packaged.shown(self.folder)
        self.assertEqual(compared.call_count, panel_aside.TRIES)

    def test_a_file_beside_the_history_that_goes_away_while_it_is_copied_makes_the_copy_be_taken_again(self):
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        real, real_copy, asked, copied = panel_aside.present, shutil.copyfile, [], []

        def present(folder):
            asked.append(folder)
            # The first look still sees a file beside the history that is gone by the time it is copied.
            return ["inbox.sqlite", "inbox.sqlite-journal"] if len(asked) == 1 else real(folder)

        def copy(source, target, **options):
            result = real_copy(source, target, **options)
            copied.append(Path(source).name)
            if copied == ["inbox.sqlite"]:
                # The first copy is behind from here on. Going on with it would tell of one reply.
                self.note(2, "claude-2", True)
            return result
        with patch.object(panel_aside, "present", side_effect=present), patch.object(shutil, "copyfile", side_effect=copy):
            self.assertEqual(packaged.shown(self.folder)["replies"], {"claude": 2})
        self.assertEqual(copied.count("inbox.sqlite"), 2)

    def closed(self, path, mode):
        """Take away the leave to look at `path`, for this test only. Where that cannot be done, the test is passed over."""
        if sys.platform == "win32" or os.geteuid() == 0:
            self.skipTest("here the leave to look at a folder cannot be taken away")
        path.chmod(mode)
        self.addCleanup(path.chmod, 0o700 if path.is_dir() else 0o600)

    def test_a_folder_that_may_not_be_looked_into_is_not_taken_for_an_empty_one(self):
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        self.closed(self.folder, 0o600)
        with self.assertRaises(PermissionError):
            packaged.shown(self.folder)

    def test_a_history_that_may_not_be_read_is_not_taken_for_no_history(self):
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        self.closed(self.folder / "inbox.sqlite", 0o000)
        with self.assertRaises(PermissionError):
            packaged.shown(self.folder)

    def test_settings_that_may_not_be_read_is_not_taken_for_no_settings(self):
        self.connect("Claude Code")
        self.closed(self.folder / "settings.json", 0o000)
        with self.assertRaises(PermissionError):
            packaged.shown(self.folder)

    def test_the_history_is_looked_for_under_the_name_the_panel_gives_it(self):
        store = service.Service(self.folder, figures={}, asking={}).store()
        store.c.close()
        self.assertEqual([path.name for path in self.folder.iterdir()], [panel_aside.HISTORY])

    def test_only_the_panels_own_three_files_are_looked_at(self):
        (self.folder / "state_5.sqlite").write_bytes(b"another program's records")
        seen = []
        with patch.object(shutil, "copyfile", side_effect=lambda source, target: seen.append(Path(source).name)):
            packaged.shown(self.folder)
        self.assertEqual(seen, [])
        self.connect("Claude Code")
        self.note(2, "claude-1", True)
        with patch.object(shutil, "copyfile", wraps=shutil.copyfile) as copied:
            packaged.shown(self.folder)
        self.assertEqual(sorted(Path(call.args[0]).name for call in copied.call_args_list), ["inbox.sqlite", "settings.json"])


class Starting(unittest.TestCase):
    def setUp(self):
        # Starting changes two settings of the running Python; they are put back after each test.
        self.enterContext(patch.object(sys, "dont_write_bytecode", sys.dont_write_bytecode))
        self.enterContext(patch.object(sys, "path", list(sys.path)))

    def run_main(self, *arguments):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = packaged.main(list(arguments))
        return code, out.getvalue(), err.getvalue()

    def test_the_panel_starts_with_the_arguments_it_was_given(self):
        with patch.object(app, "main", return_value=7) as started:
            code, _, _ = self.run_main("--mock", "--left")
        started.assert_called_once_with(["--mock", "--left"])
        self.assertEqual(code, 7)

    def test_nothing_is_written_beside_the_modules_once_it_has_started(self):
        # The suites are run with -B, which says the same; without it this test could not fail.
        sys.dont_write_bytecode = False
        with patch.object(app, "main", side_effect=lambda arguments: self.assertTrue(sys.dont_write_bytecode) or 0):
            self.run_main()
        self.assertTrue(sys.dont_write_bytecode)

    def test_the_check_prints_its_report_and_opens_no_panel(self):
        with patch.object(app, "main", side_effect=AssertionError("the panel was started")):
            code, out, _ = self.run_main(packaged.CHECK)
        self.assertEqual(code, 0)
        self.assertIsNone(json.loads(out)["shown"])

    def test_the_check_reads_a_data_folder_only_when_one_is_named(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.object(service.system, "data_dir", side_effect=AssertionError("the real data folder was asked for")):
            _, bare, _ = self.run_main(packaged.CHECK)
            _, named, _ = self.run_main(packaged.CHECK, f"--data={folder}")
        self.assertIsNone(json.loads(bare)["shown"])
        self.assertEqual(json.loads(named)["shown"]["connected"], [])
        self.assertEqual(list(folder.iterdir()), [])

    def test_a_history_that_will_not_settle_ends_the_check_with_a_plain_sentence(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.object(packaged, "shown", side_effect=panel_aside.Unsettled):
            code, out, err = self.run_main(packaged.CHECK, f"--data={folder}")
        self.assertEqual((code, out), (3, ""))
        self.assertIn("being written", err)

    def test_a_folder_that_may_not_be_read_ends_the_check_by_saying_so_and_tells_of_no_figures(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.object(packaged, "shown", side_effect=PermissionError(13, "Permission denied", str(folder / "inbox.sqlite"))):
            code, out, err = self.run_main(packaged.CHECK, f"--data={folder}")
        self.assertEqual((code, out), (4, ""))
        self.assertIn("could not be read", err)
        self.assertIn("inbox.sqlite", err)

    def test_a_data_folder_that_is_not_there_is_refused_and_not_made(self):
        missing = Path(self.enterContext(tempfile.TemporaryDirectory())) / "not-here"
        code, out, err = self.run_main(packaged.CHECK, f"--data={missing}")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("is not a folder", err)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
