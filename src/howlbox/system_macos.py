"""macOS desktop integration. AppKit loads on first use, so tests can import this anywhere.

Selecting an exact conversation and noticing which one is in front need the
Accessibility API. Until that support exists, those functions report nothing.
"""
import getpass
import logging
import os
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys
import tempfile
import threading

from landing import PATIENCE, SAID

__all__ = [
    "client_data", "data_dir", "user", "ui_font", "app_started", "panel_shown",
    "app_files", "foreground", "open_uri",
    "select_conversation", "open_antigravity", "maintain_topmost", "play_wave",
    "startup_command", "current_startup", "set_startup",
    "claude_foreground", "codex_foreground", "visible_questions",
    "extract_icon", "hermes_window_icon", "hermes_taskbar_icon", "hermes_data", "leads_to",
]

LABEL = "io.github.dunsberg.agent-inbox"
# Bundle name and identifier, in the app order of feeds.NAMES. Codex desktop
# ships as ChatGPT.app, so its name alone would also match the ordinary ChatGPT app.
APPS = (("ChatGPT", "com.openai.codex"), ("Antigravity", "com.google.antigravity"),
        ("Claude", "com.anthropic.claudefordesktop"), ("ZCode", None),
        ("Kimi", "com.moonshot.kimichat"), ("Hermes", None),
        ("Grok Bot", "com.anysphere.sand"))


def client_data():
    """Where the desktop clients keep their per-user records."""
    return Path.home() / "Library/Application Support"


def data_dir():
    """Where this panel keeps its own history, settings and log."""
    return client_data() / "AgentInbox"


def hermes_data():
    return Path.home() / ".hermes"


def user():
    return getpass.getuser()


def ui_font():
    from PySide6.QtGui import QFontDatabase
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()


def _cocoa():
    # Under any other Qt platform plugin, a window id is not an NSView pointer.
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.platformName() == "cocoa"


def app_started():
    """Stay out of the Dock. The menu bar icon represents the panel."""
    if not _cocoa():
        return
    import AppKit
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(
        AppKit.NSApplicationActivationPolicyAccessory)


def panel_shown(window, pinned):
    """Pinned, follow the user to every Space and stay visible beside full-screen apps."""
    if not _cocoa():
        return
    import ctypes
    import AppKit
    import objc
    native = objc.objc_object(c_void_p=ctypes.c_void_p(window)).window()
    if native is None:
        return
    everywhere = (AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces |
                  AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)
    behavior = native.collectionBehavior()
    try:
        if pinned:
            # Qt asks a window that stays on top to move to the active Space,
            # which AppKit refuses together with joining every Space.
            behavior &= ~AppKit.NSWindowCollectionBehaviorMoveToActiveSpace
            native.setCollectionBehavior_(behavior | everywhere)
        else:
            # Qt keeps a tool window floating after its stay-on-top flag is cleared.
            native.setCollectionBehavior_(behavior & ~everywhere)
            native.setLevel_(AppKit.NSNormalWindowLevel)
    except objc.error as error:
        # The panel still works on its current Space.
        logging.warning("Window placement: %s", error)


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
    """One app bundle per app, or None. The panel takes its icons from them."""
    return [_bundle(app) for app in range(len(APPS))]


def extract_icon(executable):
    # The panel then asks the system for the bundle's icon instead.
    raise OSError("Icons are not read out of app bundles")


def hermes_window_icon(path):
    return None  # A custom Hermes window icon is a Windows taskbar feature.


def hermes_taskbar_icon(window, path, restore=False):
    pass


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


def select_conversation(app, title):
    return False


def leads_to(address):
    """Where an address on the web leads, as `landing.leads_to` answers it, asked through the system's own networking.

    That one goes through the proxy the user has set for the system and trusts what the system trusts. Python brings
    no list of whom to trust into the packaged app, so there it could not ask at all.
    """
    import Foundation
    import objc

    ended, told = threading.Event(), []

    def answered(_, response, error):
        told.append((response, error))
        ended.set()

    with objc.autorelease_pool():
        # A session that keeps nothing: no cookie, no copy of an answer, and nothing on the disk.
        setup = Foundation.NSURLSessionConfiguration.ephemeralSessionConfiguration()
        setup.setHTTPAdditionalHeaders_(SAID)
        setup.setHTTPShouldSetCookies_(False)
        setup.setURLCache_(None)
        setup.setTimeoutIntervalForRequest_(PATIENCE)
        request = Foundation.NSMutableURLRequest.requestWithURL_(Foundation.NSURL.URLWithString_(address))
        request.setHTTPMethod_("HEAD")
        session = Foundation.NSURLSession.sessionWithConfiguration_(setup)
        try:
            session.dataTaskWithRequest_completionHandler_(request, answered).resume()
            # An address may lead on to another: together they get no longer than twice the time of one.
            if not ended.wait(2 * PATIENCE):
                raise TimeoutError("no answer in time")
            response, error = told[0]
            if error is not None:
                raise OSError("no answer")
            return str(response.URL().absoluteString())
        finally:
            session.invalidateAndCancel()


def open_antigravity(conversation):
    return False


def maintain_topmost(window):
    pass  # panel_shown already keeps a pinned panel above other windows on every Space.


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
    return [sys.executable, "-B", str(Path(__file__).resolve().parent.parent.parent / "legacy" / "inbox.pyw")]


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


def claude_foreground():
    return None


def codex_foreground():
    return None


def visible_questions(window, candidates):
    return set()
