"""A vendor's own command-line tool on this computer: finding it, and asking it something.

Some figures exist only on a vendor's side. Howlbox does not ask for them itself. It starts the tool the
vendor made, just as it was installed, and that goes online with the login it keeps for itself.

Some tools have a command that says it and ends (`run`). Others are made to be driven by another program (`talking`):
they read one JSON message a line from their standard input, and write one a line to their standard output.
"""
from contextlib import contextmanager, suppress
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

__all__ = ["SignedOut", "TooOld", "environment", "find", "run", "talking"]

# How long a tool has to end by itself once it was asked everything, and then once it was told to end, in seconds.
LEAVE = 5
NOTICE = 2


class SignedOut(OSError):
    """The tool is there, and cannot answer because nobody signed in to it. Only the user can do that, so they are told."""


class TooOld(OSError):
    """The tool is there, in a version from before it could answer. Bringing it up to date is the user's to do as well."""


def _shared():
    """The folders where installers put a tool for everybody.

    A program that was started from the Dock or the Start menu does not have them on its search path.
    """
    if sys.platform == "darwin":
        return ("/opt/homebrew/bin", "/usr/local/bin")
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return (str(Path(os.environ["APPDATA"]) / "npm"),)
    return ()


def _own(home=None):
    """The same in the user's own folder: where the vendors' installers put a tool, and where npm is told to put its own."""
    home = Path.home() if home is None else Path(home)
    return tuple(str(home / folder / "bin") for folder in (".local", ".npm-global"))


def find(name, path=None, home=None, first=()):
    """The tool called `name` on this computer, or None: on the search path, or else where installers put it.

    Only full paths count, so that a file of that name in the folder Howlbox happens to run in is never started
    in the tool's place. A `path` given here stands for the search path and the folders everybody shares.
    `first` are folders of the vendor's own, which go before all others.
    """
    entries = (*os.environ.get("PATH", "").split(os.pathsep), *_shared()) if path is None else path.split(os.pathsep)
    for folder in (*map(str, first), *entries, *_own(home)):
        found = shutil.which(name, path=folder) if folder and Path(folder).is_absolute() else None
        if found and Path(found).is_absolute():
            return Path(found)
    return None


def environment(**more):
    """What a tool is started with: this program's own variables, a search path that leads to those folders too, and `more`.

    A tool that was installed with npm is a script for Node.js, and has to find Node.js by itself.
    """
    known = [folder for folder in os.environ.get("PATH", "").split(os.pathsep) if folder]
    places = [folder for folder in (*_shared(), *_own()) if folder not in known]
    return {**os.environ, "PATH": os.pathsep.join([*known, *places]), **more}


class Talk:
    """One conversation with a tool that was started for it."""

    def __init__(self, process):
        self._process = process

    def say(self, message):
        self._process.stdin.write(json.dumps(message) + "\n")
        self._process.stdin.flush()

    def hear(self, wanted):
        """The next message for which `wanted` is true. What else the tool says is passed over."""
        for line in self._process.stdout:
            try:
                message = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(message, dict) and wanted(message):
                return message
        raise OSError("the tool ended before it answered")


def _signal(process, how):
    """Send a signal to the tool and to all it started.

    A tool that npm installed is a small program that starts the real one, which would live on and keep the pipe open.
    """
    with suppress(OSError):
        os.killpg(process.pid, how)


def _runs(process):
    """Whether the tool, or anything it started, is still there."""
    if process.poll() is None:
        return True
    try:
        os.killpg(process.pid, 0)
    except OSError:
        return False
    return True


def _stop(process):
    """End a tool. It is asked to first, for it may be in the middle of renewing its login. Windows only knows the hard way."""
    if sys.platform == "win32":
        with suppress(OSError):
            process.kill()
        return
    _signal(process, signal.SIGTERM)
    end = time.monotonic() + NOTICE
    while _runs(process):
        if time.monotonic() > end:
            _signal(process, signal.SIGKILL)
            return
        time.sleep(0.05)


def _apart(options):
    """How a tool is started: on Windows no console window comes up for it, and elsewhere it has a group of its own, to be ended together with what it started."""
    if sys.platform == "win32":
        return {**options, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    return {**options, "start_new_session": True}


def run(command, patience, popen=subprocess.Popen, **options):
    """Start a tool that says what it has to say and ends, and answer as `subprocess.run` does.

    One that takes longer than `patience` seconds is ended, and that is a subprocess.TimeoutExpired.
    """
    with popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
               text=True, encoding="utf-8", errors="replace", **_apart(options)) as process:
        try:
            said, complained = process.communicate(timeout=patience)
        except BaseException:
            _stop(process)
            raise
    return subprocess.CompletedProcess(command, process.returncode, said, complained)


def _end(process, leave):
    """Close the tool's input, which tells it that nothing more will come, and see to it that it ends."""
    with suppress(OSError):
        process.stdin.close()
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=leave)
    if process.poll() is None:
        _stop(process)
    with suppress(OSError):
        process.stdout.close()
    # On a busy computer it may take longer to be gone. The answer is there already, and is not lost over it.
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=1)


@contextmanager
def talking(command, patience, popen=subprocess.Popen, leave=LEAVE, **options):
    """Start a tool and talk with it. The conversation may last `patience` seconds, and ends in subprocess.TimeoutExpired after that.

    When it is over the tool has `leave` seconds to end by itself, and is ended if it does not.
    """
    process = popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8", errors="replace", **_apart(options))
    out_of_time = threading.Event()

    def stop():
        out_of_time.set()
        _stop(process)

    timer = threading.Timer(patience, stop)
    timer.daemon = True
    timer.start()
    try:
        yield Talk(process)
    except BaseException as error:
        if out_of_time.is_set():
            raise subprocess.TimeoutExpired(command, patience) from error
        raise
    finally:
        timer.cancel()
        _end(process, leave)
