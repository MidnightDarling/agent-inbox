// What keeps a change on the panel from being a cut: a number rolls over into the next, and a figure whose reply was read lets
// go of its light slowly. Where the system asks for reduced motion each change is simply made.

import { FRAME, sprung } from './physics.js';

/** The curve of what the eye watches change, and that of what only comes or goes. */
export const SOFT = 'cubic-bezier(.215, .61, .355, 1)';
export const OUT = 'cubic-bezier(.23, 1, .32, 1)';
/** A number that has grown: its badge gives a little. */
const NUDGE = { pull: 260, drag: 15 };

/** Whether nothing is to move. A page without a window, as in the tests, does not move either. */
export const still = () => globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? true;

/** Frames as an animation: one keyframe for each, at an even pace. */
export const played = (node, frames, more = {}) => node.animate(frames, { duration: (frames.length - 1) * FRAME * 1000, easing: 'linear', ...more });

/** A length as the styles write it. */
export const px = (length) => `${length.toFixed(2)}px`;

/** What shows `node` going away, and takes it off the page once it is gone. */
export function fade(node, frames, timing) {
  const gone = () => node.remove();
  node.animate(frames, { fill: 'forwards', ...timing }).finished.then(gone, gone);
}

/** A number on a badge gives way to `number`: upward when it `grew`, downward when it shrank. The badge holds its digits in a window of their own. */
export function roll(badge, number, grew) {
  const pane = badge.firstElementChild;
  const old = pane.lastElementChild;
  const next = old.cloneNode();
  next.textContent = number;
  pane.append(next);
  if (still()) {
    old.remove();
    return;
  }
  const way = grew ? 1 : -1;
  const there = { opacity: 1, transform: 'none', filter: 'blur(0)' };
  next.animate([{ opacity: 0, transform: `translateY(${way * 8}px)`, filter: 'blur(1.5px)' }, there], { duration: 240, easing: OUT });
  fade(old, [there, { opacity: 0, transform: `translateY(${way * -8}px)`, filter: 'blur(1.5px)' }], { duration: 160, easing: OUT });
  if (grew) played(badge, sprung({ from: 1.22, to: 1, ...NUDGE }).map((size) => ({ transform: `scale(${size.toFixed(4)})` })));
}

/** A badge with nothing left to count shrinks away the way it came. */
export function leave(badge) {
  if (still()) badge.remove();
  else fade(badge, [{ opacity: 1, transform: 'scale(1)' }, { opacity: 0, transform: 'scale(.4)' }], { duration: 180, easing: OUT });
}

/** `sink` puts a figure's light out. What is seen of it is a lit copy over the sunken figure, and that one goes out slowly. */
export function dim(node, sink) {
  const slot = node.parentElement;
  if (still() || !slot || !node.isConnected) {
    sink();
    return;
  }
  const place = node.getBoundingClientRect();
  const around = slot.getBoundingClientRect();
  const light = node.cloneNode(true);
  light.classList.add('afterglow');
  sink();
  Object.assign(light.style, { animation: 'none', position: 'absolute', margin: 0, left: px(place.left - around.left), top: px(place.top - around.top) });
  slot.append(light);
  fade(light, [{ opacity: 1 }, { opacity: 0 }], { duration: 900, easing: 'ease' });
}
