"""One panel at a time changes the settings in a data folder. This is the lock the others wait for.

More than one panel can be open on the same folder, each a program of its own. A change to the settings is a
reading, an altering and a writing; if two panels did that at the same moment, the one that wrote last would write
over what the other had just decided.
"""
from contextlib import contextmanager, suppress
import errno
import logging
import os
import sys
import time

# The empty file whose lock is held while the settings are changed. It is never deleted: a lock on a deleted file keeps nobody out.
LOCK = "panel.lock"
# The seconds a change waits for that lock, and between two tries. A change takes a few thousandths of a second.
LIMIT, AGAIN = 1, .01
# What a folder answers that knows no locks at all, as some network disks do. Anything else, such as a system that
# has no lock to give just now, says nothing about the folder and is an error.
NO_LOCKS = {errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS}


class Busy(OSError):
    """Another panel held the settings to itself for longer than a change waits."""


def _take(file):
    """Take the lock, or raise BlockingIOError or PermissionError at once while another has it."""
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _give_back(file):
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_UN)


def _wait(file):
    """Take the lock, waiting for whoever has it for as long as LIMIT says, and then give up with `Busy`."""
    until = time.monotonic() + LIMIT
    while True:
        try:
            return _take(file)
        except (BlockingIOError, PermissionError) as error:
            if time.monotonic() >= until:
                raise Busy("another panel is changing the settings") from error
        time.sleep(AGAIN)


def _locked(folder):
    """The lock's file with the lock taken, or None in a folder that knows no locks.

    `Busy` while another panel keeps it. A lock file that cannot be opened, or a lock that cannot be taken for any
    other reason than that the folder knows none, is an error too: nothing is changed without a lock that could
    have been had. Reading it is enough to lock it, so a file that may only be read will do.
    """
    file = os.fdopen(os.open(folder / LOCK, os.O_RDONLY | os.O_CREAT, 0o644), "rb")
    try:
        _wait(file)
    except OSError as error:
        file.close()
        if isinstance(error, Busy) or error.errno not in NO_LOCKS:
            raise
        logging.warning("The settings are changed without their lock: %s", type(error).__name__)
        return None
    return file


@contextmanager
def alone(folder):
    """Hold the lock on a folder's settings, so that no other panel changes them meanwhile.

    The system takes the lock back from a program that ends. While another panel keeps it past LIMIT nothing is
    changed and `Busy` is raised: a change made without the lock could write over what that panel is keeping.
    A lock that cannot be opened or taken is an error as well. Only where the folder answers that it knows no
    locks (`NO_LOCKS`) is that written down and the change made without one; there, two panels that change the
    settings at the same moment are not kept apart.
    """
    file = _locked(folder)
    try:
        yield
    finally:
        if file:
            # Closing the file gives the lock back too, so a change that was made does not fail over this.
            with file, suppress(OSError):
                _give_back(file)
