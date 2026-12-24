"""The language Howlbox begins in: the system's, until the user chooses one in setup. A choice stands, whichever version saved it."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_gallery
import panel_hall
import panel_wake
import service
from test_first_keeping import GPT, Keeping

SCREEN = Mock(x=0, y=0, width=1440, height=900)


class OnAChineseSystem(Keeping):
    """A computer whose user prefers Simplified Chinese, until a test has them prefer something else."""

    def setUp(self):
        super().setUp()
        self.system = self.enterContext(patch.object(service.system, "preferred_languages", return_value=["zh-Hans-CN", "en-CN"]))

    def spoken(self):
        """What a panel started now speaks: on the page of the first run, and in the panel after it."""
        live = self.panel()
        return self.bridge(live).first()["language"], live.snapshot()["settings"]["language"]


class FirstStart(OnAChineseSystem):
    def test_the_first_run_and_the_panel_after_it_speak_the_systems_language(self):
        self.assertEqual(self.spoken(), ("zh-CN", "zh-CN"))
        for preferred, ours in ((["zh-Hant-TW"], "zh-CN"), (["de-AT"], "de"), (["en-GB"], "en"), (["fr-FR"], "en"), ([], "en")):
            with self.subTest(preferred):
                self.system.return_value = preferred
                self.assertEqual(self.spoken(), (ours, ours))

    def test_whatever_else_is_changed_no_language_has_been_chosen_by_it(self):
        live = self.panel()
        self.bridge(live).connect("gpt", True)
        self.assertEqual(live.save({"volume": 20, "motion": "rich", "hidden": {"claude": False}})["language"], "zh-CN")
        live.remember("pinned", False)
        self.assertEqual((live.on_file()["volume"], "language" in live.on_file()), (20, False))
        self.system.return_value = ["de-AT"]
        self.assertEqual(self.spoken(), ("de", "de"), "it still goes by the system")

    def test_a_language_that_makes_no_sense_is_no_choice(self):
        live = self.panel()
        self.assertEqual(live.save({"language": "klingon"})["language"], "zh-CN")
        self.assertNotIn("language", live.on_file())


class Chosen(OnAChineseSystem):
    def test_a_choice_made_in_setup_stands_whatever_the_system_speaks(self):
        for chosen in ("en", "zh-CN", "de"):
            with self.subTest(chosen):
                self.system.return_value = ["zh-Hans-CN"]
                live = self.panel()
                self.assertEqual(live.save({"language": chosen})["language"], chosen)
                live.save({"volume": 20})
                for preferred in (["zh-Hans-CN"], ["de-AT"], ["fr-FR"]):
                    self.system.return_value = preferred
                    self.assertEqual(self.spoken(), (chosen, chosen))

    def test_the_language_an_earlier_howlbox_saved_stands(self):
        # Up to 2.0.0 the first change of any setting saved the language as well, chosen or not.
        self.saved(visible=[GPT], volume=30, language="en")
        self.assertEqual(self.spoken(), ("en", "en"))
        self.panel().save({"volume": 20})
        self.assertEqual(self.spoken(), ("en", "en"))

    def test_the_language_brought_along_from_agent_inbox_stands(self):
        # As its Qt panel wrote its settings, with a language always among them.
        old = self.folder / "AgentInbox"
        old.mkdir()
        (old / "settings.json").write_text(json.dumps({"pos": [40, 60], "compact": False, "pinned": True, "rows": 1, "visible": [GPT], "sound": True, "volume": 30,
                                                       "tones": ["wood"] * 5, "sync_reads": True, "language": "de"}), "utf8")
        with patch.object(service.system, "data_dir", return_value=self.folder / "Howlbox"):
            for _ in range(2):
                live = service.Service(figures={}, roster=list, asking={}, tools={})
                self.assertEqual(live.snapshot()["settings"]["language"], "de")
                live.save({"volume": 20})
        self.assertEqual(json.loads((self.folder / "Howlbox" / "panel.json").read_text("utf8"))["language"], "de")


class BesideThePanel(OnAChineseSystem):
    """The wake screen and the hall, which are told their language when they open."""

    def opened(self, live):
        wake, hall = Mock(), Mock()
        with patch.dict(sys.modules, webview=Mock(screens=[SCREEN])), patch.object(panel_wake, "open_window", wake), \
                patch.object(panel_hall, "open_window", hall), patch.object(panel_gallery, "added", lambda: self.folder / "none"):
            self.assertTrue(app.wake([], live, Mock()))
            self.assertTrue(app.visits(MagicMock(), Mock(), live)())
        return wake.call_args.args[0]["language"], hall.call_args.args[0]

    def test_they_speak_as_the_panel_does(self):
        self.assertEqual(self.opened(self.panel()), ("zh-CN", "zh-CN"))
        self.panel().save({"language": "de"})
        self.assertEqual(self.opened(self.panel()), ("de", "de"))

    def test_with_made_up_data_the_computer_is_asked_for_nothing(self):
        self.assertEqual(self.opened(None), ("en", "en"))
        self.system.assert_not_called()


if __name__ == "__main__":
    unittest.main()
