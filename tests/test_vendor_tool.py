"""Finding a vendor's own tool and talking with it. The tools here are small made-up programs in a throwaway folder."""
import contextlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import vendor_tool

WINDOWS = sys.platform == "win32"
# A made-up tool. It greets, says something that is no message, and answers every message with the same number.
ANSWERS = """
import json, sys
print("Welcome!", flush=True)
for line in sys.stdin:
    message = json.loads(line)
    print(json.dumps(["not", "a message"]), flush=True)
    print(json.dumps({"id": 0, "news": "of its own accord"}), flush=True)
    print(json.dumps({"id": message["id"], "heard": message["say"]}), flush=True)
"""


def named(name):
    return name + ((os.environ.get("PATHEXT") or ".EXE").split(os.pathsep)[0] if WINDOWS else "")


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))

    def tool(self, *place, name="howler"):
        """A file that can be started, in a folder of the throwaway home."""
        folder = self.folder.joinpath(*place)
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / named(name)
        file.write_text("#!/bin/sh\n", "utf8")
        file.chmod(0o755)
        return file


class Find(Folder):
    def test_the_search_path_goes_before_the_places_installers_use(self):
        in_home = self.tool(".local", "bin")
        self.assertEqual(vendor_tool.find("howler", path="", home=self.folder), in_home)
        on_path = self.tool("somewhere")
        self.assertEqual(vendor_tool.find("howler", path=str(on_path.parent), home=self.folder), on_path)

    def test_a_folder_of_the_vendors_own_goes_before_the_search_path(self):
        on_path, own = self.tool("somewhere"), self.tool("vendor")
        self.assertEqual(vendor_tool.find("howler", path=str(on_path.parent), home=self.folder, first=(self.folder / "nowhere", own.parent)), own)

    def test_a_tool_installed_with_npm_into_the_users_own_folder_is_found(self):
        self.assertIsNone(vendor_tool.find("howler", path="", home=self.folder))
        with_npm = self.tool(".npm-global", "bin")
        self.assertEqual(vendor_tool.find("howler", path="", home=self.folder), with_npm)

    def test_without_a_path_given_the_places_everybody_shares_are_searched_too(self):
        shared = self.tool("shared")
        with mock.patch.dict(os.environ, {"PATH": ""}), mock.patch.object(vendor_tool, "_shared", return_value=(str(shared.parent),)):
            self.assertEqual(vendor_tool.find("howler", home=self.folder), shared)
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertEqual(vendor_tool._shared(), ("/opt/homebrew/bin", "/usr/local/bin"), "neither is on the search path the Dock gives")
        with mock.patch.object(sys, "platform", "win32"), mock.patch.dict(os.environ, {"APPDATA": str(self.folder)}):
            self.assertEqual(vendor_tool._shared(), (str(self.folder / "npm"),))

    def test_a_file_in_the_folder_howlbox_runs_in_is_never_taken_for_the_tool(self):
        self.tool()
        with contextlib.chdir(self.folder):
            for path in (".", "", os.pathsep + "nowhere"):
                with self.subTest(path=path):
                    self.assertIsNone(vendor_tool.find("howler", path=path, home=self.folder / "nowhere"))

    @unittest.skipIf(WINDOWS, "Windows tells by the name whether a file can be started")
    def test_a_file_that_cannot_be_started_is_no_tool(self):
        self.tool(".local", "bin").chmod(0o644)
        self.assertIsNone(vendor_tool.find("howler", path="", home=self.folder))


class Environment(Folder):
    def path(self, given):
        with mock.patch.dict(os.environ, {"PATH": given}), mock.patch.object(Path, "home", return_value=self.folder):
            return vendor_tool.environment()["PATH"].split(os.pathsep)

    def test_a_tool_finds_what_it_needs_in_the_places_installers_use_after_what_was_there(self):
        first = str(self.folder / "first")
        found = self.path(first)
        self.assertEqual(found[0], first)
        for folder in (".local", ".npm-global"):
            self.assertIn(str(self.folder / folder / "bin"), found)

    def test_no_folder_is_named_twice_and_none_is_the_one_howlbox_runs_in(self):
        there = str(self.folder / ".local" / "bin")
        found = self.path(os.pathsep.join(["", there, ""]))
        self.assertEqual((found[0], found.count(there)), (there, 1))
        self.assertNotIn("", found)
        self.assertNotIn("", self.path(""))

    def test_variables_for_the_tool_are_added_and_the_rest_is_kept(self):
        with mock.patch.dict(os.environ, {"HOWL": "kept", "QUIET": "no"}):
            found = vendor_tool.environment(QUIET="yes")
            self.assertEqual((found["HOWL"], found["QUIET"], os.environ["QUIET"]), ("kept", "yes", "no"))


class Started(Folder):
    def popen(self, command, **given):
        """Start a real process, and keep it to look at afterwards."""
        self.options = given
        self.process = subprocess.Popen(command, **given)
        return self.process


class Run(Started):
    def run_it(self, program, patience=20, **options):
        return vendor_tool.run([sys.executable, "-I", "-c", program], patience, self.popen, **options)

    def test_a_tool_that_says_what_it_has_to_say_and_ends_is_heard_out(self):
        ended = self.run_it("import sys; sys.stdout.buffer.write('ä\\n'.encode()); sys.stderr.buffer.write(b'oh \\xff'); sys.exit(3)", cwd=self.folder)
        self.assertEqual((ended.returncode, ended.stdout, ended.stderr), (3, "ä\n", "oh \N{REPLACEMENT CHARACTER}"))
        self.assertNotIn("shell", self.options)
        self.assertEqual(self.options["cwd"], self.folder)

    def test_a_tool_that_waits_for_somebody_to_type_is_told_that_nobody_will(self):
        self.assertEqual(self.run_it("import sys; print(repr(sys.stdin.read()))").stdout.strip(), "''")
        self.assertIs(self.options["stdin"], subprocess.DEVNULL, "also where the tests themselves could be typed to")

    def test_a_tool_that_takes_too_long_is_ended(self):
        began = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            self.run_it("import time; time.sleep(60)", patience=.3)
        self.assertLess(time.monotonic() - began, 30)
        self.assertIsNotNone(self.process.returncode)

    @unittest.skipIf(WINDOWS, "Windows only knows the hard way")
    def test_it_is_asked_to_end_before_it_is_made_to_and_so_is_what_it_started(self):
        done, ready = self.folder / "done", self.folder / "ready"
        real = f"""
import signal, sys, time
def end(*_):
    time.sleep(.5); open({str(done)!r}, "w").close(); sys.exit()
signal.signal(signal.SIGTERM, end); open({str(ready)!r}, "w").close(); time.sleep(60)
"""
        with self.assertRaises(subprocess.TimeoutExpired):
            self.run_it(f"import subprocess, sys; subprocess.run([sys.executable, '-c', {real!r}])", patience=1.5)
        self.assertEqual((ready.is_file(), done.is_file()), (True, True), "it was up in time, and could put its things in order")


class Talking(Started):
    def talk(self, program, patience=20, **options):
        """A conversation with a real process that runs a made-up tool."""
        return vendor_tool.talking([sys.executable, "-I", "-c", program], patience, self.popen, **options)

    def test_an_answer_is_told_from_everything_else_the_tool_says(self):
        with self.talk(ANSWERS) as talk:
            for number in (1, 2):
                talk.say({"id": number, "say": "ahoo"})
                self.assertEqual(talk.hear(lambda message: message.get("id") == number), {"id": number, "heard": "ahoo"})
        self.assertIsNotNone(self.process.returncode)
        self.assertNotIn("shell", self.options)

    def test_a_tool_that_ends_without_an_answer_is_an_error(self):
        with self.assertRaises(OSError), self.talk("print('nothing to say')") as talk:
            talk.hear(lambda message: True)

    def test_a_tool_that_never_answers_is_ended_when_the_time_is_up(self):
        began = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired), self.talk("import time; time.sleep(60)", patience=.3) as talk:
            talk.hear(lambda message: True)
        self.assertLess(time.monotonic() - began, 30)
        self.assertIsNotNone(self.process.returncode)

    @unittest.skipIf(WINDOWS, "Windows has no way to end a tool together with what it started")
    def test_the_time_is_up_for_what_the_tool_started_as_well(self):
        child = self.folder / "child"
        real = f"import os, time; open({str(child)!r}, 'w').write(str(os.getpid())); time.sleep(60)"
        began = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired), self.talk(f"import subprocess, sys; subprocess.run([sys.executable, '-c', {real!r}])", patience=1.5) as talk:
            talk.hear(lambda message: True)
        self.assertLess(time.monotonic() - began, 30)
        left = int(child.read_text())
        for _ in range(200):
            try:
                os.kill(left, 0)
            except ProcessLookupError:
                return
            time.sleep(.02)
        self.fail("it was left running")

    @unittest.skipIf(WINDOWS, "Windows only knows the hard way")
    def test_when_the_time_is_up_it_is_asked_to_end_before_it_is_made_to(self):
        done = self.folder / "done"
        orderly = f"""
import signal, sys, time
def end(*_):
    open({str(done)!r}, "w").close(); sys.exit()
signal.signal(signal.SIGTERM, end); print("{{}}", flush=True); time.sleep(60)
"""
        with self.assertRaises(subprocess.TimeoutExpired), self.talk(orderly, patience=1.5) as talk:
            talk.hear(lambda message: message == {})
            talk.hear(lambda message: True)
        self.assertTrue(done.is_file(), "it may be in the middle of renewing its login")

    @unittest.skipIf(WINDOWS, "Windows only knows the hard way")
    def test_so_is_what_it_started_even_if_the_starter_is_gone_at_once(self):
        done, ready = self.folder / "done", self.folder / "ready"
        real = f"""
import signal, sys, time
def end(*_):
    time.sleep(.5); open({str(done)!r}, "w").close(); sys.exit()
signal.signal(signal.SIGTERM, end); open({str(ready)!r}, "w").close(); time.sleep(60)
"""
        with self.assertRaises(subprocess.TimeoutExpired), self.talk(f"import subprocess, sys; subprocess.run([sys.executable, '-c', {real!r}])", patience=1.5) as talk:
            talk.hear(lambda message: True)
        self.assertTrue(ready.is_file(), "it was up in time")
        self.assertTrue(done.is_file())

    @unittest.skipIf(WINDOWS, "Windows has no way to end a tool together with what it started")
    def test_what_does_not_listen_is_made_to_end_even_if_the_starter_is_gone(self):
        real = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(15)"
        began = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired), self.talk(f"import subprocess, sys; subprocess.run([sys.executable, '-c', {real!r}])", patience=1) as talk:
            talk.hear(lambda message: True)
        self.assertLess(time.monotonic() - began, 10)

    def test_a_tool_that_is_given_the_time_ends_by_itself(self):
        done = self.folder / "done"
        program = f"import sys, time; print('{{}}', flush=True); sys.stdin.read(); time.sleep(.2); open({str(done)!r}, 'w').close()"
        with self.talk(program, leave=20) as talk:
            talk.hear(lambda message: message == {})
        self.assertEqual((self.process.returncode, done.is_file()), (0, True), "it could put its things in order")

    def test_and_is_ended_when_it_does_not(self):
        with self.talk("import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('{}', flush=True); time.sleep(60)", leave=.2) as talk:
            talk.hear(lambda message: message == {})
        self.assertNotIn(self.process.returncode, (0, None))

    def test_what_goes_wrong_in_the_conversation_is_passed_on_and_the_tool_ends(self):
        with self.assertRaises(KeyError), self.talk(ANSWERS):
            raise KeyError("ours")
        self.assertIsNotNone(self.process.returncode)


if __name__ == "__main__":
    unittest.main()
