"""Keeping see-through windows clear, hidden until asked for, and quiet on Windows.

`pywebview` 6.2.1 says window transparency is not supported on Windows. Passing `transparent=True`
there leaves the WinForms host its `#F0F0F0` grey ground behind the WebView2 surface, and makes its
navigation handler call `form.Show()` and `form.Activate()` as soon as a page starts loading — showing
a hidden panel while the wake screen is still up, and taking keyboard focus despite `focus=False`.
WinForms and `pywebview` also activate or reveal a window when setting `MinimumSize` or `TopMost`, and
when moving, resizing or showing it.

On Windows, see-through windows are therefore handed to `pywebview` with `transparent=False` and given
per-pixel DWM composition and non-activating Win32 placement through a `BrowserForm` subclass. Other
systems go straight to `pywebview` unchanged.
"""
import ctypes
import sys
import threading
import weakref

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008

SW_SHOWNOACTIVATE = 4

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

DWM_BB_ENABLE = 0x00000001
DWM_BB_BLURREGION = 0x00000002
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_NONE = 1

SEE_THROUGH = weakref.WeakSet()
_LOCK = threading.Lock()
_PENDING = 0
_APIS = None


def _remember(window):
    if window is None:
        return
    try:
        SEE_THROUGH.add(window)
    except TypeError:
        pass


def _is_remembered(window):
    try:
        return window in SEE_THROUGH
    except TypeError:
        return False


def _wants_see_through(window):
    if _is_remembered(window):
        return True
    with _LOCK:
        pending = _PENDING > 0
    if pending:
        _remember(window)
        return True
    return False


def create_window(*args, platform=sys.platform, **options):
    """Create a `pywebview` window, avoiding its Windows `transparent=True` activation path."""
    global _PENDING
    import webview

    if platform != "win32" or not options.get("transparent"):
        return webview.create_window(*args, **options)
    adjusted = {**options, "transparent": False, "background_color": "#000000"}
    with _LOCK:
        _PENDING += 1
    try:
        window = webview.create_window(*args, **adjusted)
    finally:
        with _LOCK:
            _PENDING -= 1
    _remember(window)
    return window


def _win32_apis():
    """Private Win32 bindings with 64-bit HWND signatures, leaving `ctypes.windll` untouched."""
    global _APIS
    if _APIS is not None:
        return _APIS
    from ctypes import wintypes

    class BlurBehind(ctypes.Structure):
        _fields_ = [
            ("dwFlags", wintypes.DWORD),
            ("fEnable", wintypes.BOOL),
            ("hRgnBlur", wintypes.HRGN),
            ("fTransitionOnMaximized", wintypes.BOOL),
        ]

    user32 = ctypes.WinDLL("user32")
    gdi32 = ctypes.WinDLL("gdi32")
    dwmapi = ctypes.WinDLL("dwmapi")

    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL

    gdi32.CreateRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRectRgn.restype = wintypes.HRGN
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL

    dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
    dwmapi.DwmEnableBlurBehindWindow.argtypes = [wintypes.HWND, ctypes.POINTER(BlurBehind)]
    dwmapi.DwmEnableBlurBehindWindow.restype = ctypes.c_long

    topmost = wintypes.HWND(-1)
    notopmost = wintypes.HWND(-2)

    def disable_backdrop(hwnd):
        value = ctypes.c_int(DWMSBT_NONE)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(value), ctypes.sizeof(value))

    def enable_alpha(hwnd):
        disable_backdrop(hwnd)
        region = gdi32.CreateRectRgn(0, 0, -1, -1)
        try:
            blur = BlurBehind(DWM_BB_ENABLE | DWM_BB_BLURREGION, 1, region, 0)
            dwmapi.DwmEnableBlurBehindWindow(hwnd, ctypes.byref(blur))
        finally:
            if region:
                gdi32.DeleteObject(region)

    _APIS = {
        "user32": user32,
        "topmost": topmost,
        "notopmost": notopmost,
        "disable_backdrop": disable_backdrop,
        "enable_alpha": enable_alpha,
    }
    return _APIS


def make_form(base, transparent_color, action, fix_point, apis):
    """Build a `BrowserForm` subclass that keeps per-pixel alpha, hidden state, and focus rules."""
    user32 = apis["user32"]
    topmost = apis["topmost"]
    notopmost = apis["notopmost"]
    disable_backdrop = apis["disable_backdrop"]
    enable_alpha = apis["enable_alpha"]

    class PanelForm(base):
        def _hwnd(self):
            return self.Handle.ToInt64()

        def _on_ui(self, step):
            if self.InvokeRequired:
                self.Invoke(action(step))
            else:
                step()

        @property
        def MinimumSize(self):
            return super().MinimumSize

        @MinimumSize.setter
        def MinimumSize(self, value):
            # Setting MinimumSize during construction activates the handle before WS_EX_NOACTIVATE is set.
            if self.pywebview_window.resizable:
                base.MinimumSize.__set__(self, value)

        @property
        def TopMost(self):
            return bool(user32.GetWindowLongW(self._hwnd(), GWL_EXSTYLE) & WS_EX_TOPMOST)

        @TopMost.setter
        def TopMost(self, value):
            def apply():
                after = topmost if value else notopmost
                user32.SetWindowPos(self._hwnd(), after, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

            self._on_ui(apply)

        def __init__(self, window, cache_dir):
            self._see_through = _wants_see_through(window)
            super().__init__(window, cache_dir)
            if self._see_through and getattr(self, "webview", None) is not None:
                self.webview.DefaultBackgroundColor = transparent_color
                enable_alpha(self._hwnd())

        def update_title_bar_theme(self):
            super().update_title_bar_theme()
            if getattr(self, "_see_through", False):
                disable_backdrop(self._hwnd())

        def Show(self):
            if self.pywebview_window.focus:
                super().Show()
                return
            user32.ShowWindow(self._hwnd(), SW_SHOWNOACTIVATE)
            self.shown.set()

        def on_shown(self, *args):
            if self.pywebview_window.focus:
                super().on_shown(*args)
            else:
                self.shown.set()

        def show(self):
            def reveal():
                self.Show()
                if self.pywebview_window.focus:
                    self.Activate()

            self._on_ui(reveal)

        def move(self, x, y):
            def apply():
                scale = self._scale
                user32.SetWindowPos(
                    self._hwnd(), 0, int(x * scale), int(y * scale), 0, 0,
                    SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
                )

            self._on_ui(apply)

        def resize(self, width, height, anchor):
            def apply():
                scale = self._scale
                phys_width = int(width * scale)
                phys_height = int(height * scale)
                x = self.Location.X
                y = self.Location.Y
                if anchor & fix_point.EAST:
                    x += self.Width - phys_width
                if anchor & fix_point.SOUTH:
                    y += self.Height - phys_height
                flags = SWP_NOZORDER | SWP_NOACTIVATE
                if not (anchor & (fix_point.EAST | fix_point.SOUTH)):
                    flags |= SWP_NOMOVE
                user32.SetWindowPos(self._hwnd(), 0, x, y, phys_width, phys_height, flags)

            self._on_ui(apply)

    return PanelForm


def start(platform=sys.platform):
    """Run `webview.start()`, installing `PanelForm` on Windows."""
    import webview

    if platform != "win32":
        webview.start()
        return
    from webview.platforms.winforms import BrowserView
    from webview.window import FixPoint
    from System import Action
    from System.Drawing import Color

    base = BrowserView.BrowserForm
    BrowserView.BrowserForm = make_form(base, Color.Transparent, Action, FixPoint, _win32_apis())
    try:
        webview.start()
    finally:
        BrowserView.BrowserForm = base
