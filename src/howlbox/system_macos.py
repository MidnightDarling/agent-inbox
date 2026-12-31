"""macOS desktop integration.

Selecting an exact conversation and reading which one a window shows need the
Accessibility API. Until that support exists, those functions report nothing,
and for Claude only whether it is in front at all and whether the pointer is in
a text box of its window.
"""
import getpass
import os
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys
import tempfile
import threading
import time

from first_place import first_place, same
from landing import PATIENCE, SAID
from sign_in import NotInstalled, OPTION, SwitchedOff

__all__ = [
    "client_data", "data_dir", "user", "preferred_languages",
    "app_files", "foreground", "open_uri", "open_in",
    "open_antigravity", "play_wave",
    "startup_command", "current_startup", "set_startup", "open_again", "open_already",
    "claude_foreground", "in_text_box", "last_used", "codex_foreground", "visible_questions",
    "hermes_data", "muse_cache", "duet_library", "small_picture", "leads_to",
]

LABEL = "io.github.midnightdarling.howlbox"
CLAUDE = "com.anthropic.claudefordesktop"
# What macOS says of a sign-in entry that the user has switched off in System Settings (SMAppServiceStatusRequiresApproval).
SWITCHED_OFF = 2
# Bundle name and identifier, in the app order of feeds.NAMES. Codex desktop
# ships as ChatGPT.app, so its name alone would also match the ordinary ChatGPT app.
APPS = (("ChatGPT", "com.openai.codex"), ("Antigravity", "com.google.antigravity"),
        ("Claude", CLAUDE), ("Hermes", None),
        ("Grok Bot", "com.anysphere.sand"), ("Muse", "com.meta.endo"),
        ("Claude Duet", "com.anthropic.aibo.macOS"), ("Cursor", "com.todesktop.230313mzl4w4u92"))


def client_data():
    """Where the desktop clients keep their per-user records."""
    return Path.home() / "Library/Application Support"


def data_dir():
    """Where this panel keeps its own history, settings and log."""
    return client_data() / "Howlbox"


def hermes_data():
    return Path.home() / ".hermes"


def muse_cache():
    """Where Muse's desktop app keeps what it shows before its servers have answered."""
    return Path.home() / "Library/Caches/com.meta.endo/HatchEmbedDurableCache"


def duet_library():
    """Where Claude Duet's desktop app keeps its settings and what was said."""
    return Path.home() / "Library/Group Containers/Q6L2SF6YDW.com.anthropic.aibo.macOS.v2/Library"


def small_picture(data, side):
    """A picture as a PNG whose longer side is `side` points, or None when it is none. A moving one stands still in it."""
    with tempfile.TemporaryDirectory() as folder:
        given, made = Path(folder) / "given", Path(folder) / "made.png"
        given.write_bytes(data)
        try:
            subprocess.run(["/usr/bin/sips", "-s", "format", "png", "-Z", str(side), str(given), "--out", str(made)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            return made.read_bytes()
        except (OSError, subprocess.TimeoutExpired):
            return None


def user():
    return getpass.getuser()


def preferred_languages():
    """The languages the user has put in order in System Settings, the first one first, by tags such as zh-Hans-CN."""
    try:
        import Foundation
        import objc
    except ImportError:
        return []  # As in claude_foreground.
    with objc.autorelease_pool():
        return [str(tag) for tag in Foundation.NSLocale.preferredLanguages()]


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


def open_in(app, uri):
    """Hand a link to one app, whoever else opens links of its kind. A web address would go to the browser otherwise."""
    name, identifier = APPS[app]
    if not _open("-b", identifier, uri):
        raise FileNotFoundError(name)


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
    # An entry made with other arguments goes on starting the panel while the switch shows off. Whoever changes these has to know the old ones too.
    # Use the persistent executable, never a bundle's temporary folder.
    if getattr(sys, "frozen", False):
        return [str(first_place(sys.executable)), OPTION]
    return [sys.executable, "-B", str(Path(__file__).resolve().parent.parent.parent / "panel" / "app.py"), OPTION]


def startup_command():
    return shlex.join(_startup_arguments())


def current_startup():
    """The command macOS runs at the next sign-in, or "" for none. An entry it passes over, because the user has switched it off, is none."""
    agent = _agent()
    try:
        arguments = _property_list(agent).get("ProgramArguments")
    except FileNotFoundError:
        return ""
    if not (isinstance(arguments, list) and arguments and all(isinstance(a, str) for a in arguments)):
        raise OSError("The sign-in entry is unreadable")
    return "" if _switched_off(agent) else shlex.join(arguments)


def _switched_off(agent):
    """Whether the user has switched an entry off in System Settings, under Login Items. Its file stays where it is then, and only macOS knows."""
    try:
        import Foundation
        import objc
    except ImportError:
        return False  # As in claude_foreground.
    with objc.autorelease_pool():
        # The framework is macOS's own, so PyObjC needs no library of its own for these two calls.
        Foundation.NSBundle.bundleWithPath_("/System/Library/Frameworks/ServiceManagement.framework").load()
        try:
            service = objc.lookUpClass("SMAppService")
        except objc.error:
            return False  # Before macOS 13 there is no such switch.
        return service.statusForLegacyURL_(Foundation.NSURL.fileURLWithPath_(str(agent))) == SWITCHED_OFF


def not_installed():
    """Whether the app lies on a disk image, or is a download that was never moved. Neither is there later.

    macOS runs a download from a passing place that cannot be written, also one in Applications that still bears the mark of a download.
    One without the mark runs from Downloads itself.
    """
    if not getattr(sys, "frozen", False):
        return False
    program = first_place(sys.executable)
    if program != Path(sys.executable):
        return not any(same(parent, folder) for parent in program.parents for folder in _app_folders())
    return any(same(parent, Path.home() / "Downloads") for parent in program.parents) or bool(os.statvfs(program).f_flag & os.ST_RDONLY)


def _entry():
    """What launchd is told: start the panel once, at sign-in. Put away, it stays away."""
    # Without a type launchd holds back the processor and the disk, and motion would stutter. Named as the app's, the entry stands
    # under its name in System Settings; from source there is no app to name.
    app = {"AssociatedBundleIdentifiers": LABEL} if getattr(sys, "frozen", False) else {}
    return {"Label": LABEL, "ProgramArguments": _startup_arguments(), "RunAtLoad": True, "ProcessType": "Interactive", **app}


def set_startup(enabled):
    """launchd reads the entry at the next sign-in. A running panel is left alone."""
    agent = _agent()
    if not enabled:
        agent.unlink(missing_ok=True)
        return
    if not_installed():
        raise NotInstalled("The app will not be there at the next sign-in")
    agent.parent.mkdir(parents=True, exist_ok=True)
    draft = agent.with_suffix(".tmp")
    try:
        draft.write_bytes(plistlib.dumps(_entry()))
        draft.chmod(0o644)  # launchd ignores entries that group or others can write.
        draft.replace(agent)
    except OSError:
        draft.unlink(missing_ok=True)
        raise
    if _switched_off(agent):
        # The entry stays: without it there would be nothing in System Settings that the user could allow again.
        raise SwitchedOff("The entry is switched off in System Settings")


def open_again(allowed):
    """Whether macOS may open the panel at the next sign-in because it was open when the user signed out. Answers whether macOS could be told.

    What is started at sign-in anyway has to say no, or it comes twice (NSApplication.h). macOS counts, so a no is said once and taken back once.
    """
    try:
        import AppKit
    except ImportError:
        return False
    app = AppKit.NSApp()
    if app is None:
        return False
    (app.enableRelaunchOnLogin if allowed else app.disableRelaunchOnLogin)()
    return True


def open_already():
    """Whether the app is open in another process.

    launchd runs an entry when it loads it: at sign-in, but also when the user allows it again in System Settings.
    """
    try:
        import AppKit
    except ImportError:
        return False
    apps = AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(LABEL)
    return any(app.processIdentifier() != os.getpid() for app in apps)


# How far up from the lower edge of a window its text box is looked for, in points. Claude's reaches from 40 to 84 with one
# line in it, and grows upward with each more.
FOOT = 130


def _windows():
    """The windows on screen, from the front to the back: whose each is, on which layer it lies and where.

    What a window is called the system tells only to a program that was given leave to record the screen, and what is in it
    is not asked for.
    """
    import AppKit
    import objc

    found = {}
    objc.loadBundleFunctions(AppKit.NSBundle.bundleWithIdentifier_("com.apple.CoreGraphics"), found,
                             [("CGWindowListCopyWindowInfo", b"@II", "", {"retval": {"already_cfretained": True}})])
    # Those on screen (1), without the desktop and its icons (16).
    return found["CGWindowListCopyWindowInfo"](1 | 16, 0)


def _shape(cursor):
    """How large a shape of the pointer is, and the spot in it that points."""
    size, spot = cursor.image().size(), cursor.hotSpot()
    return size.width, size.height, spot.x, spot.y


def _over_text(cursors):
    """Whether the pointer has the shape it has over text, in whatever size the user has set."""
    ask = getattr(cursors, "currentSystemCursor", None)  # Apple no longer recommends it: a later macOS may do without.
    now, text = ask and ask(), cursors.IBeamCursor()
    if not now or not text:
        return False
    grown = [one / other for one, other in zip(_shape(now), _shape(text))]
    return max(grown) <= 1.03 * min(grown)


def in_text_box(process):
    """Whether the pointer lies in the text box at the foot of a window of this process, where a message is written.

    macOS tells every program where the pointer is, which shape it has and where the windows lie.
    """
    try:
        import AppKit
        import objc
    except ImportError:
        return False  # As in claude_foreground.
    with objc.autorelease_pool():
        screens = AppKit.NSScreen.screens()
        if not screens or not _over_text(AppKit.NSCursor):
            return False
        # The pointer's place counts from the lower left of the first screen, that of a window from its upper left.
        screen, where = screens[0].frame().size, AppKit.NSEvent.mouseLocation()
        across, down = where.x, screen.height - where.y
        for window in _windows():
            box = window["kCGWindowBounds"]
            left, top, wide, high = box["X"], box["Y"], box["Width"], box["Height"]
            if not (left <= across < left + wide and top <= down < top + high):
                continue
            if window["kCGWindowLayer"] and wide >= screen.width and high >= screen.height:
                continue  # A sheet over the whole screen, such as the Dock's, lets the pointer through.
            return window["kCGWindowOwnerPID"] == process and top + high - down <= FOOT
        return False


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
