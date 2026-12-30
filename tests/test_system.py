"""The operating system seam. No Windows libraries or settings writes required."""
import ast
from contextlib import contextmanager
import ctypes
from pathlib import Path
import runpy
import shlex
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

import feeds
from sign_in import TooLong
import system
import system_macos
import system_other
import system_windows

ROOT = Path(__file__).resolve().parent.parent
# Where the shared readers and the platform layer lie.
SHARED = ROOT / "src" / "howlbox"
WINDOWS_ONLY = {"psutil", "pythoncom", "win32api", "win32com", "win32con", "win32gui", "win32process",
                "win32file", "winreg", "winsound"}


def exported(path):
    for node in ast.parse(path.read_text(encoding="utf8")).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            return set(ast.literal_eval(node.value))
    raise AssertionError(path.name + " must declare __all__")


class Registry:
    """A stand-in for `winreg`: the values of each key of the current user, by the key's path."""

    HKEY_CURRENT_USER, KEY_SET_VALUE, REG_SZ, REG_BINARY = "HKCU", 2, 1, 3

    def __init__(self, **keys):
        self.keys = {path: dict(values) for path, values in keys.items()}

    @contextmanager
    def OpenKey(self, root, path, reserved=0, access=None):
        yield self._there(self.keys, path)

    @contextmanager
    def CreateKeyEx(self, root, path, reserved=0, access=None):
        yield self.keys.setdefault(path, {})

    def QueryValueEx(self, key, name):
        value = self._there(key, name)
        return value, self.REG_BINARY if isinstance(value, bytes) else self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        key[name] = value

    def DeleteValue(self, key, name):
        del key[self._there(key, name) and name]

    @staticmethod
    def _there(holder, name):
        if name not in holder:
            raise FileNotFoundError(2, "The system cannot find the file specified")
        return holder[name]


class SystemSeam(unittest.TestCase):
    def test_every_backend_offers_the_same_names(self):
        backends = sorted(SHARED.glob("system_*.py"))
        self.assertIn("system_windows.py", [p.name for p in backends])
        self.assertGreater(len(backends), 1)
        expected = exported(SHARED / "system_windows.py")
        self.assertTrue(expected)
        for path in backends:
            self.assertEqual(exported(path), expected, path.name)
            defined = runpy.run_path(str(path))
            for name in expected:
                self.assertTrue(callable(defined[name]), f"{path.name}: {name}")

    def test_selected_backend_is_wired_through(self):
        for name in exported(SHARED / "system_windows.py"):
            self.assertTrue(hasattr(system, name), name)
            if sys.platform == "win32":
                self.assertIs(getattr(system, name), getattr(system_windows, name), name)

    def test_windows_backend_has_no_top_level_windows_imports(self):
        tree = ast.parse((SHARED / "system_windows.py").read_text(encoding="utf8"))
        top = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                top.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                top.add((node.module or "").split(".")[0])
        self.assertFalse(top & WINDOWS_ONLY)

    def windows(self, exe=r"C:\Example Folder\Howlbox.exe", **keys):
        """The program at work as the installed `exe`, with the registry a stand-in that holds `keys`."""
        registry = Registry(**keys)
        self.enterContext(patch.dict(sys.modules, winreg=registry))
        self.enterContext(patch.multiple(sys, frozen=True, executable=exe, create=True))
        return registry

    def test_sign_in_uses_installed_exe_and_only_our_value(self):
        run, noted = system_windows.START_KEY, system_windows.NOTED_KEY
        others = {run: {"Another": '"C:\\Another.exe"'}, noted: {"Another": bytes([3])}}
        registry = self.windows(**others)
        self.assertEqual(system_windows.current_startup(), "")
        system_windows.set_startup(True)
        self.assertEqual(registry.keys[run], {**others[run], "Howlbox": r'"C:\Example Folder\Howlbox.exe"'})
        self.assertEqual(system_windows.current_startup(), system_windows.startup_command())
        system_windows.set_startup(False)
        system_windows.set_startup(False)
        self.assertEqual(registry.keys, others)

    def test_an_entry_switched_off_in_windows_own_settings_counts_as_none(self):
        # Task Manager leaves the entry and notes beside it that it is off: an odd first byte, then when that was.
        self.windows()
        command = system_windows.startup_command()
        for note, starts in ((None, True), (b"", True), (bytes(12), True), (bytes([2]) + bytes(11), True), (bytes([6]) + bytes(11), True),
                             (bytes([3, 0, 0, 0]) + bytes(range(8)), False), (bytes([7]) + bytes(11), False), ("not a note", True)):
            with self.subTest(note=note):
                noted = {} if note is None else {system_windows.NOTED_KEY: {"Howlbox": note}}
                self.windows(**{system_windows.START_KEY: {"Howlbox": command}}, **noted)
                self.assertEqual(system_windows.current_startup(), command if starts else "")

    def test_switching_it_on_here_outweighs_that_and_switching_it_off_leaves_no_note_behind(self):
        off = bytes([3]) + bytes(11)
        registry = self.windows(**{system_windows.START_KEY: {"Howlbox": "x"}, system_windows.NOTED_KEY: {"Howlbox": off, "Another": off}})
        system_windows.set_startup(True)
        self.assertEqual(system_windows.current_startup(), system_windows.startup_command())
        self.assertEqual(registry.keys[system_windows.NOTED_KEY], {"Another": off})
        registry.keys[system_windows.NOTED_KEY]["Howlbox"] = off
        system_windows.set_startup(False)
        self.assertEqual(registry.keys, {system_windows.START_KEY: {}, system_windows.NOTED_KEY: {"Another": off}})

    def test_a_step_that_windows_refuses_starts_nothing_that_was_switched_off(self):
        # An older copy lies elsewhere, and the user has switched its entry off in Task Manager.
        older = {system_windows.START_KEY: {"Howlbox": "older"}, system_windows.NOTED_KEY: {"Howlbox": bytes([3]) + bytes(11)}}
        for step in ("SetValueEx", "DeleteValue"):
            with self.subTest(step):
                registry = self.windows(**older)
                with patch.object(registry, step, Mock(side_effect=PermissionError)), self.assertRaises(PermissionError):
                    system_windows.set_startup(True)
                self.assertEqual(system_windows.current_startup(), "")

    def test_a_path_too_long_for_windows_is_refused_before_anything_is_written(self):
        # A command may have 260 characters with the sign that ends it. The two quotes around the path count as well.
        for length, taken in ((259, True), (260, False)):
            noted = {system_windows.NOTED_KEY: {"Howlbox": bytes([3])}}
            registry = self.windows("C:\\" + "x" * (length - len(r'"C:\\H.exe"')) + "\\H.exe", **noted)
            with self.subTest(length=length):
                self.assertEqual(len(system_windows.startup_command()), length)
                if taken:
                    system_windows.set_startup(True)
                else:
                    with self.assertRaises(TooLong):
                        system_windows.set_startup(True)
                self.assertEqual(registry.keys != noted, taken)
                system_windows.set_startup(False)

    def grok_path(self, command, drive=3, exists=True):
        """What the lookup returns for a registered command, and whether it touched the file."""
        registry, files = MagicMock(), MagicMock()
        registry.QueryValueEx.return_value = (command, 1)
        files.GetDriveType.return_value = drive
        with patch.dict(sys.modules, winreg=registry, win32file=files,
                        win32con=Mock(DRIVE_REMOVABLE=2, DRIVE_FIXED=3)), \
                patch.object(Path, "is_file", return_value=exists) as probe:
            return system_windows._grok(), probe.called

    def test_grok_is_found_and_opened_through_its_own_link_handler(self):
        exe = r"C:\Users\Example Name\AppData\Local\Programs\Grok Bot\Grok Bot.exe"
        for command in (f'"{exe}" "%1"', f"{exe} %1"):
            self.assertEqual(self.grok_path(command), (Path(exe), True))
        self.assertEqual(self.grok_path(f'"{exe}" "%1"', exists=False), (None, True))
        registry = MagicMock()
        registry.OpenKey.side_effect = FileNotFoundError()
        with patch.dict(sys.modules, winreg=registry):
            self.assertIsNone(system_windows._grok())
        windows = {name: MagicMock() for name in ("psutil", "win32gui", "win32process")}
        with patch.dict(sys.modules, windows), patch.object(system_windows.os, "startfile", create=True) as start:
            system_windows.foreground(4)
        start.assert_called_once_with("grokbot://app/v1/open")

    def test_muse_is_not_known_where_nobody_has_seen_its_records(self):
        for module in (system_windows, system_other):
            self.assertIsNone(module.muse_cache())
            self.assertIsNone(module.duet_library())
            self.assertIsNone(module.small_picture(b"a picture", 96))
        windows = {name: MagicMock() for name in ("psutil", "win32gui", "win32process")}
        with patch.dict(sys.modules, windows), self.assertRaises(FileNotFoundError):
            system_windows.foreground(5)

    def test_windows_looks_for_every_app(self):
        with patch.dict(sys.modules, psutil=Mock(process_iter=Mock(return_value=[]))), \
                patch.multiple(system_windows, _antigravity=Mock(), _grok=Mock(), _packaged=Mock(), _local=Mock(return_value=Path("local"))):
            self.assertEqual(len(system_windows.app_files()), len(feeds.NAMES))

    def test_a_grok_handler_on_the_network_is_never_probed(self):
        for command in (r'"\\server\share\Grok Bot.exe" "%1"', '"//server/share/Grok Bot.exe" "%1"',
                        r'"\\?\UNC\server\share\Grok Bot.exe" "%1"', r'"Grok Bot.exe" "%1"',
                        r'"C:Grok Bot.exe" "%1"', '', '"'):
            self.assertEqual(self.grok_path(command), (None, False), command)
        # A drive letter can stand for a network folder (4) or for nothing (1).
        for drive in (1, 4):
            self.assertEqual(self.grok_path(r'"Z:\Grok Bot.exe" "%1"', drive), (None, False), drive)

    def test_placeholder_backend_knows_every_app(self):
        self.assertEqual(system_other.app_files(), [None] * len(feeds.NAMES))

    def test_a_system_that_starts_nothing_at_sign_in_has_no_command_for_it(self):
        # That is how the panel knows to leave the line out.
        self.assertEqual(system_other.startup_command(), "")


class PreferredLanguages(unittest.TestCase):
    """Which languages the user of a computer prefers, as its system tells it."""

    def windows(self, *names, refuses=False):
        """What the Windows layer makes of a Windows that speaks these languages to its user."""
        def tell(flags, count, buffer, size):
            # As Microsoft describes GetUserPreferredUILanguages: a zero after each name and one more at the end. Where it fails, what it leaves means nothing.
            self.assertEqual(flags, 8, "names such as zh-CN, not numbers")
            told = "".join(name + "\0" for name in names) + "\0"
            fits = min(len(told), size._obj.value)
            count._obj.value, size._obj.value, buffer[:fits] = len(names), len(told), told[:fits]
            return 0 if refuses or fits < len(told) else 1
        kernel = SimpleNamespace(GetUserPreferredUILanguages=tell)
        with patch.object(ctypes, "windll", SimpleNamespace(kernel32=kernel), create=True):
            return system_windows.preferred_languages()

    def test_windows_tells_them_by_name_and_in_their_order(self):
        for names in (["zh-CN"], ["zh-TW", "en-US"], ["de-AT", "de-DE", "en-GB"], []):
            with self.subTest(names):
                self.assertEqual(self.windows(*names), names)

    def test_a_windows_that_does_not_answer_names_none(self):
        self.assertEqual(self.windows("de-AT", refuses=True), [])

    @unittest.skipUnless(sys.platform == "win32", "asks Windows itself")
    def test_the_windows_this_runs_on_names_at_least_one(self):
        names = system_windows.preferred_languages()
        self.assertTrue(names)
        for name in names:
            self.assertRegex(name, r"^[a-z]{2,3}(-[A-Za-z0-9]+)*$")

    def test_a_system_without_a_layer_of_its_own_is_not_asked(self):
        self.assertEqual(system_other.preferred_languages(), [])


class StartedFromSource(unittest.TestCase):
    """The command each system keeps to start the panel at sign-in, when the panel runs from source."""

    def test_the_command_each_backend_writes_names_the_panel_where_it_lies(self):
        named = {"macOS": shlex.split(system_macos.startup_command())[-2],
                 "Windows": system_windows.startup_command().rsplit('"', 2)[1]}
        for name, file in named.items():
            with self.subTest(system=name):
                self.assertEqual(Path(file), ROOT / "panel" / "app.py")
                self.assertTrue(Path(file).is_file())


if __name__ == "__main__":
    unittest.main()
