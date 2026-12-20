"""A window that stands in for the panel for a while: the wake screen, and the hall."""
import threading

import panel_closing


def open_window(page, bridge, size, screen, over, patience, stuck=lambda: True, focus=False):
    """Show `page` in the middle of `screen`, and call `over` once when the visit has ended.

    `bridge` makes what the page may ask, given the function that ends the visit. It also ends when the window is
    closed, and after `patience` seconds if it is `stuck` by then: a page that fails must never keep the panel away.
    """
    import webview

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
    window = webview.create_window(
        "Agent Inbox", url=page.as_uri() + "?hosted", js_api=bridge(end), width=size[0], height=size[1], screen=screen,
        frameless=True, transparent=True, on_top=not focus, focus=focus, easy_drag=False, resizable=False, shadow=False,
    )

    def gone():
        closed.set()
        end()

    window.events.closed += gone
    timer.start()
    return window
