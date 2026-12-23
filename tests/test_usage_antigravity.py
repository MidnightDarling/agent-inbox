"""Antigravity usage, parsed from made-up answers of its command-line tool. The tool itself is never run here."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import usage_antigravity

NOW = 1_800_000_000.0
# Windows runs a file for a name only if the file has one of the endings it knows, and keeps no mark for a file that can be run.
WINDOWS = sys.platform == "win32"


def named():
    """The file a search for the tool's name finds on this system, the ending spelt as the system spells it."""
    return "agy" + ((os.environ.get("PATHEXT") or ".EXE").split(os.pathsep)[0] if WINDOWS else "")


def bucket(identifier, window, remaining, reset="2027-01-15T08:00:00Z"):
    found = {"id": identifier, "name": "Limit Remaining", "description": "private words", "window": window, "remaining_fraction": remaining}
    return {**found, "reset_time": reset} if reset else found


def answer(*groups, status="SUCCESS", name="usage"):
    return json.dumps({"conversation_id": "", "status": status, "response": "text for people", "usage": {"total_tokens": 0},
                       "command": {"name": name, "data": {"description": "", "groups": list(groups)}}})


OWN = {"name": "Gemini Models", "buckets": [bucket("gemini-weekly", "weekly", 0.5625), bucket("gemini-5h", "5h", 1)]}
OTHERS = {"name": "Claude and GPT models", "buckets": [bucket("3p-weekly", "weekly", 0.125), bucket("3p-5h", "5h", 1, reset=None)]}

class Parse(unittest.TestCase):
    def test_what_is_left_becomes_what_is_used_with_the_five_hour_window_of_its_own_models_first(self):
        found = usage_antigravity.parse(answer(OWN, OTHERS), NOW)
        self.assertEqual([(window.kind, window.used, window.group) for window in found], [
            ("five_hour", 0.0, None), ("seven_day", 43.75, None),
            ("five_hour", 0.0, "third_party"), ("seven_day", 87.5, "third_party")])
        self.assertEqual([window.span for window in found], [18000, 604800, 18000, 604800])
        self.assertTrue(all(window.seen_at == NOW for window in found))

    def test_reset_times_are_read_and_a_missing_one_stays_unknown(self):
        found = usage_antigravity.parse(answer(OWN, OTHERS), NOW)
        self.assertEqual(found[0].resets_at, usage_antigravity.feeds.stamp("2027-01-15T08:00:00Z"))
        self.assertIsNone(found[2].resets_at)

    def test_a_group_of_another_name_keeps_its_name(self):
        group = {"name": "Imagen", "buckets": [bucket("img-weekly", "weekly", 0.5)]}
        self.assertEqual([window.group for window in usage_antigravity.parse(answer(group), NOW)], ["Imagen"])

    def test_a_window_of_an_unknown_kind_or_with_figures_that_make_no_sense_is_left_out(self):
        group = {"name": "Gemini Models", "buckets": [
            bucket("gemini-monthly", "monthly", 0.5), bucket("gemini-5h", "5h", "plenty"), bucket("gemini-5h", "5h", 1.7),
            bucket("gemini-weekly", "weekly", True), "not a bucket", bucket("gemini-weekly", "weekly", 0.25, reset="soon")]}
        found = usage_antigravity.parse(answer(group, "not a group"), NOW)
        self.assertEqual([(window.kind, window.used, window.resets_at) for window in found], [("seven_day", 75.0, None)])

    def test_an_answer_that_is_not_a_usage_report_is_refused(self):
        for text in ("", "not json", "[]", answer(OWN, status="ERROR"), answer(OWN, name="chat"), json.dumps({"status": "SUCCESS"})):
            with self.subTest(text=text[:20]), self.assertRaises(ValueError):
                usage_antigravity.parse(text, NOW)

    def test_only_the_figures_leave_the_answer(self):
        self.assertNotIn("private", repr(usage_antigravity.parse(answer(OWN, OTHERS), NOW)))


class Read(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.tool = self.folder / named()
        self.tool.write_text("#!/bin/sh\n", "utf8")
        self.tool.chmod(0o755)
        self.calls = []

    def run_with(self, stdout="", code=0, version="1.6.3\n", version_code=0):
        def run(arguments, **options):
            self.calls.append((arguments, options))
            if arguments[1:] == ["--version"]:
                return subprocess.CompletedProcess(arguments, version_code, version, "")
            return subprocess.CompletedProcess(arguments, code, stdout, "")
        return run

    def test_the_tool_is_checked_for_version_then_asked_for_usage_and_never_through_a_shell(self):
        found = usage_antigravity.read(NOW, run=self.run_with(answer(OWN)), tool=self.tool)
        self.assertEqual(len(found), 2)
        self.assertEqual([arguments for arguments, _ in self.calls], [
            [str(self.tool), "--version"],
            [str(self.tool), "usage", "--json"],
        ])
        for _, options in self.calls:
            self.assertNotIn("shell", options)
            self.assertEqual(options["stdin"], subprocess.DEVNULL)
            self.assertGreater(options["timeout"], 0)

    def test_versions_at_or_above_1_5_28_are_accepted_in_the_forms_the_tool_prints(self):
        for text in ("1.5.28\n", "1.6.3\n", "v1.6.3\n", "Antigravity CLI 1.6.3-5702762789470208\n", "\n  2.0.0+build1 \n"):
            with self.subTest(version=text.strip()):
                self.calls.clear()
                found = usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version=text), tool=self.tool)
                self.assertEqual(len(found), 2)
                self.assertEqual(len(self.calls), 2)

    def test_versions_older_than_1_5_28_are_never_started_for_usage(self):
        for text in ("1.5.27\n", "1.5.22\n", "1.5.14\n", "1.1.17\n", "1.0.0\n", "0.9.9\n"):
            with self.subTest(version=text.strip()):
                self.calls.clear()
                with self.assertRaises(OSError):
                    usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version=text), tool=self.tool)
                self.assertEqual([arguments for arguments, _ in self.calls], [[str(self.tool), "--version"]])

    def test_a_tool_whose_version_check_fails_or_tells_no_version_is_never_started_for_usage(self):
        for text, code in (("", 0), ("not a version\n", 0), ("foo1.6.3\n", 0), ("127.0.0.1\n", 0), ("1.6.3\n", 2)):
            with self.subTest(text=text.strip(), code=code):
                self.calls.clear()
                with self.assertRaises(OSError):
                    usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version=text, version_code=code), tool=self.tool)
                self.assertEqual([arguments for arguments, _ in self.calls], [[str(self.tool), "--version"]])

    def test_the_checked_version_is_remembered_until_the_binary_on_disk_changes(self):
        cache = {}
        usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version="1.6.3\n"), tool=self.tool, cache=cache)
        usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version="1.6.3\n"), tool=self.tool, cache=cache)
        self.assertEqual([arguments[1:] for arguments, _ in self.calls], [
            ["--version"], ["usage", "--json"], ["usage", "--json"],
        ])
        self.calls.clear()
        self.tool.write_text("#!/bin/sh\n# updated binary\n", "utf8")
        with self.assertRaises(OSError):
            usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version="1.5.27\n"), tool=self.tool, cache=cache)
        with self.assertRaises(OSError):
            usage_antigravity.read(NOW, run=self.run_with(answer(OWN), version="1.5.27\n"), tool=self.tool, cache=cache)
        self.assertEqual([arguments[1:] for arguments, _ in self.calls], [["--version"]])

    def test_without_the_tool_nothing_is_run_and_there_is_no_usage(self):
        self.assertEqual(usage_antigravity.read(NOW, run=self.run_with(answer(OWN)), tool=None), ())
        self.assertEqual(self.calls, [])

    def test_a_tool_that_fails_is_reported_not_passed_over(self):
        with self.assertRaises(OSError):
            usage_antigravity.read(NOW, run=self.run_with("", code=1), tool=self.tool)

    def installed(self):
        """A file named like the tool where its installer puts it, not yet marked as one that can be run."""
        (self.folder / ".local" / "bin").mkdir(parents=True)
        installed = self.folder / ".local" / "bin" / "agy"
        installed.write_text("#!/bin/sh\n", "utf8")
        return installed

    def test_finding_the_tool_looks_where_its_installer_puts_it(self):
        self.assertIsNone(usage_antigravity.find(path="", home=self.folder))
        installed = self.installed()
        installed.chmod(0o755)
        self.assertEqual(usage_antigravity.find(path="", home=self.folder), installed)
        self.assertEqual(usage_antigravity.find(path=str(self.folder), home=self.folder / "nowhere"), self.tool)

    def test_a_file_that_cannot_be_run_is_not_the_tool(self):
        if WINDOWS:
            self.skipTest("Windows keeps no mark for a file that can be run: there every file counts as one")
        installed = self.installed()
        self.assertIsNone(usage_antigravity.find(path="", home=self.folder))
        installed.chmod(0o755)
        self.assertEqual(usage_antigravity.find(path="", home=self.folder), installed)

    def test_a_tool_reached_only_through_a_relative_search_path_is_not_used(self):
        with contextlib.chdir(self.folder):
            for path in (".", "", os.pathsep + "nowhere"):
                with self.subTest(path=path):
                    self.assertIsNone(usage_antigravity.find(path=path, home=self.folder / "nowhere"))


if __name__ == "__main__":
    unittest.main()
