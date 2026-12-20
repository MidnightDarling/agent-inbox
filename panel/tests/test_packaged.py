"""How the packaged app starts the panel, checked from the source files with made-up records."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PANEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PANEL))
import app
import packaged
import service

SHARED_READERS = {"alerts", "desktop_feeds", "feeds", "grok", "languages", "questions", "receipts", "system", "usage",
                  "usage_antigravity", "usage_codex"}


class Places(unittest.TestCase):
    def test_every_place_worked_out_from_where_a_file_lies_is_listed(self):
        found = Counter()
        for path in PANEL.glob("*.py"):
            if path.name != "packaged.py":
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

    def test_the_shared_readers_and_the_panels_own_modules_are_all_in_use(self):
        modules = packaged.report()["modules"]
        own = {path.stem for path in PANEL.glob("*.py")} - {"packaged"}
        self.assertEqual((SHARED_READERS | own) - set(modules), set())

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
        self.connect("Kimi", "Hermes")
        self.note(4, "kimi-1", True)
        self.note(4, "kimi-2", False)
        self.note(5, "hermes-1", True)
        shown = packaged.shown(self.folder)
        self.assertEqual(shown["connected"], ["kimi", "hermes"])
        self.assertEqual((shown["replies"], shown["unread"]), ({"kimi": 2, "hermes": 1}, {"kimi": 1, "hermes": 1}))
        said = json.dumps(shown, ensure_ascii=False)
        self.assertNotIn("made-up", said)
        self.assertNotIn("kimi-1", said)

    def test_an_app_that_is_not_connected_is_not_counted(self):
        self.connect("Kimi")
        self.note(5, "hermes-1", True)
        self.assertEqual(packaged.shown(self.folder)["replies"], {})

    def test_the_fingerprint_is_the_same_for_the_same_records_and_changes_with_one_reply(self):
        self.connect("Kimi")
        self.note(4, "kimi-1", True)
        first = packaged.shown(self.folder)["fingerprint"]
        self.assertEqual(packaged.shown(self.folder)["fingerprint"], first)
        self.note(4, "kimi-2", True, body="another made-up reply")
        self.assertNotEqual(packaged.shown(self.folder)["fingerprint"], first)

    def test_looking_leaves_the_folder_as_it_was(self):
        self.connect("Kimi")
        self.note(4, "kimi-1", True)
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        packaged.shown(self.folder)
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)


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
        with patch.object(app, "main", return_value=0):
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

    def test_a_data_folder_that_is_not_there_is_refused_and_not_made(self):
        missing = Path(self.enterContext(tempfile.TemporaryDirectory())) / "not-here"
        code, out, err = self.run_main(packaged.CHECK, f"--data={missing}")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("is not a folder", err)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
