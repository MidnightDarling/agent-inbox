"""Another app's database, read and left as it was found: no file of the app is changed, and none is added to its folder.

To open a database read-only is not enough for that. An app that keeps its database in WAL mode has two more files beside it while
it runs: what is new goes into `-wal` and is folded in later, and `-shm` is shared by all who have the database open. The app takes
both away when it quits, and SQLite would make them again for whoever comes to read, and leave them there. So as long as they are
there, the database is read along with them, and the `-shm` is looked at but not written to (`readonly_shm`). Once they are gone,
it is read as the file it is (`immutable`). That asks for no other file and takes no lock, so what was read then counts only if the
app has not written meanwhile and does not have its database open by then.
"""
from contextlib import closing, contextmanager
import os
import sqlite3
import time

__all__ = ["db"]

# For how many seconds an app that holds its database is waited for.
PATIENCE = .5
# The bytes a `-wal` begins with, before anything that waits in it.
HEAD = 32
# Within how many seconds two changes of a file may show the same time. On Windows it moves in steps of 16 ms.
STEP = .02


def _beside(path, ending):
    """The size of a file that SQLite keeps beside a database, or None where there is none.

    On a Mac SQLite follows a link to the database first, on Windows it does not.
    """
    try:
        return os.stat((os.path.realpath(path) if os.name == "posix" else str(path)) + ending).st_size
    except OSError:
        return None


def _lying(path):
    """How a database lies there: the sizes of the `-wal` and the `-shm` beside it, its own size, and when it was last changed.

    The database comes last. On Windows its time is not sure to be up to date until the app has closed it, and until just before
    that the other two tell that it is open.
    """
    beside = _beside(path, "-wal"), _beside(path, "-shm")
    try:
        own = os.stat(path)
    except OSError:
        return None, None, 0, 0
    return *beside, own.st_size, own.st_mtime_ns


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
    before = wal, shm, size, changed = _lying(path)
    # Beside an empty file SQLite takes everything for remains and clears it away, so then only the file is looked at. On a Mac
    # it counts a file of one byte as empty.
    empty = size < 2
    # An app that is killed as it begins its `-wal` leaves one with a head and nothing else. Nothing waits in that, but SQLite,
    # where it may not write to the `-shm`, would try for ten seconds to make sense of it.
    in_use = not empty and wal is not None and (wal > HEAD or wal == 0 and shm is not None)
    alone = empty or not in_use and _in_wal_mode(path)
    if alone:
        # Right after a change, the time of the database might not show the next one.
        time.sleep(max(0, min(STEP, changed / 1e9 + STEP - time.time())))
    # An app that is quitting holds its database until its files are gone. Whoever waited for that would come right after them,
    # and SQLite would make new ones.
    c = sqlite3.connect(f"{path.as_uri()}?mode=ro&{'immutable' if alone else 'readonly_shm'}=1", uri=True,
                        timeout=0 if in_use else PATIENCE)
    failed = None
    with closing(c):
        # Looked for only now, because the app may have quit since the first look. Then, too, SQLite would make new ones.
        if in_use and _beside(path, "-shm") is None:
            raise _refusal(sqlite3.SQLITE_CANTOPEN, "what waits beside the database cannot be read without its -shm")
        try:
            yield c
        except sqlite3.Error as error:
            failed = error
    # No lock kept the app from writing. If it did, or has its database open now, what was read is worth nothing, and the next look
    # finds it all.
    if alone and _lying(path) != before:
        raise _refusal(sqlite3.SQLITE_BUSY, "the app opened its database while it was read") from failed
    if failed:
        raise failed
