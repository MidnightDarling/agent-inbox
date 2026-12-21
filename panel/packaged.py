"""How the packaged app starts the panel.

Inside the app the files lie as they do in the repository: `panel/` with its pages and modules, and beside it
`gallery/` and `src/howlbox/` with the shared readers. The panel therefore runs there as it is, and every path it works out from
where one of its files lies still holds. This is the only module that knows it runs inside an app.

`--self-check` opens no window and reads no app's records. It prints where the panel found its parts and, with
`--data=FOLDER`, a summary of what it would show from the history and settings kept there: figures and a
fingerprint, never what a reply says. That folder is only read. The build checks the finished app with it.
"""
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

CHECK = "--self-check"
# Every place the panel works out from where one of its own files lies: the module, and its name for the place.
PLACES = (("app", "PAGE"), ("panel_first", "PAGE"), ("panel_first", "POEM"), ("panel_wake", "PAGE"), ("panel_hall", "PAGE"),
          ("panel_dock", "ICON"), ("panel_gallery", "OWN"))
# The modules that put the folder of the shared readers on the search path, again from where they lie.
SHARED = ("app", "service")
# The file the panel keeps its history in, as `Service.store` names it.
HISTORY = "inbox.sqlite"
# What may lie beside the history while a panel writes it: replies that are written and not yet folded into the
# file, and what puts the file right again after a write that was cut short.
BESIDE = ("-wal", "-journal")
# How often the history is copied anew when it changed while it was being copied.
TRIES = 3


class Unsettled(Exception):
    """The history changed every time it was copied, so there is no one moment to report on."""
# What draws the window, on every system and on a Mac.
WINDOW = {"": ("webview",), "darwin": ("webview.platforms.cocoa",)}


def home():
    """The folder that holds `panel/`: the app's own files when packaged, else the repository."""
    if getattr(sys, "frozen", False):
        # The packaging tool reaches its files through links. The panel gets the real folder, as it does from source.
        return (Path(sys._MEIPASS) / "panel").resolve().parent
    return Path(__file__).resolve().parent.parent


def places():
    """Each place the panel looks for, under the name of who looks for it."""
    return {f"{module}.{name}": Path(getattr(importlib.import_module(module), name)) for module, name in PLACES}


def loaded(root):
    """Our own modules that are in use, each with the file it was read from."""
    names = sorted({path.stem for folder in (root / "src" / "howlbox", root / "panel") for path in folder.glob("*.py")})
    return {name: sys.modules[name].__file__ for name in names if getattr(sys.modules.get(name), "__file__", None)}


def window(platform=sys.platform):
    """Whether each part that draws the window can be loaded: True, or the kind of error that stopped it."""
    parts = {}
    for name in (*WINDOW[""], *WINDOW.get(platform, ())):
        try:
            importlib.import_module(name)
            parts[name] = True
        except Exception as error:
            parts[name] = type(error).__name__
    return parts


def there(path):
    """Whether a file lies at `path`.

    Not being allowed to look is not the same as nothing being there: it is raised, as PermissionError, so that
    records which cannot be read are never told of as records that are not there.
    """
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def present(folder):
    """The history and what lies beside it, as far as each is there."""
    return [name for name in (HISTORY, *(HISTORY + ending for ending in BESIDE)) if there(Path(folder) / name)]


def same(folder, aside, names):
    """Whether the copies are still, byte for byte, what lies in the folder.

    Size and time do not settle it: some disks keep the time of a change only to two seconds, and a history
    can be rewritten at the same size.
    """
    return present(folder) == names and all((Path(folder) / name).read_bytes() == (Path(aside) / name).read_bytes() for name in names)


def history(folder, aside):
    """Copy the history aside as it stands at one moment, with what lies beside it.

    The file alone can be behind: a panel that is running may have written replies beside it. Those are copied
    too, and are folded in when the copy is opened. If anything was written while it was copied, the copy is
    taken again; a history that never holds still is not reported on. Nothing here writes into `folder`. Only
    what the files hold is copied, not who may write them: the copy is ours, and folding in writes to it.
    """
    for _ in range(TRIES):
        names = present(folder)
        try:
            for name in names:
                shutil.copyfile(Path(folder) / name, Path(aside) / name)
            if same(folder, aside, names):
                return
        except FileNotFoundError:
            pass  # A file beside the history went away meanwhile: that, too, is a change.
        for name in (HISTORY, *(HISTORY + ending for ending in BESIDE)):
            (Path(aside) / name).unlink(missing_ok=True)
    raise Unsettled


def shown(folder):
    """What the panel would show from the history and settings in `folder`, as figures and a fingerprint.

    No app's records are read for it: usage, Grok's bots and the faces of Hermes's agents are left out. The folder is not opened as the panel
    opens it, which would make a history where there is none: the panel's own files are copied aside and looked
    at there, so that nothing in the folder can change.
    """
    import service
    import panel_keeping

    with tempfile.TemporaryDirectory() as aside:
        history(folder, aside)
        for name in (panel_keeping.OWN, panel_keeping.OLD):
            if there(Path(folder) / name):
                shutil.copyfile(Path(folder) / name, Path(aside) / name)
        snapshot = service.Service(aside, figures={}, roster=tuple, asking={}, faces=lambda names: {}).snapshot()
    replies, unread = {}, {}
    for reply in snapshot["replies"]:
        replies[reply["app"]] = replies.get(reply["app"], 0) + 1
        unread[reply["app"]] = unread.get(reply["app"], 0) + reply["unread"]
    whole = json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode("utf8")
    return {"connected": [name for name, hidden in snapshot["settings"]["hidden"].items() if not hidden],
            "replies": replies, "unread": unread, "settings": snapshot["settings"], "pinned": snapshot["pinned"],
            "fingerprint": hashlib.sha256(whole).hexdigest()}


def report(folder=None):
    """Everything `--self-check` says. `folder` is a data folder to read the history and settings from, or None."""
    root = home()
    for path in sorted((root / "panel").glob("*.py")):
        if path.stem != Path(__file__).stem:
            importlib.import_module(path.stem)
    import alerts
    import panel_gallery

    found = {name: {"path": str(path), "there": path.exists()} for name, path in places().items()}
    return {"version": alerts.VERSION, "packaged": bool(getattr(sys, "frozen", False)), "home": str(root),
            "places": found, "modules": loaded(root), "window": window(),
            "pieces": [piece["id"] for piece in panel_gallery.gallery(panel_gallery.OWN)],
            "shown": shown(folder) if folder else None}


def check(arguments):
    """Print the report. A data folder that is named has to exist: a slip of the hand must not make a new one."""
    import app

    named = app.data_folder(arguments)
    if named and not Path(named).is_dir():
        print(f"{named} is not a folder.", file=sys.stderr)
        return 2
    try:
        told = report(named)
    except Unsettled:
        print(f"The history in {named} was being written each time it was looked at. Try again in a moment.", file=sys.stderr)
        return 3
    except PermissionError as error:
        # Said in so many words: figures of nothing would read as if the records were gone.
        print(f"{error.filename or named} could not be read: this account may not look at it. Nothing is told of {named}.", file=sys.stderr)
        return 4
    print(json.dumps(told, ensure_ascii=False, indent=1))
    return 0


def main(arguments):
    # Nothing is ever written into the app: it is sealed, and it may lie on a disk that cannot be written.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(home() / "panel"))
    if CHECK in arguments:
        return check(arguments)
    import app

    return app.main(arguments)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
