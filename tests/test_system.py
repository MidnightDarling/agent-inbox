"""The operating system seam. No Windows libraries or settings writes required."""
import ast
from pathlib import Path
import runpy
import shlex
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

import feeds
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

    def test_sign_in_uses_installed_exe_and_only_our_value(self):
        registry = MagicMock()
        exe = r"C:\Example Folder\AgentInbox.exe"
        with patch.dict(sys.modules, {"winreg": registry}), patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "executable", exe):
            system_windows.set_startup(True)
            key = registry.CreateKeyEx.return_value.__enter__.return_value
            registry.CreateKeyEx.assert_called_once_with(registry.HKEY_CURRENT_USER, system_windows.START_KEY,
                                                         0, registry.KEY_SET_VALUE)
            registry.SetValueEx.assert_called_once_with(key, "AgentInbox", 0, registry.REG_SZ, f'"{exe}"')
            system_windows.set_startup(False)
            registry.DeleteValue.assert_called_once_with(key, "AgentInbox")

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
            system_windows.foreground(6)
        start.assert_called_once_with("grokbot://app/v1/open")

    def test_windows_looks_for_every_app(self):
        with patch.dict(sys.modules, psutil=Mock(process_iter=Mock(return_value=[]))), \
                patch.multiple(system_windows, _antigravity=Mock(), _installed=Mock(), _grok=Mock(), _packaged=Mock()):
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


class StartedFromSource(unittest.TestCase):
    """The command each system keeps to start the panel at sign-in, when the panel runs from source."""

    def test_the_command_each_backend_writes_names_the_panel_where_it_lies(self):
        named = {"macOS": shlex.split(system_macos.startup_command())[-1],
                 "Windows": system_windows.startup_command().rsplit('"', 2)[1]}
        for name, file in named.items():
            with self.subTest(system=name):
                self.assertEqual(Path(file), ROOT / "panel" / "app.py")
                self.assertTrue(Path(file).is_file())


if __name__ == "__main__":
    unittest.main()
