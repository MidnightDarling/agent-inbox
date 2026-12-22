// The open place at the far end of the corridor: an empty stage, lit, for whoever comes next.

import { el } from '../scripts/dom.js';
import { CELL, painter } from '../wake/draw.js';
import { cellsOf } from '../wake/score.js';
import { STAGE } from './stage.js';

const SIZE = { cols: Math.max(...STAGE.map((line) => line.length)), rows: STAGE.length };
/** How much of the place has to be in view before the light comes on. */
const SEEN = 0.6;

/** The place, hung like a piece and drawn at the same size of character as they are. */
export function openPlace(corridor, text, openFolder) {
  const canvas = el('canvas', { 'aria-hidden': 'true' });
  const node = el('div', { class: 'open' }, canvas, el('div', {}, el('p', { class: 'lid', text: text.open }), el('p', { class: 'walk', text: text.openFor }),
    el('button', { type: 'button', class: 'text-key', text: text.folder, on: { click: openFolder } })));
  new IntersectionObserver(([entry]) => node.classList.toggle('lit', entry.isIntersecting), { root: corridor, threshold: SEEN }).observe(node);
  return {
    node,
    /** Draw it with lines of `line` px. */
    size(line) {
      canvas.style.width = `${SIZE.cols * CELL * line}px`;
      canvas.style.height = `${SIZE.rows * line}px`;
      painter(canvas, SIZE, getComputedStyle(node).getPropertyValue('--ink').trim()).whole(cellsOf(STAGE));
    },
  };
}
