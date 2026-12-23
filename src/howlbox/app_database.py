"""Another app's database, read and left as it was found: no file of the app is changed, and none is added to its folder.

To open a database read-only is not enough for that. An app that keeps its database in WAL mode writes what is new into a second
file, `-wal`, and folds it in later; a third, `-shm`, is shared by all who have the database open. The app takes both away when it
quits, and SQLite would make them again for whoever comes to read, and leave them there. So where nothing waits in a `-wal`, the
database is read as the file it is (`immutable`): that asks for no other file and takes no lock. Where something waits, it is read
along with the database, and the `-shm` is looked at but not written to (`readonly_shm`).
"""
from contextlib import closing, contextmanager
import os
import sqlite3

__all__ = ["db"]

# For how many seconds an app that holds its database is waited for.
PATIENCE = .5
# The bytes a `-wal` begins with, before anything that waits in it.
HEAD = 32


def _beside(path, ending):
    """The size of a file that SQLite keeps beside a database, or None where there is none.

    On a Mac SQLite follows a link to the database first, on Windows it does not.
    """
    try:
        return os.stat((os.path.realpath(path) if os.name == "posix" else str(path)) + ending).st_size
    except OSError:
        return None


def _lying(path):
    """How a database lies there: how much waits beside it in its `-wal`, its own size, and when it was last changed.

    An app that is killed as it begins its `-wal` leaves one with a head and nothing else. Nothing waits in that, but SQLite,
    where it may not write to the `-shm`, would try for ten seconds to make sense of it.
    """
    try:
        own = os.stat(path)
    except OSError:
        return 0, 0, 0
    waits = _beside(path, "-wal") or 0
    return waits if waits > HEAD else 0, own.st_size, own.st_mtime_ns


def _in_wal_mode(path):
    """Whether its app keeps a database in WAL mode: SQLite refuses to look into such a one without locks, before it makes anything.

    The first bytes of the file tell it, too. But a file that is opened and closed past SQLite takes along every lock this
    program holds on it, and so that of another look at the same database.
    """
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro&nolock=1", uri=True)) as c:
        try:
            c.execute("pragma schema_version")
        except sqlite3.Error as error:
            return getattr(error, "sqlite_errorcode", 0) & 0xFF == sqlite3.SQLITE_CANTOPEN
    return False


def _refusal(code, words):
    """An error as SQLite tells it, with its code: a reader goes by that to know what is over in a moment (`desktop_feeds.passing`)."""
    error = sqlite3.OperationalError(words)
    error.sqlite_errorcode = code
    return error


@contextmanager
def db(path):
    """A connection to another app's database, to be read from. What was read counts only once this is left without an error."""
    before = waits, size, _ = _lying(path)
    # Beside an empty file SQLite takes everything for remains and clears it away, so then, too, only the file is looked at.
    # On a Mac it counts a file of one byte as empty.
    alone = size < 2 or not waits and _in_wal_mode(path)
    # An app that is quitting holds its database until its files are gone. Whoever waited for that would come right after them,
    # and SQLite would make new ones.
    c = sqlite3.connect(f"{path.as_uri()}?mode=ro&{'immutable' if alone else 'readonly_shm'}=1", uri=True, timeout=0 if waits else PATIENCE)
    failed = None
    with closing(c):
        # Looked for as late as can be: the app may have quit just now.
        if waits and not alone and _beside(path, "-shm") is None:
            raise _refusal(sqlite3.SQLITE_CANTOPEN, "what waits beside the database cannot be read without its -shm")
        try:
            yield c
        except sqlite3.Error as error:
            failed = error
    # No lock kept the app from writing meanwhile. If it did, what was read is worth nothing, and the next look finds it all.
    if alone and _lying(path) != before:
        raise _refusal(sqlite3.SQLITE_BUSY, "the app wrote to its database while it was read") from failed
    if failed:
        raise failed
