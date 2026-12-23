"""A history copied aside as it stands at one moment, so that it can be opened without anything changing where it lies.

A database cannot simply be opened to be read: one that was being written when its program was ended by force is put right
by whoever opens it next, and that writes to it. So the file is copied together with what lies beside it, and it is the copy
that is opened.
"""
import os
from pathlib import Path
import shutil
import stat

# The file the panel keeps its history in, as `Service.store` names it.
HISTORY = "inbox.sqlite"
# What may lie beside the history while a panel writes it: replies that are written and not yet folded into the
# file, and what puts the file right again after a write that was cut short.
BESIDE = ("-wal", "-journal")
# How often the history is copied anew when it changed while it was being copied.
TRIES = 3


class Unsettled(Exception):
    """The history changed every time it was copied, so there is no one moment to go by."""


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
    taken again; a history that never holds still is not gone by. Nothing here writes into `folder`. Only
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
