"""The macOS backend, exercised anywhere with temporary folders and no real apps."""
import os
from pathlib import Path
import plistlib
import runpy
import shlex
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import desktop_feeds
import feeds
import languages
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
        self.assertEqual(mac.data_dir(), self.home / "Library/Application Support/AgentInbox")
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
            kimi = self.bundle(own, "Kimi", "com.moonshot.kimichat")
            # A damaged bundle is skipped. It must not stop the panel from starting.
            for number, damaged in enumerate((b"not a property list", b"<?xml version='1.0'?><plist><dict><key>CFBundle",
                                              plistlib.dumps(["a list, not a dictionary"]))):
                contents = shared / f"damaged {number}" / "Antigravity.app/Contents"
                contents.mkdir(parents=True)
                (contents / "Info.plist").write_bytes(damaged)
                with patch.object(mac, "_app_folders", return_value=[contents.parent.parent, shared, own]):
                    self.assertEqual(mac.app_files(), [codex, None, claude, None, kimi, None, None])
            antigravity = self.bundle(own, "Antigravity", "com.google.antigravity")
            zcode = self.bundle(shared, "ZCode", "any.identifier")
            hermes = self.bundle(own, "Hermes", "any.identifier")
            # Grok is recognised by the identifier of its desktop app, not the browser or terminal version.
            self.bundle(shared, "Grok Bot", "ai.example.other")
            grok = self.bundle(own, "Grok Bot", "com.anysphere.sand")
            self.assertEqual(mac.app_files(), [codex, antigravity, claude, zcode, kimi, hermes, grok])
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

    def test_icons_are_not_read_out_of_programs_and_hermes_windows_are_left_alone(self):
        with self.assertRaises(OSError):
            mac.extract_icon(self.home / "Applications/Hermes.app")
        self.assertIsNone(mac.hermes_window_icon(self.home / "Hermes.ico"))
        self.assertIsNone(mac.hermes_taskbar_icon(1, self.home / "Hermes.ico", restore=True))

    def test_app_bundles_are_folders_and_still_give_the_panel_its_icons(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QIcon, QPixmap
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(["AgentInboxTest", "-platform", "offscreen"])
        load = runpy.run_path(str(Path(__file__).resolve().parent.parent / "legacy" / "inbox.pyw"))["Panel"].load_missing_icons
        bundle = self.bundle(self.home / "Applications", "Claude", "com.anthropic.claudefordesktop")
        pixels = QPixmap(48, 48)
        pixels.fill(Qt.red)
        provider = MagicMock()
        provider.return_value.icon.return_value = QIcon(pixels)
        panel = MagicMock(icons=[QIcon() for _ in feeds.NAMES])
        files = [None, None, bundle] + [None]*(len(feeds.NAMES)-3)
        with patch.dict(load.__globals__, DIR=self.home / "data", paths=lambda: files, QFileIconProvider=provider), \
                patch.object(system, "extract_icon", side_effect=OSError("not on this system")):
            load(panel)
        # Qt reports paths with forward slashes on every system.
        self.assertEqual(Path(provider.return_value.icon.call_args.args[0].filePath()), bundle)
        self.assertEqual([icon.isNull() for icon in panel.icons], [True, True, False] + [True]*(len(feeds.NAMES)-3))
        self.assertIsNotNone(app)

    def test_sign_in_writes_and_removes_only_our_launch_agent(self):
        agents = self.home / "Library/LaunchAgents"
        other = agents / "com.example.other.plist"
        agents.mkdir(parents=True)
        other.write_bytes(plistlib.dumps({"Label": "com.example.other"}))
        self.assertEqual(mac.current_startup(), "")
        exe = "/Applications/Agent Inbox.app/Contents/MacOS/AgentInbox"
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", exe):
            mac.set_startup(True)
            ours = agents / (mac.LABEL + ".plist")
            self.assertEqual(plistlib.loads(ours.read_bytes()), {
                "Label": mac.LABEL, "ProgramArguments": [exe], "RunAtLoad": True})
            if sys.platform != "win32":
                # launchd ignores entries that group or others can write.
                self.assertEqual(stat.S_IMODE(ours.stat().st_mode), 0o644)
            self.assertEqual(mac.current_startup(), mac.startup_command())
            self.assertIn("Agent Inbox.app", mac.startup_command())
        # Started from source, the saved entry points at another program.
        self.assertNotEqual(mac.current_startup(), mac.startup_command())
        self.assertEqual(Path(shlex.split(mac.startup_command())[-1]).name, "inbox.pyw")
        mac.set_startup(False)
        mac.set_startup(False)
        self.assertEqual(sorted(p.name for p in agents.iterdir()), [other.name])
        self.assertEqual(mac.current_startup(), "")

    def test_unreadable_sign_in_entry_disables_the_option(self):
        # The preferences dialog disables its sign-in option on OSError and nothing else.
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
            ["/usr/bin/open", "-b", "com.anthropic.claudefordesktop"], ["/usr/bin/open", "-a", "ZCode"],
            ["/usr/bin/open", "-b", "com.moonshot.kimichat"], ["/usr/bin/open", "-a", "Hermes"],
            ["/usr/bin/open", "-b", "com.anysphere.sand"]])
        seen, runner = self.run_with(returncode=1)
        with runner, self.assertRaises(FileNotFoundError):
            mac.foreground(2)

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
        self.assertIs(mac.select_conversation("Kimi", "A title"), False)
        self.assertIs(mac.open_antigravity("an-id"), False)
        self.assertIsNone(mac.claude_foreground())
        self.assertIsNone(mac.codex_foreground())
        self.assertEqual(mac.visible_questions(1, {"q": "Question"}), set())
        mac.maintain_topmost(1)


class Native(unittest.TestCase):
    def test_app_leaves_the_dock_and_only_a_pinned_panel_follows_everywhere(self):
        appkit, objc = MagicMock(), MagicMock()
        appkit.NSApplicationActivationPolicyAccessory = 1
        appkit.NSWindowCollectionBehaviorCanJoinAllSpaces = 1
        appkit.NSWindowCollectionBehaviorFullScreenAuxiliary = 256
        appkit.NSWindowCollectionBehaviorMoveToActiveSpace = 2
        appkit.NSNormalWindowLevel = 0
        objc.error = RuntimeError
        with patch.dict(sys.modules, {"AppKit": appkit, "objc": objc}), \
                patch.object(mac, "_cocoa", return_value=False):
            # Under another Qt platform plugin a window id is not an NSView pointer.
            mac.app_started()
            mac.panel_shown(4096, True)
            appkit.NSApplication.sharedApplication.assert_not_called()
            objc.objc_object.assert_not_called()
        with patch.dict(sys.modules, {"AppKit": appkit, "objc": objc}), \
                patch.object(mac, "_cocoa", return_value=True):
            mac.app_started()
            appkit.NSApplication.sharedApplication.return_value.setActivationPolicy_.assert_called_once_with(1)
            window = objc.objc_object.return_value.window.return_value
            # Qt asks a window that stays on top to move to the active Space. AppKit
            # refuses that together with joining every Space. Other bits must survive.
            window.collectionBehavior.return_value = 8 | 2
            mac.panel_shown(4096, True)
            self.assertEqual(objc.objc_object.call_args.kwargs["c_void_p"].value, 4096)
            window.setCollectionBehavior_.assert_called_once_with(8 | 257)
            window.setLevel_.assert_not_called()  # Qt already floats a window that stays on top
            # Unpinned, it is an ordinary window again, on the Space where it was left.
            window.collectionBehavior.return_value = 8 | 257
            mac.panel_shown(4096, False)
            window.setCollectionBehavior_.assert_called_with(8)
            window.setLevel_.assert_called_once_with(0)
            # A refusal from AppKit is logged. It must not stop the panel from showing.
            window.setCollectionBehavior_.side_effect = objc.error("refused")
            with self.assertLogs(level="WARNING"):
                mac.panel_shown(4096, True)
            window.setCollectionBehavior_.side_effect = None
            objc.objc_object.return_value.window.return_value = None
            mac.panel_shown(4096, True)
            self.assertEqual(window.setCollectionBehavior_.call_count, 3)


class Wiring(unittest.TestCase):
    def test_macos_selects_this_backend(self):
        if sys.platform == "darwin":
            for name in mac.__all__:
                self.assertIs(getattr(system, name), getattr(mac, name), name)

    def test_the_hermes_source_reads_where_the_backend_points(self):
        self.assertEqual(desktop_feeds.HERMES_DB, system.hermes_data() / "state.db")

    def test_every_backend_names_a_font(self):
        import system_other
        import system_windows
        self.assertEqual(system_windows.ui_font(), "Microsoft YaHei UI")
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(["AgentInboxTest", "-platform", "offscreen"])
        for backend in (mac, system_other):
            self.assertTrue(backend.ui_font())
        self.assertIsNotNone(app)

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
