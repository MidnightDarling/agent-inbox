"""Windows desktop integration. Its libraries load on first use, so tests can import this anywhere."""
import base64
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys

from landing import leads_to
from sign_in import TooLong

__all__ = [
    "client_data", "data_dir", "user", "preferred_languages",
    "app_files", "foreground", "open_uri", "open_in",
    "open_antigravity", "play_wave",
    "startup_command", "current_startup", "set_startup", "open_again", "open_already",
    "claude_foreground", "in_text_box", "last_used", "codex_foreground", "visible_questions",
    "hermes_data", "muse_cache", "duet_library", "small_picture", "leads_to",
]

START_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
START_NAME = "Howlbox"
# Where Windows notes, under the same name, that the user has switched an entry off in Task Manager or in its settings. The entry itself stays.
NOTED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
# A command under START_KEY has at most 260 characters, and the sign that ends it counts.
LONGEST = 259
# Both follow the app order in feeds.NAMES.
PROCESSES = ("chatgpt.exe", "antigravity.exe", "claude.exe")
AUMIDS = ("OpenAI.Codex_2p2nqsd0c76g0!App", None, "Claude_pzs8sxrjxfjjc!Claude")
HELPERS = Path(__file__).resolve().parent
# How GetUserPreferredUILanguages is asked for names such as zh-CN (MUI_LANGUAGE_NAME), and room for more of them than anybody has.
BY_NAME, ROOM = 8, 1024


def client_data():
    """Where the desktop clients keep their per-user records."""
    return Path(os.environ["APPDATA"])


def data_dir():
    """Where this panel keeps its own history, settings and log."""
    return _local() / "Howlbox"


def hermes_data():
    return Path(os.environ.get("LOCALAPPDATA", Path.home()/"AppData/Local")) / "hermes"


def muse_cache():
    """Where Muse keeps its chat here is not known yet, so it is not offered."""
    return None


def duet_library():
    """Duet has no desktop app here that is known, so it is not offered."""
    return None


def small_picture(data, side):
    return None


def user():
    return os.environ["USERNAME"]


def preferred_languages():
    """The languages Windows shows itself in for this user, the first one first, by names such as zh-CN."""
    import ctypes
    count, size, names = ctypes.c_ulong(), ctypes.c_ulong(ROOM), ctypes.create_unicode_buffer(ROOM)
    told = ctypes.windll.kernel32.GetUserPreferredUILanguages(BY_NAME, ctypes.byref(count), names, ctypes.byref(size))
    return [name for name in names[:].split("\0") if name] if told else []


def _local():
    return Path(os.environ["LOCALAPPDATA"])


def _powershell():
    return Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"


def _antigravity():
    return _local() / "Programs/antigravity/Antigravity.exe"


def _grok():
    """The executable that Grok Bot registered for its own links."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\grokbot\shell\open\command") as key:
            command = winreg.QueryValueEx(key, "")[0]
    except OSError:
        return None
    path = command[1:].split('"')[0] if command.startswith('"') else command.split(" %")[0]
    return Path(path) if _on_this_computer(path) and Path(path).is_file() else None


def _on_this_computer(path):
    """Whether a path leads to a local drive. Looking for a file on the network could stall the panel."""
    import win32con
    import win32file
    path = PureWindowsPath(path)
    return bool(path.is_absolute() and re.fullmatch("[A-Za-z]:", path.drive)
                and win32file.GetDriveType(path.drive + "\\") in (win32con.DRIVE_FIXED, win32con.DRIVE_REMOVABLE))


def app_files():
    """One executable per app, or None."""
    import psutil
    files = [None, _antigravity(), None, None, _grok(), None, None, _local() / "Programs/cursor/Cursor.exe"]
    for p in psutil.process_iter(["exe", "name"]):
        path = p.info["exe"] or ""
        if "windowsapps" not in path.lower():
            continue
        if "openai.codex_" in path.lower() and path.lower().endswith("chatgpt.exe"):
            files[0] = Path(path)
        if "nousresearchinc.hermesagent_" in path.lower() and path.lower().endswith("hermes agent.exe"):
            files[3] = Path(path)
        if "claude_" in path.lower() and path.lower().endswith("claude.exe"):
            files[2] = Path(path)
    # Keep the entry available even if the Store app hasn't started yet.
    if any(files[i] is None for i in (0, 2, 3)):
        _packaged(files)
    return files


def _packaged(files):
    """Fill missing Store apps from the per-user package list."""
    import winreg
    packages = {0: ("OpenAI.Codex_", "ChatGPT.exe"), 2: ("Claude_", "Claude.exe"),
                3: ("NousResearchInc.HermesAgent_", "Hermes Agent.exe")}
    key = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as root:
            for n in range(winreg.QueryInfoKey(root)[0]):
                name = winreg.EnumKey(root, n)
                for i, (prefix, exe) in packages.items():
                    if files[i] is not None or not name.startswith(prefix):
                        continue
                    try:
                        with winreg.OpenKey(root, name) as package:
                            path = Path(winreg.QueryValueEx(package, "PackageRootFolder")[0]) / "app" / exe
                            if path.is_file():
                                files[i] = path
                    except OSError:
                        continue
    except OSError:
        pass


def foreground(app):
    """Bring the app's largest window forward, or start the app."""
    import psutil
    import win32gui
    import win32process
    if app == 3:
        os.startfile(r"shell:AppsFolder\NousResearchInc.HermesAgent_sznbd6dv1j3v4!HermesBundled")
        return
    if app == 4:
        os.startfile("grokbot://app/v1/open")
        return
    if app == 7:
        os.startfile("cursor://")
        return
    if app in (5, 6):
        raise FileNotFoundError(("Muse", "Claude Duet")[app - 5])
    antigravity = _antigravity()
    found = []

    def enum(h, unused):
        if not win32gui.IsWindowVisible(h) or not win32gui.GetWindowText(h):
            return True
        try:
            p = psutil.Process(win32process.GetWindowThreadProcessId(h)[1])
            if p.name().lower() == PROCESSES[app]:
                if app == 1 and Path(p.exe()) != antigravity:
                    return True
                x, y, r, b = win32gui.GetWindowRect(h)
                found.append(((r-x)*(b-y), h))
        except (psutil.Error, OSError):
            pass
        return True

    win32gui.EnumWindows(enum, None)
    if found:
        h = max(found)[1]
        if win32gui.IsIconic(h):
            win32gui.ShowWindow(h, 9)
        try:
            win32gui.SetForegroundWindow(h)
        except Exception:
            win32gui.FlashWindow(h, True)
    elif app == 1:
        os.startfile(str(antigravity))
    else:
        os.startfile("shell:AppsFolder\\" + AUMIDS[app])


def open_uri(uri):
    os.startfile(uri)


def open_in(app, uri):
    """Only Claude Duet is handed a link this way, and it is not known here."""
    raise FileNotFoundError(uri.split(":", 1)[0])


def open_antigravity(conversation):
    result = subprocess.run([str(_powershell()), "-NoProfile", "-NonInteractive", "-File",
                             str(HELPERS / "antigravity.ps1"), "-Id", conversation], timeout=10,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    return result.returncode == 0


def play_wave(data):
    import winsound
    winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)


def startup_command():
    # Use the persistent executable, never the one-file bundle's temp folder.
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" -B "{Path(__file__).resolve().parent.parent.parent / "panel" / "app.py"}"'


def _registered(path):
    """What stands under our name in a key of the current user, or None."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return winreg.QueryValueEx(key, START_NAME)[0]
    except FileNotFoundError:
        return None


def _take_away(path):
    """Take what stands under our name out of a key of the current user."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, START_NAME)
    except FileNotFoundError:
        pass


def current_startup():
    """The command Windows runs at the next sign-in, or "" for none. An entry it passes over, because the user has switched it off, is none."""
    note = _registered(NOTED_KEY)
    # An odd first byte says that it is off. After it stands since when.
    off = isinstance(note, bytes) and note != b"" and note[0] % 2 == 1
    return "" if off else _registered(START_KEY) or ""


def set_startup(enabled):
    import winreg
    if not enabled:
        _take_away(START_KEY)
        _take_away(NOTED_KEY)
        return
    command = startup_command()
    if len(command) > LONGEST:
        raise TooLong("The command is longer than Windows takes")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, START_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, START_NAME, 0, winreg.REG_SZ, command)
    # An earlier no would outweigh this yes. It goes last: without it, an entry that could not be written anew would start an older copy.
    _take_away(NOTED_KEY)


def open_again(allowed):
    """Windows opens again only what has asked for it, and the panel does not."""
    return True


def open_already():
    """Not asked here: Windows runs the entry at sign-in and at no other time."""
    return False


def claude_foreground():
    """Get the exact desktop conversation caption, never a terminal title."""
    import psutil
    import win32gui
    import win32process
    try:
        window = win32gui.GetForegroundWindow()
        if not window or win32gui.IsIconic(window) or not win32gui.IsWindowVisible(window):
            return None
        pid = win32process.GetWindowThreadProcessId(window)[1]
        exe = psutil.Process(pid).exe().lower()
        if "\\windowsapps\\claude_" not in exe or not exe.endswith("\\app\\claude.exe"):
            return None
        caption = win32gui.GetWindowText(window)
        suffix = " — Claude"
        if caption.endswith(suffix) and win32gui.GetForegroundWindow() == window:
            return window, caption.removesuffix(suffix)
    except (OSError, psutil.Error, win32gui.error):
        pass
    return None


def in_text_box(process):
    """Not asked here: the title in front already says which conversation it is."""
    return False


def last_used():
    """Nor is this."""
    return None


def codex_foreground():
    import psutil
    import win32gui
    import win32process
    try:
        window = win32gui.GetForegroundWindow()
        if window:
            pid = win32process.GetWindowThreadProcessId(window)[1]
            exe = psutil.Process(pid).exe().lower()
            if "\\windowsapps\\openai.codex_" in exe and exe.endswith("\\app\\chatgpt.exe"):
                return window
    except (OSError, psutil.Error, win32gui.error):
        pass
    return None


def visible_questions(window, candidates):
    """Check exact visible labels in the foreground client, without clicking."""
    helper = Path(__file__).with_name("question_view.ps1")
    payload = base64.b64encode(json.dumps(list(candidates.values())).encode())
    try:
        result = subprocess.run([str(_powershell()), "-NoProfile", "-NonInteractive", "-File",
                                 str(helper), "-Window", str(window)],
                                input=payload+b"\n", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=3, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode == 0 and codex_foreground() == window:
            matches = set(result.stdout.split())
            return {key for i, key in enumerate(candidates) if str(i).encode() in matches}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return set()
