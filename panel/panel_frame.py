"""Giving the panel's window its size and place on macOS in one step, on the thread that draws the windows.

The panel's window changes its width there (it is cropped to the folded panel), and a window is dragged by where the
pointer took hold of it, counted from the window's left edge. So whether the pointer's button is down has to be looked
at in the same step that moves that edge. `pywebview` only queues a change of size on the drawing thread and answers
at once: a press could come between the look and the change. Here both are done on that thread, one after the other,
with nothing between them, on the window `pywebview` hands out as `native`.
"""
import logging
import threading

# How long, in seconds, a request waits for the drawing thread before it is taken as not carried out.
WAIT = 2


def on_gui(act):
    """Run `act` on the thread that draws the windows and answer what it answers; None if that thread did not get to it.

    Called on that thread itself, `act` is simply run: waiting there for itself would never end.
    """
    if threading.current_thread() is threading.main_thread():
        return act()
    from PyObjCTools import AppHelper

    done, answer = threading.Event(), []

    def run():
        try:
            answer.append(act())
        except Exception as error:
            logging.warning("The window could not be given its size: %s", type(error).__name__)
        finally:
            done.set()

    AppHelper.callAfter(run)
    return answer[0] if done.wait(WAIT) and answer else None


def pressed():
    """Whether the pointer's main button is down at this moment, whatever has or has not been told to any window yet."""
    import AppKit

    return bool(AppKit.NSEvent.pressedMouseButtons() & 1)


def edges(native):
    """The window's left edge and its width, in points across all screens."""
    frame = native.frame()
    return frame.origin.x, frame.size.width


def top(native):
    """How high the window's top edge lies, in points, counted as the system counts: upwards, across all screens."""
    frame = native.frame()
    return frame.origin.y + frame.size.height

def put(native, left, width, height):
    """Give the window its left edge, width and height at once. Its top edge stays where it is."""
    frame = native.frame()
    # The system counts a window's place from its lower edge.
    frame.origin.y += frame.size.height - height
    frame.origin.x, frame.size.width, frame.size.height = left, width, height
    native.setFrame_display_(frame, True)
