"""The panel's settings: reading them, giving them to the page, and taking them back from it.

The page is not trusted: every value it sends is checked, and one that makes no sense is left out.
"""
import json
import logging

import alerts
import duet
import feeds
import languages
import muse

# The panel's name for each app, in the order of feeds.NAMES.
IDS = ("gpt", "ag", "claude", "hermes", "grok", "muse", "duet", "build")
# The order a person sees the apps in, on the first run and in the panel: the everyday three, then Grok, Hermes and Muse.
# Duet is Claude as well, so it stands beside Claude Code.
SHOWN = ("claude", "duet", "gpt", "ag", "grok", "build", "hermes", "muse")
MOTIONS = ("calm", "rich")
# How many days back the conversations of a chosen app are shown; None is for as long as there are any.
RECENT = {"1d": 1, "3d": 3, "7d": 7, "30d": 30, "all": None}
USUAL = "7d"
# How far the panel can be seen through at most, in percent: beyond that it would no longer be black over a bright page.
CLEAREST = 10
# For how many days a read reply is held at least, so that the user can look further back than now. With all of them
# wanted, none is dropped.
HELD = max(days for days in RECENT.values() if days)


# An app that stands under the name of another wherever the user sees them: in one tab, on one leave, with one sound. Then
# what the two are called together, and what it is called beside the other.
WITHIN = {"duet": "claude", "build": "grok"}
FAMILY = {"claude": "Claude", "grok": "Grok"}
LABEL = {"duet": "Duet", "grok": "Grok Bot", "build": "Grok Build"}


def shown_here():
    """The apps of SHOWN that can be read on this system. Where Muse and Duet keep what was said is known only for macOS."""
    absent = {name for name, place in (("muse", muse.CACHE), ("duet", duet.LIBRARY)) if place is None}
    return tuple(name for name in SHOWN if name not in absent)


def kin(name):
    """The apps on this system that stand under one name with this one, itself among them."""
    home = WITHIN.get(name, name)
    return tuple(other for other in shown_here() if WITHIN.get(other, other) == home)


def absent():
    """The apps that are shown where they are not, and then cannot be connected."""
    return set() if duet.here() else {"duet"}


def listed():
    """Those apps as the page is told of them: each with its name, and which of them stand under one."""
    missing = absent()
    return [{"id": name, "name": feeds.NAMES[IDS.index(name)], **({"within": WITHIN[name]} if name in WITHIN else {}),
             **({"label": LABEL[name]} if name in LABEL else {}),
             **({"family": FAMILY[name]} if name in FAMILY else {}), **({"missing": True} if name in missing else {})} for name in shown_here()]


def load(path):
    try:
        data = json.loads(path.read_text("utf8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        logging.warning("Settings in %s could not be read: %s", path.name, type(error).__name__)
        return {}
    return data if isinstance(data, dict) else {}


def connected(prefs):
    """Whether each app, in the order of IDS, is connected. With no saved choice, none is."""
    visible = prefs.get("visible")
    return [isinstance(visible, list) and name in visible for name in feeds.NAMES]


def allowed(prefs):
    """Whether each app, in the order of IDS, may ask its vendor for usage. None may until the user says so."""
    names = prefs.get("usage_allowed")
    return [isinstance(names, list) and name in names for name in feeds.NAMES]


def allowing(prefs, app):
    """`prefs` with one more app, given by its place in feeds.NAMES, allowed to ask its vendor for usage."""
    names = [name for name, on in zip(feeds.NAMES, allowed(prefs)) if on]
    return {**prefs, "usage_allowed": [*names, feeds.NAMES[app]] if feeds.NAMES[app] not in names else names}


def forbidding(prefs, app):
    """`prefs` with one app, given by its place in feeds.NAMES, no longer allowed to ask its vendor for usage. It stays connected."""
    return {**prefs, "usage_allowed": [name for name, on in zip(feeds.NAMES, allowed(prefs)) if on and name != feeds.NAMES[app]]}


def choosing(prefs, app, on, asking):
    """`prefs` with one app, given by its place in feeds.NAMES, connected or not, and with or without leave to ask its vendor.

    Every other app and every other setting stays as `prefs` has it. Leave to ask is only ever kept with a connection.
    """
    mine = feeds.NAMES[app]
    visible = [name for name, there in zip(feeds.NAMES, connected(prefs)) if (on if name == mine else there)]
    leave = [name for name, may in zip(feeds.NAMES, allowed(prefs)) if (on and asking if name == mine else may and name in visible)]
    return {**prefs, "visible": visible, "usage_allowed": leave}


def written(path):
    """What the settings' file holds, as it is written, or None where there is no file.

    A file that is there and cannot be read is an error here and never counts as empty: nothing may be written
    over settings that were not read.
    """
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def parsed(text):
    """The settings in what a file holds. A file that holds none, such as one that is only half written, is a ValueError."""
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("not a set of settings")
    return data


def settings_in(text):
    """The settings in what a file holds. Where it holds none they are empty, as they are when the panel starts on such a file."""
    try:
        return parsed(text)
    except ValueError:
        return {}


def is_clear(value):
    """Whether this says how far the panel can be seen through, in percent."""
    return type(value) is int and 0 <= value <= CLEAREST


def page_settings(prefs):
    """Saved settings in the shape the page uses."""
    sound, tones, volume = alerts.read_options(prefs)
    return {
        "language": languages.language(prefs.get("language")),
        "motion": prefs["motion"] if isinstance(prefs.get("motion"), str) and prefs["motion"] in MOTIONS else MOTIONS[0],
        "recent": prefs["recent"] if isinstance(prefs.get("recent"), str) and prefs["recent"] in RECENT else USUAL,
        "sync": prefs.get("sync_reads", True) is not False,
        # What was read has its lines in the inbox until the user hides it.
        "hideRead": prefs.get("hide_read") is True,
        # Where that is hidden, a question without an answer stays all the same until the user wants it to go as well.
        "keepAsked": prefs.get("keep_asked", True) is not False,
        "wake": prefs.get("wake", True) is not False,
        # The figure on the panel's top edge stands there until the user sends it away.
        "perch": prefs.get("perch", True) is not False,
        # Solid until the user lets something through.
        "clear": prefs["clear"] if is_clear(prefs.get("clear")) else 0,
        # Looking for a newer version is on until the user switches it off (panel_update.py).
        "updates": prefs.get("updates", True) is not False,
        "sound": sound,
        "volume": volume,
        "tones": dict(zip(IDS, tones)),
        "hidden": {name: not on for name, on in zip(IDS, connected(prefs))},
    }


def shown(prefs):
    """What of the settings the page shows. When it changes, whoever changed it, the page is handed a new snapshot."""
    return page_settings(prefs), allowed(prefs), prefs.get("skipped")


def _tones(saved, given):
    """The tone of each app after the page sent `given`, which names only the apps whose tone was changed.

    None gives an app its own sound back: that is how "reset sounds" arrives. A tone that makes no sense leaves
    the saved one.
    """
    own = dict(zip(IDS, alerts.DEFAULT_TONES))

    def tone(name):
        if name in given and given[name] is None:
            return own[name]
        return given[name] if isinstance(given.get(name), str) and given[name] in alerts.TONE_NAMES else saved[name]
    return {name: tone(name) for name in saved}


def merged(prefs, settings):
    """`prefs` with what the page changed taken over. What `settings` does not name stays as it is.

    The page is not trusted: a value that makes no sense is left out.
    """
    if not isinstance(settings, dict):
        raise ValueError("not a set of settings")
    now = page_settings(prefs)
    language, motion, volume = settings.get("language"), settings.get("motion"), settings.get("volume")
    tones, hidden = settings.get("tones"), settings.get("hidden")
    # Only a language the user chose is kept. Until then the panel goes by the system's, whatever else is changed.
    chosen = {"language": language} if isinstance(language, str) and language in languages.LANGUAGES else {}
    if isinstance(motion, str) and motion in MOTIONS:
        now["motion"] = motion
    if isinstance(settings.get("recent"), str) and settings["recent"] in RECENT:
        now["recent"] = settings["recent"]
    for name in ("sync", "hideRead", "keepAsked", "wake", "perch", "updates", "sound"):
        if isinstance(settings.get(name), bool):
            now[name] = settings[name]
    if type(volume) is int and 1 <= volume <= 100:
        now["volume"] = volume
    if is_clear(settings.get("clear")):
        now["clear"] = settings["clear"]
    if isinstance(tones, dict):
        now["tones"] = _tones(now["tones"], tones)
    if isinstance(hidden, dict):
        now["hidden"] = {name: hidden[name] if isinstance(hidden.get(name), bool) else off for name, off in now["hidden"].items()}
        # One that is not here can be disconnected, and not connected.
        was = page_settings(prefs)["hidden"]
        now["hidden"].update((name, True) for name in absent() if was[name])
    visible = [feeds.NAMES[at] for at, name in enumerate(IDS) if not now["hidden"][name]]
    # Leave to ask a vendor ends when its app is disconnected: connecting the app again asks the user again.
    asking = [name for name, on in zip(feeds.NAMES, allowed(prefs)) if on and name in visible]
    tones = [now["tones"][name] for name in IDS]
    return {**prefs, **chosen, "motion": now["motion"], "recent": now["recent"], "sync_reads": now["sync"], "hide_read": now["hideRead"], "keep_asked": now["keepAsked"], "wake": now["wake"], "perch": now["perch"], "updates": now["updates"], "clear": now["clear"],
            "sound": now["sound"], "volume": now["volume"], "tones": tones[:alerts.FIRST_TONES], "more_tones": tones[alerts.FIRST_TONES:], "visible": visible, "usage_allowed": asking}
