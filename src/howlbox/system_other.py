"""Placeholder for systems without desktop integration yet.

The panel and its tests load, replies from clients that keep records in the
home folder still arrive, and nothing here opens, selects or plays anything.
"""
import getpass
from pathlib import Path

__all__ = [
    "client_data", "data_dir", "user",
    "app_files", "foreground", "open_uri",
    "select_conversation", "open_antigravity", "play_wave",
    "startup_command", "current_startup", "set_startup",
    "claude_foreground", "codex_foreground", "visible_questions",
    "hermes_data",
]


def client_data():
    return Path.home() / ".config"


def data_dir():
    return Path.home() / ".local/share/AgentInbox"


def hermes_data():
    return Path.home() / ".hermes"


def user():
    return getpass.getuser()


def app_files():
    # One entry per app, in the order of feeds.NAMES.
    return [None] * 7


def foreground(app):
    raise FileNotFoundError()


def open_uri(uri):
    raise OSError("No handler for " + uri.split(":", 1)[0] + " links on this system")


def select_conversation(app, title):
    return False


def open_antigravity(conversation):
    return False


def play_wave(data):
    pass


def startup_command():
    return ""


def current_startup():
    raise OSError("Starting at sign-in is not available on this system")


def set_startup(enabled):
    raise OSError("Starting at sign-in is not available on this system")


def claude_foreground():
    return None


def codex_foreground():
    return None


def visible_questions(window, candidates):
    return set()
