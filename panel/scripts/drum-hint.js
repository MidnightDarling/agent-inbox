// The drum's hint: it opens for a few seconds to show that there is more than one word on it,
// then goes back to its one line.

/** How long, in ms, the drum stays open when it hints, and how long it then keeps quiet. */
export const HINT = 2800;
export const HINT_REST = 12000;

let closing = 0;
let shownAt = -HINT_REST;

const reduced = () => globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;

/**
 * Open the drum for a few seconds, then let it go back to its one line. `turn` adds a small
 * turn, up and back. Where motion is to be reduced nothing happens. Returns whether it opened.
 */
export function showDrum(drum, turn, now = performance.now()) {
  if (reduced()) return false;
  clearTimeout(closing);
  shownAt = now;
  // A turn takes the place of the roll into place; left on, that roll would start over when the turn ends.
  if (turn) drum.classList.remove('settle');
  drum.classList.add('shown');
  drum.classList.toggle('hint', turn);
  closing = setTimeout(() => drum.classList.remove('shown', 'hint'), HINT);
  return true;
}

/**
 * The pointer has come onto the panel: the drum opens and gives a small turn, to say that it
 * can be turned, unless it was open only a moment ago. Returns whether it opened.
 */
export function hintDrum(drum, now = performance.now()) {
  return now - shownAt >= HINT_REST && showDrum(drum, true, now);
}
