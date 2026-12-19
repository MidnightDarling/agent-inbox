"""Trial: show the exported panel page as a floating window drawn by the system's web engine.

This is an experiment, not the product. It answers three questions on a real desktop: does the
canvas design look the same outside a browser, can the window float (no frame, see-through,
always on top, not taking the keyboard), and what does it cost while it sits idle.
"""
from pathlib import Path
import sys

import webview

PAGE = Path(__file__).parent / "page" / "panel.html"
# Space kept around the panel for its shadows, in points.
MARGIN = 40
# Distance from the top right corner of the screen, in points.
INSET = 24
# The usage view is taller than the reply list, and this trial window does not resize itself.
ROOM = 110

# The layout box of the panel, its perch and its dock, ignoring entrance animations.
MEASURE = """
(() => {
  const place = part => {
    if (!(part instanceof HTMLElement)) {
      const left = parseFloat(part.style.left), top = parseFloat(part.style.top);
      return {left, top, right: left + part.width.baseVal.value, bottom: top + part.height.baseVal.value};
    }
    let left = 0, top = 0;
    for (let node = part; node; node = node.offsetParent) { left += node.offsetLeft; top += node.offsetTop; }
    return {left, top, right: left + part.offsetWidth, bottom: top + part.offsetHeight};
  };
  const shown = part => !(part instanceof HTMLElement) || part.offsetParent !== null;
  const boxes = [...document.querySelectorAll('.shell, .perch, .vbar')].filter(shown).map(place);
  if (!boxes.length) return null;
  return {
    left: Math.min(...boxes.map(box => box.left)), top: Math.min(...boxes.map(box => box.top)),
    right: Math.max(...boxes.map(box => box.right)), bottom: Math.max(...boxes.map(box => box.bottom)),
  };
})()
"""
SHIFT = "document.body.firstElementChild.style.transform = 'translate(%dpx, %dpx)'"
# With --still every animation is frozen, to measure what the window costs when nothing moves.
STILL = """
(() => {
  const rule = document.createElement('style');
  rule.textContent = '*, *::before, *::after { animation-play-state: paused !important; transition: none !important; }';
  document.head.append(rule);
})()
"""


class Bridge:
    """What the page may ask of the window."""

    def __init__(self):
        self.window = None

    def close(self):
        self.window.destroy()

    def pin(self, on):
        self.window.on_top = bool(on)


def variant():
    """The address suffix that picks a variant of the control module: --top or --rail."""
    return "?top" if "--top" in sys.argv else "?rail" if "--rail" in sys.argv else ""


def hovered():
    """The dock tab named by --hover=N, to look at the hover state without a pointer."""
    for argument in sys.argv[1:]:
        if argument.startswith("--hover=") and argument[8:].isdigit():
            return int(argument[8:])
    return None


def fit(window):
    """Crop the window to the panel and put it at the top right of the screen."""
    box = window.evaluate_js(MEASURE)
    if not box:
        print("The page has no panel to show.", file=sys.stderr, flush=True)
        window.destroy()
        return
    width = round(box["right"] - box["left"]) + 2 * MARGIN
    height = round(box["bottom"] - box["top"]) + 2 * MARGIN + ROOM
    window.evaluate_js(SHIFT % (MARGIN - box["left"], MARGIN - box["top"]))
    if "--still" in sys.argv:
        window.evaluate_js(STILL)
    if hovered() is not None:
        window.evaluate_js("window.trialOpen && window.trialOpen(%d)" % hovered())
    screen = webview.screens[0]
    window.resize(width, height)
    # --left puts a second copy on the other side of the screen, for looking at a state beside the first.
    window.move(INSET - MARGIN if "--left" in sys.argv else screen.width - width - INSET + MARGIN, INSET)
    window.show()
    print(f"panel box {box}, window {width}x{height}, screen {screen.width}x{screen.height}", flush=True)


def main():
    if not PAGE.exists():
        print(f"{PAGE} is missing; run export.sh first.", file=sys.stderr)
        return 1
    bridge = Bridge()
    window = webview.create_window(
        "Agent Inbox", url=PAGE.as_uri() + variant(), js_api=bridge, width=480, height=900, hidden=True,
        frameless=True, transparent=True, on_top=True, focus=False, easy_drag=True, resizable=False,
    )
    bridge.window = window
    window.events.loaded += lambda: fit(window)
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
