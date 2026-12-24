// The ring of somebody at work: dim all round in the app's colour, with a light going round it. A step can take minutes, and
// nothing else would say that it goes on.

import { shape } from '../dom.js';

/** The strokes of the light on a ring of radius 5: how long each is, how wide and how strong. They end together, at its head. */
const COMET = [[19, 1.5, 0.16], [15, 1.5, 0.22], [11, 1.6, 0.3], [7, 1.6, 0.42], [3.5, 1.7, 0.6], [12, 4, 0.07], [6, 4, 0.1]];
/** How long it takes to go round once, in ms, the same as in way.css. */
const ROUND = 1800;

/** How much room there is round a ring for its light. */
const ROOM = 2;

/**
 * The light on a ring of radius `r`, in a small picture of its own with the ring's centre in the middle. It is the picture that
 * turns: the page then only turns what is drawn already, where a shape that turns inside a picture is drawn anew sixty times a
 * second, for a quarter of a processor core.
 *
 * Where the light is goes by the clock, so that one made anew goes on from where the one before it was. It is told again whenever
 * it sets out: that can be long after it was made, when its row is opened or the panel shown again, and the page also starts it
 * over when its line is moved to another place.
 */
export function turning(r) {
  const [round, size, half] = [2 * Math.PI * r, r / 5, r + ROOM];
  const turns = shape('svg', { class: 'turns', width: 2 * half, height: 2 * half, viewBox: `${-half} ${-half} ${2 * half} ${2 * half}`, 'aria-hidden': 'true' });
  const byTheClock = () => turns.style.setProperty('--turned', `${-Math.round(performance.now() % ROUND)}ms`);
  byTheClock();
  turns.addEventListener('animationstart', byTheClock);
  turns.append(...COMET.map(([length, width, strong], at) => shape('circle', { r, 'stroke-width': width * size, opacity: strong, class: at < 5 ? 'heart' : 'glow',
    'stroke-dasharray': `${(length * size).toFixed(2)} ${(round - length * size).toFixed(2)}`, 'stroke-dashoffset': (length * size - round).toFixed(2) })));
  return turns;
}

/** The same with its middle at `x`, `y` of what it is put into. */
export function turningAt(r, { x, y }) {
  const turns = turning(r);
  turns.style.setProperty('left', `${(x - r - ROOM).toFixed(2)}px`);
  turns.style.setProperty('top', `${(y - r - ROOM).toFixed(2)}px`);
  return turns;
}

/** A small ring by itself, for a line of text. The dim ring turns along: it looks the same from every side. */
export function smallRing() {
  const turns = turning(4.5);
  turns.classList.add('busy');
  turns.prepend(shape('circle', { r: 4.5, class: 'ring' }));
  return turns;
}
