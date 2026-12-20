"""See-through windows on Windows: kept clear, hidden until asked for, and quiet, while other systems are left alone."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import panel_windows


class FixPoint:
    NORTH = 1
    WEST = 2
    EAST = 4
    SOUTH = 8


class FakeBase:
    """Stands in for `BrowserView.BrowserForm` without opening a window."""

    def __init__(self, window, cache_dir):
        self.pywebview_window = window
        self.cache_dir = cache_dir
        self.Handle = SimpleNamespace(ToInt64=lambda: 0x123400005678)
        self.InvokeRequired = False
        self.invoked = []
        self._min_size = (0, 0)
        self._scale = 1.5
        self.Location = SimpleNamespace(X=300, Y=45)
        self.Width = 708
        self.Height = 900
        self.shown = Mock()
        self.webview = SimpleNamespace(DefaultBackgroundColor="opaque", Focus=Mock())
        self.base_shown = 0
        self.activated = 0
        self.themes = 0
        self.MinimumSize = window.min_size
        self.TopMost = window.on_top
        self.update_title_bar_theme()

    def Invoke(self, step):
        self.invoked.append(step)
        step()

    @property
    def MinimumSize(self):
        return self._min_size

    @MinimumSize.setter
    def MinimumSize(self, value):
        self._min_size = value

    def update_title_bar_theme(self):
        self.themes += 1

    def Show(self):
        self.base_shown += 1

    def Activate(self):
        self.activated += 1

    def on_shown(self, *_):
        self.shown.set()
        self.webview.Focus()


def fake_apis(exstyle=0):
    user32 = Mock()
    user32.GetWindowLongW.return_value = exstyle
    return {
        "user32": user32,
        "topmost": "TOPMOST",
        "notopmost": "NOTOPMOST",
        "disable_backdrop": Mock(),
        "enable_alpha": Mock(),
    }


class CreateWindowTest(unittest.TestCase):
    def test_other_systems_receive_the_options_unchanged(self):
        created = MagicMock()
        webview = Mock(create_window=Mock(return_value=created))
        with patch.dict(sys.modules, webview=webview):
            result = panel_windows.create_window("Agent Inbox", transparent=True, hidden=True, platform="darwin")
        self.assertIs(result, created)
        webview.create_window.assert_called_once_with("Agent Inbox", transparent=True, hidden=True)
        self.assertNotIn(created, panel_windows.SEE_THROUGH)

    def test_windows_turns_off_the_librarys_transparent_flag_and_remembers_the_window(self):
        created = MagicMock()
        webview = Mock(create_window=Mock(return_value=created))
        with patch.dict(sys.modules, webview=webview):
            result = panel_windows.create_window("Agent Inbox", transparent=True, hidden=True, platform="win32")
        self.assertIs(result, created)
        webview.create_window.assert_called_once_with(
            "Agent Inbox", transparent=False, background_color="#000000", hidden=True,
        )
        self.assertIn(created, panel_windows.SEE_THROUGH)

    def test_a_window_opened_after_start_is_already_known_to_be_see_through_during_construction(self):
        seen_during_init = []

        def build(*_, **__):
            window = MagicMock()
            seen_during_init.append(panel_windows._wants_see_through(window))
            return window

        webview = Mock(create_window=Mock(side_effect=build))
        with patch.dict(sys.modules, webview=webview):
            window = panel_windows.create_window("Agent Inbox", transparent=True, platform="win32")
        self.assertEqual(seen_during_init, [True])
        self.assertIn(window, panel_windows.SEE_THROUGH)

    def test_start_leaves_other_systems_straight_to_webview(self):
        webview = Mock()
        with patch.dict(sys.modules, webview=webview):
            panel_windows.start(platform="darwin")
        webview.start.assert_called_once_with()


class FakeWindow:
    def __init__(self, focus=False, on_top=True, resizable=False, min_size=(200, 100)):
        self.focus = focus
        self.on_top = on_top
        self.resizable = resizable
        self.min_size = min_size


class PanelFormTest(unittest.TestCase):
    def make_window(self, *, focus=False, on_top=True, resizable=False, see_through=True):
        window = FakeWindow(focus=focus, on_top=on_top, resizable=resizable)
        if see_through:
            panel_windows.SEE_THROUGH.add(window)
        return window

    def test_a_see_through_window_gets_transparent_webview_ground_and_dwm_alpha(self):
        apis = fake_apis(panel_windows.WS_EX_TOPMOST)
        Form = panel_windows.make_form(FakeBase, "TRANSPARENT", lambda fn: fn, FixPoint, apis)
        window = self.make_window(focus=False, on_top=True, resizable=False, see_through=True)
        form = Form(window, "cache")
        self.assertEqual(form.webview.DefaultBackgroundColor, "TRANSPARENT")
        apis["enable_alpha"].assert_called_once_with(0x123400005678)
        apis["disable_backdrop"].assert_called_once_with(0x123400005678)
        self.assertEqual(form.MinimumSize, (0, 0))
        self.assertTrue(form.TopMost)
        apis["user32"].SetWindowPos.assert_called_once_with(
            0x123400005678, "TOPMOST", 0, 0, 0, 0,
            panel_windows.SWP_NOMOVE | panel_windows.SWP_NOSIZE | panel_windows.SWP_NOACTIVATE,
        )

    def test_a_system_theme_change_keeps_the_system_backdrop_off(self):
        apis = fake_apis()
        Form = panel_windows.make_form(FakeBase, "TRANSPARENT", lambda fn: fn, FixPoint, apis)
        form = Form(self.make_window(see_through=True), "cache")
        apis["disable_backdrop"].reset_mock()
        form.update_title_bar_theme()
        apis["disable_backdrop"].assert_called_once_with(0x123400005678)

    def test_a_quiet_window_shows_without_taking_focus(self):
        apis = fake_apis()
        Form = panel_windows.make_form(FakeBase, "TRANSPARENT", lambda fn: fn, FixPoint, apis)
        form = Form(self.make_window(focus=False), "cache")
        form.InvokeRequired = True
        form.show()
        self.assertEqual(len(form.invoked), 1)
        self.assertEqual(form.base_shown, 0)
        self.assertEqual(form.activated, 0)
        apis["user32"].ShowWindow.assert_called_once_with(0x123400005678, panel_windows.SW_SHOWNOACTIVATE)
        form.shown.set.assert_called_once_with()
        form.on_shown()
        form.webview.Focus.assert_not_called()

    def test_a_window_that_asks_for_focus_is_shown_and_activated(self):
        apis = fake_apis()
        Form = panel_windows.make_form(FakeBase, "TRANSPARENT", lambda fn: fn, FixPoint, apis)
        form = Form(self.make_window(focus=True, on_top=False), "cache")
        form.show()
        self.assertEqual(form.base_shown, 1)
        self.assertEqual(form.activated, 1)
        apis["user32"].ShowWindow.assert_not_called()
        form.on_shown()
        form.webview.Focus.assert_called_once_with()

    def test_moving_and_resizing_never_pass_showwindow_or_activate(self):
        apis = fake_apis()
        Form = panel_windows.make_form(FakeBase, "TRANSPARENT", lambda fn: fn, FixPoint, apis)
        form = Form(self.make_window(focus=False), "cache")
        apis["user32"].SetWindowPos.reset_mock()

        form.move(100, 24)
        apis["user32"].SetWindowPos.assert_called_once_with(
            0x123400005678, 0, 150, 36, 0, 0,
            panel_windows.SWP_NOSIZE | panel_windows.SWP_NOZORDER | panel_windows.SWP_NOACTIVATE,
        )

        apis["user32"].SetWindowPos.reset_mock()
        form.resize(472, 500, FixPoint.NORTH | FixPoint.WEST)
        _, args, _ = apis["user32"].SetWindowPos.mock_calls[0]
        self.assertEqual(
            args,
            (0x123400005678, 0, 300, 45, 708, 750,
             panel_windows.SWP_NOMOVE | panel_windows.SWP_NOZORDER | panel_windows.SWP_NOACTIVATE),
        )
        self.assertEqual(args[-1] & 0x0040, 0, "SWP_SHOWWINDOW must never be set on resize")

        apis["user32"].SetWindowPos.reset_mock()
        form.resize(400, 500, FixPoint.EAST | FixPoint.SOUTH)
        _, args, _ = apis["user32"].SetWindowPos.mock_calls[0]
        self.assertEqual(
            args,
            (0x123400005678, 0, 408, 195, 600, 750,
             panel_windows.SWP_NOZORDER | panel_windows.SWP_NOACTIVATE),
        )


if __name__ == "__main__":
    unittest.main()
