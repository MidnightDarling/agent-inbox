// The line of GPT, whose own colour is none: quicksilver. It is a thin column of liquid metal with a drop where each stage
// stands. At rest it lies still. For each thing done a bead runs down it, and the light on the metal flows along with it, once.
//
// The light is noise that is bent by noise: where it folds there is a bright ridge, and dark between. It is worked out once,
// as a small picture whose lower edge meets its upper one, so that it can flow without a seam.

import { shape } from '../dom.js';

/** Half the width of the column and of a drop, in px: the same as of every other line and its points (way.css, band.js). */
const THIN = 0.6;
const DROP = 2.4;
/** How much a drop draws of the column beside it, and how far that reaches, in px. */
const DRAWN = 0.35;
const NECK = 4.5;
/** The outline is drawn in steps of this many to one of the line's own: with fewer the drops have corners. */
const STEPS = 5;
/** The picture of the light: how wide and how high, in px, and how finely it is drawn. */
const WIDE = 12;
export const HIGH = 72;
const FINE = 3;
/** The rolling bead: half its width and half its height. */
const BEAD = [1.7, 3.6];

const mix = (a, b, much) => a + (b - a) * much;
const smooth = (t) => t * t * (3 - 2 * t);
const chance = (x, y) => { const s = Math.sin(x * 91.7 + y * 47.3) * 29341.7; return s - Math.floor(s); };

/** Noise at a place, which comes round again every `round` steps downward. */
function noise(x, y, round) {
  const [left, top] = [Math.floor(x), Math.floor(y)];
  const [across, down] = [smooth(x - left), smooth(y - top)];
  const at = (i, j) => chance(left + i, (((top + j) % round) + round) % round);
  return mix(mix(at(0, 0), at(1, 0), across), mix(at(0, 1), at(1, 1), across), down);
}

const cloud = (x, y, round) => (noise(x, y, round) * 4 + noise(x * 2 + 7, y * 2, round * 2) * 2 + noise(x * 4 + 3, y * 4, round * 4)) / 7;

/** How bright the metal is, from 0 to 1, at `x` across (0 to 1) and `y` down (0 to 1, and round again). */
export function sheen(x, y) {
  const [u, v, round] = [x * 1.6, y * 5, 5];
  const bent = cloud(u + 1.7, v, round);
  const fold = 1 - Math.abs(2 * cloud(u + 3.2 * bent, v + 2.4 * bent, round) - 1);
  return Math.min(1, 0.2 + 0.6 * fold ** 3 + 0.75 * fold ** 14);
}

let drawn = null;

/** The picture of the light on the metal, made at the first need, or null where nothing can be drawn. */
function light() {
  if (drawn !== null) return drawn || null;
  const canvas = document.createElement('canvas');
  const pen = canvas.getContext?.('2d');
  if (!pen) { drawn = ''; return null; }
  [canvas.width, canvas.height] = [WIDE * FINE, HIGH * FINE];
  const sheet = pen.createImageData(canvas.width, canvas.height);
  for (let at = 0; at < canvas.width * canvas.height; at += 1) {
    const much = sheen((at % canvas.width) / canvas.width, Math.floor(at / canvas.width) / canvas.height) * 255;
    // A little colder in the shade, and white where it shines.
    sheet.data.set([much * 0.93, much * 0.96, Math.min(255, much * 0.98 + 10), 255], at * 4);
  }
  pen.putImageData(sheet, 0, 0);
  drawn = canvas.toDataURL();
  return drawn;
}

/** Half the width of the column at the height `y`, with round drops at the heights in `drops`. `by` makes all of it narrower. */
export function halfAt(y, drops, by = 0) {
  const thin = THIN + 0.08 * Math.sin(y * 0.19);
  const wide = drops.map((drop) => {
    const away = y - drop;
    const round = Math.sqrt(Math.max(0, DROP ** 2 - away ** 2));
    return Math.cbrt(thin ** 3 + round ** 3) + DRAWN * Math.exp(-((away / NECK) ** 2)) * Math.min(1, Math.abs(away) / DROP);
  });
  return Math.max(thin, ...wide) - by;
}

/** The same course in smaller steps. */
const finer = (points) => points.flatMap((point, i) => (i ? Array.from({ length: STEPS }, (_, k) => ({ x: mix(points[i - 1].x, point.x, (k + 1) / STEPS), y: mix(points[i - 1].y, point.y, (k + 1) / STEPS) })) : [point]));

/** The outline of the column along `points`. */
export function outlineOf(points, drops, by = 0) {
  const fine = finer(points);
  const side = (way) => fine.map(({ x, y }) => `${(x + way * halfAt(y, drops, by)).toFixed(2)} ${y.toFixed(2)}`);
  return `M${[...side(-1), ...side(1).reverse()].join('L')}Z`;
}

const stops = (rows) => rows.map(([offset, name]) => shape('stop', { offset, class: name }));

/** What the metal is filled with: the bead and the ring shine from the upper left. To be put among the definitions of a picture. */
export function metals(id, points, drops) {
  const bead = shape('radialGradient', { id: `${id}-bead`, cx: 0.34, cy: 0.26, r: 0.85 });
  bead.append(...stops([[0, 'shine'], [0.14, 'shine'], [0.36, 'metal'], [0.66, 'shade'], [0.84, 'metal'], [1, 'shine']]));
  const ring = shape('linearGradient', { id: `${id}-ring`, x1: 0, y1: 0, x2: 1, y2: 1 });
  ring.append(...stops([[0, 'shine'], [0.3, 'metal'], [0.52, 'shade'], [0.74, 'shine'], [1, 'metal']]));
  const inside = shape('clipPath', { id: `${id}-inside` });
  inside.append(shape('path', { d: outlineOf(points, drops, 0.1) }));
  return [bead, ring, inside];
}

/** The column at rest. `flow` is the light on it, which can be moved down by `HIGH` and looks the same again. */
export function column(id, points, drops) {
  const end = points.at(-1).y;
  const middle = points[0].x + 5;
  const body = shape('path', { d: outlineOf(points, drops), class: 'metal-rim' });
  const flow = shape('g', { class: 'metal-flow' });
  const href = light();
  if (href) for (let y = -HIGH; y < end; y += HIGH) flow.append(shape('image', { href, x: middle - 12, y, width: WIDE * 2, height: HIGH + 0.5, preserveAspectRatio: 'none' }));
  const held = shape('g', { 'clip-path': `url(#${id}-inside)` });
  held.append(flow);
  return { parts: [body, held], flow };
}

/** The bead that runs down `points`, and the places it passes as an animation takes them. */
export function beadOf(id, points) {
  const node = shape('ellipse', { rx: BEAD[0], ry: BEAD[1], fill: `url(#${id}-bead)` });
  const passed = points.filter((point, i) => i % 6 === 0 || i === points.length - 1);
  return { node, places: passed.map(({ x, y }) => `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px)`) };
}
