// The ring of somebody at work: dim all round in the app's colour, with a light going round it. A step can take minutes, and
// nothing else would say that it goes on.

import { shape } from '../dom.js';

/** The strokes of the light on a ring of radius 5: how long each is, how wide and how strong. They end together, at its head. */
const COMET = [[19, 1.5, 0.16], [15, 1.5, 0.22], [11, 1.6, 0.3], [7, 1.6, 0.42], [3.5, 1.7, 0.6], [12, 4, 0.07], [6, 4, 0.1]];
/** How long it takes to go round once, in ms, the same as in way.css. */
const ROUND = 1800;

/** The light on a ring of radius `r` around the point 0, 0. One that is made anew goes on from where the one before it was. */
export function turning(r) {
  const [round, size] = [2 * Math.PI * r, r / 5];
  const turns = shape('g', { class: 'turns' });
  turns.style.setProperty('--turned', `${-Math.round(performance.now() % ROUND)}ms`);
  turns.append(...COMET.map(([length, width, strong], at) => shape('circle', { r, 'stroke-width': width * size, opacity: strong, class: at < 5 ? 'heart' : 'glow',
    'stroke-dasharray': `${(length * size).toFixed(2)} ${(round - length * size).toFixed(2)}`, 'stroke-dashoffset': (length * size - round).toFixed(2) })));
  return turns;
}

/** A small ring by itself, for a line of text. */
export function smallRing() {
  const svg = shape('svg', { class: 'busy', width: 13, height: 13, viewBox: '-6.5 -6.5 13 13', 'aria-hidden': 'true' });
  svg.append(shape('circle', { r: 4.5, class: 'ring' }), turning(4.5));
  return svg;
}
