"""macOS desktop integration.

Selecting an exact conversation and reading which one a window shows need the
Accessibility API. Until that support exists, those functions report nothing,
and for Claude only whether it is in front at all.
"""
import getpass
import os
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys
import tempfile
import time

__all__ = [
    "client_data", "data_dir", "user",
    "app_files", "foreground", "open_uri",
    "open_antigravity", "play_wave",
    "startup_command", "current_startup", "set_startup",
    "claude_foreground", "last_used", "codex_foreground", "visible_questions",
    "hermes_data",
]

LABEL = "io.github.midnightdarling.howlbox"
CLAUDE = "com.anthropic.claudefordesktop"
# Bundle name and identifier, in the app order of feeds.NAMES. Codex desktop
# ships as ChatGPT.app, so its name alone would also match the ordinary ChatGPT app.
APPS = (("ChatGPT", "com.openai.codex"), ("Antigravity", "com.google.antigravity"),
        ("Claude", CLAUDE), ("Hermes", None),
        ("Grok Bot", "com.anysphere.sand"))


def client_data():
    """Where the desktop clients keep their per-user records."""
    return Path.home() / "Library/Application Support"


def data_dir():
    """Where this panel keeps its own history, settings and log."""
    return client_data() / "Howlbox"


def hermes_data():
    return Path.home() / ".hermes"


def user():
    return getpass.getuser()


def _property_list(path):
    """A property list file as a dictionary. Anything else is an OSError."""
    data = path.read_bytes()
    try:
        content = plistlib.loads(data)
    except Exception as error:
        # plistlib raises unrelated types for damaged files, such as ExpatError.
        raise OSError(path.name + " is not a property list") from error
    if not isinstance(content, dict):
        raise OSError(path.name + " is not a dictionary")
    return content


def _app_folders():
    return [Path("/Applications"), Path.home() / "Applications"]


def _bundle(app):
    name, identifier = APPS[app]
    for folder in _app_folders():
        bundle = folder / (name + ".app")
        try:
            info = _property_list(bundle / "Contents/Info.plist")
        except OSError:
            continue  # Not installed here, or damaged. Neither may stop the panel.
        if identifier is None or info.get("CFBundleIdentifier") == identifier:
            return bundle
    return None


def app_files():
    """One app bundle per app, or None."""
    return [_bundle(app) for app in range(len(APPS))]


def _open(*arguments):
    try:
        return subprocess.run(["/usr/bin/open", *arguments], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def foreground(app):
    """Bring the app forward, or start it."""
    name, identifier = APPS[app]
    if not (_open("-b", identifier) if identifier else _open("-a", name)):
        raise FileNotFoundError(name)


def open_uri(uri):
    if not _open(uri):
        raise OSError("No app opened " + uri.split(":", 1)[0] + " links")


def open_antigravity(conversation):
    return False


def play_wave(data):
    # The caller plays one sound at a time, so wait for this one to finish.
    handle, name = tempfile.mkstemp(suffix=".wav")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        try:
            result = subprocess.run(["/usr/bin/afplay", name], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=10)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("Playback did not finish") from error
        if result.returncode:
            raise RuntimeError("Playback failed")
    finally:
        os.unlink(name)


def _agent():
    return Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")


def _startup_arguments():
    # Use the persistent executable, never a bundle's temporary folder.
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, "-B", str(Path(__file__).resolve().parent.parent.parent / "panel" / "app.py")]


def startup_command():
    return shlex.join(_startup_arguments())


def current_startup():
    try:
        arguments = _property_list(_agent()).get("ProgramArguments")
    except FileNotFoundError:
        return ""
    if isinstance(arguments, list) and arguments and all(isinstance(a, str) for a in arguments):
        return shlex.join(arguments)
    raise OSError("The sign-in entry is unreadable")


def set_startup(enabled):
    """launchd reads the entry at the next sign-in. A running panel is left alone."""
    agent = _agent()
    if not enabled:
        agent.unlink(missing_ok=True)
        return
    agent.parent.mkdir(parents=True, exist_ok=True)
    draft = agent.with_suffix(".tmp")
    try:
        draft.write_bytes(plistlib.dumps({
            "Label": LABEL, "ProgramArguments": _startup_arguments(), "RunAtLoad": True}))
        draft.chmod(0o644)  # launchd ignores entries that group or others can write.
        draft.replace(agent)
    except OSError:
        draft.unlink(missing_ok=True)
        raise


def last_used():
    """When somebody last used the keyboard, the mouse or the trackpad. What was typed or clicked is not told."""
    import ctypes

    graphics = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    since = graphics.CGEventSourceSecondsSinceLastEventType
    since.restype, since.argtypes = ctypes.c_double, (ctypes.c_int32, ctypes.c_uint32)
    # The devices themselves (1), and any kind of event (all bits set).
    return time.time() - since(1, 0xFFFFFFFF)


def claude_foreground():
    """Claude's process and None in place of a title when Claude is in front, else None.

    The title of its window, and with it the conversation, the system tells only to a program that was given leave to
    control the computer. This one does not ask for that leave.
    """
    try:
        import AppKit
        import objc
    except ImportError:
        return None  # The readers also run without the window library, as in their tests.
    with objc.autorelease_pool():
        front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        if front is None or front.bundleIdentifier() != CLAUDE:
            return None
        return front.processIdentifier(), None


def codex_foreground():
    return None


def visible_questions(window, candidates):
    return set()
