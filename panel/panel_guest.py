"""A window that stands in for the panel for a while: the wake screen, and the hall."""
import threading

import panel_closing
import panel_windows


def open_window(page, bridge, size, screen, over, patience, stuck=lambda: True, focus=False, full=False):
    """Show `page` in the middle of `screen`, and call `over` once when the visit has ended.

    `bridge` makes what the page may ask, given the function that ends the visit. It also ends when the window is
    closed, and after `patience` seconds if it is `stuck` by then: a page that fails must never keep the panel away.
    A `full` window asks for the whole screen; `size` is what it has until it is given that, and where it is not.
    """
    closed = threading.Event()

    def leave():
        timer.cancel()
        try:
            over()
        finally:
            if not closed.is_set():
                panel_closing.close_soon(window)

    end = panel_closing.once(leave)
    timer = threading.Timer(patience, lambda: end() if stuck() else None)
    timer.daemon = True
    window = panel_windows.create_window(
        "Agent Inbox", url=page.as_uri(), js_api=bridge(end), width=size[0], height=size[1], screen=screen,
        frameless=True, transparent=True, on_top=not focus, focus=focus, easy_drag=False, shadow=False,
        # macOS gives the whole screen only to a window that may change its size.
        fullscreen=full, resizable=full,
    )

    def gone():
        closed.set()
        end()

    window.events.closed += gone
    timer.start()
    return window
