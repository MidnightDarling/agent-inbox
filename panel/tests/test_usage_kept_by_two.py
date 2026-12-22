"""Two panels on one data folder: an answer that one of them keeps while the other takes the leave to ask back."""
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
import panel_asking
import panel_lock
from test_usage_kept import AG, LEAVE, NAME, Case, Tool, window

GPT = service.IDS.index("gpt")


class TwoPanels(Case):
    def setUp(self):
        super().setUp()
        names = [service.feeds.NAMES[GPT], NAME]
        self.settings(visible=names, usage_allowed=names)
        self.tools = {GPT: Tool(window(41.0)), AG: Tool(window(31.0))}
        for tool in self.tools.values():
            self.addCleanup(tool.may_answer.set)
        self.mine = service.Service(self.folder, figures={}, roster=list, asking=self.tools, tools={})
        self.mine.snapshot()
        self.until(lambda: all(tool.asked for tool in self.tools.values()), "the tools were never asked")
        self.other = self.panel(Tool())

    def disconnect(self):
        """What the other panel does when its user disconnects Antigravity."""
        self.other.save({"hidden": {"ag": True}})

    def answer(self, app):
        """One tool answers, and my panel is done with what it told."""
        self.tools[app].may_answer.set()
        self.until(lambda: not self.mine._asking[app]._asking, "the tool never came back")

    def kept(self):
        return sorted(path.name for path in self.folder.glob("*-usage.json"))

    def test_an_answer_is_not_kept_when_the_leave_went_after_the_last_look_at_it(self):
        asked = self.mine._asking[AG]
        look = asked._check

        def then_disconnected():
            look()
            self.disconnect()
        with patch.object(asked, "_check", then_disconnected):
            self.answer(AG)
        self.assertEqual(self.kept(), [], "the other panel had deleted it already")
        self.answer(GPT)
        self.assertEqual(self.kept(), ["gpt-usage.json"], "that app's leave still stands")

    def test_the_leave_cannot_go_while_an_answer_is_being_written(self):
        write, gone, early = panel_asking._replace, threading.Event(), []
        other = threading.Thread(target=lambda: (self.disconnect(), gone.set()))

        def slowly(path, text):
            other.start()
            early.append(gone.wait(.2))
            write(path, text)
        with patch.object(panel_asking, "_replace", slowly):
            self.answer(AG)
        other.join(5)
        self.assertTrue(gone.is_set(), "the other panel was never done")
        self.assertEqual(early, [False], "it has to wait")
        self.assertEqual(self.kept(), [], "and deletes what was written meanwhile")

    def test_while_another_panel_holds_the_settings_too_long_an_answer_is_shown_and_not_kept(self):
        with panel_lock.alone(self.folder), patch.object(panel_lock, "LIMIT", .05), self.assertLogs(level="WARNING") as logs:
            self.answer(AG)
        self.assertEqual(self.shown(self.mine), [31.0])
        self.assertEqual(self.kept(), [])
        self.assertEqual(len(logs.output), 1)


class NotSure(Case):
    def test_an_answer_that_comes_while_the_settings_cannot_be_read_leaves_the_last_one_in_the_file(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        tool = Tool(window(31.0))
        panel = self.panel(tool)
        self.shown(panel)
        self.until(lambda: tool.asked, "the tool was never asked")
        before = self.file.read_bytes()
        (self.folder / "panel.json").write_text("{", "utf8")
        with self.assertLogs(level="WARNING"):
            tool.may_answer.set()
            self.until(lambda: not panel._asking[AG]._asking, "the tool never came back")
        self.assertEqual(self.file.read_bytes(), before, "whether the leave still stands is not known")
        self.settings(**LEAVE)
        self.assertEqual(self.shown(panel), [31.0], "but it was not lost")


if __name__ == "__main__":
    unittest.main()
