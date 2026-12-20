"""Ending things once, and closing a window from a request that its own page made."""
import threading

# How long the page is given to receive its answer before its window goes, in seconds.
ANSWERED = .5


def once(act):
    """A function that carries out `act` the first time it is called and does nothing after."""
    first = threading.Lock()

    def only():
        if first.acquire(blocking=False):
            act()
    return only


def close_soon(window):
    """Close `window` a moment from now.

    The window library hands a request's answer to the page that asked. If the page's window is already gone on
    macOS, the answer is never delivered, and the thread that waits for it keeps the program alive after its end.
    """
    timer = threading.Timer(ANSWERED, window.destroy)
    timer.daemon = True
    timer.start()
