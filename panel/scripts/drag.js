// A part of the header that answers a press and can also be taken hold of to drag the window. The
// folded panel is nearly all such parts: without this there would be almost nowhere to drag it by.

/** How far, in px, the pointer may travel between pressing and letting go for it still to be a press. */
const SLACK = 4;
/** The class by which the window knows the parts it can be dragged by (app.py: only such a part itself, not what it holds). */
const HOLD = 'pywebview-drag-region';

/**
 * Let the window be dragged by `node`, and call `act` when `node` is pressed and let go in the
 * same place. A press from the keyboard has no place and always counts: it says so itself, by
 * counting no presses of a pointer (`detail` 0). The place of a pointer's press is kept until the
 * next one, also when the pointer leaves `node` meanwhile: a window that is dragged fast lags
 * behind the pointer, which is then off `node` for a moment and back on it when it is let go.
 * What `node` holds must not take the pointer itself (`pointer-events: none`), or the window does
 * not see `node` pressed.
 */
export function pressOrDrag(node, act) {
  let from = null;
  node.classList.add(HOLD);
  node.addEventListener('mousedown', (event) => { from = [event.screenX, event.screenY]; });
  node.addEventListener('click', (event) => {
    const byPointer = event.detail !== 0;
    const dragged = byPointer && from !== null && Math.hypot(event.screenX - from[0], event.screenY - from[1]) > SLACK;
    if (byPointer) from = null;
    if (!dragged) act(event);
  });
}
