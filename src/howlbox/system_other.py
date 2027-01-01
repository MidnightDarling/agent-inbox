"""Placeholder for systems without desktop integration yet.

The panel and its tests load, replies from clients that keep records in the
home folder still arrive, and nothing here opens, selects or plays anything.
"""
import getpass
from pathlib import Path

from landing import leads_to

__all__ = [
    "client_data", "data_dir", "user", "preferred_languages",
    "app_files", "foreground", "open_uri", "open_in",
    "open_antigravity", "play_wave",
    "startup_command", "current_startup", "set_startup", "open_again", "open_already",
    "claude_foreground", "in_text_box", "last_used", "codex_foreground", "visible_questions",
    "hermes_data", "muse_cache", "duet_library", "small_picture", "leads_to",
]


def client_data():
    return Path.home() / ".config"


def data_dir():
    return Path.home() / ".local/share/Howlbox"


def hermes_data():
    return Path.home() / ".hermes"


def muse_cache():
    """Where Muse keeps its chat here is not known yet, so it is not offered."""
    return None


def duet_library():
    """Duet has no desktop app here that is known, so it is not offered."""
    return None


def small_picture(data, side):
    return None


def user():
    return getpass.getuser()


def preferred_languages():
    """Not asked here, so the panel speaks English until the user chooses."""
    return []


def app_files():
    # One entry per app, in the order of feeds.NAMES.
    return [None] * 8


def foreground(app):
    raise FileNotFoundError()


def open_uri(uri):
    raise OSError("No handler for " + uri.split(":", 1)[0] + " links on this system")


def open_in(app, uri):
    """Only Claude Duet is handed a link this way, and it is not known here."""
    raise FileNotFoundError(uri.split(":", 1)[0])


def open_antigravity(conversation):
    return False


def play_wave(data):
    pass


def startup_command():
    """There is none: the panel then offers no switch for it."""
    return ""


def current_startup():
    raise OSError("Starting at sign-in is not available on this system")


def set_startup(enabled):
    raise OSError("Starting at sign-in is not available on this system")


def open_again(allowed):
    return False


def open_already():
    return False


def claude_foreground():
    return None


def in_text_box(process):
    return False


def last_used():
    return None


def codex_foreground():
    return None


def visible_questions(window, candidates):
    return set()
