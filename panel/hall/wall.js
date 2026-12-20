// The corridor: every piece on one line of sight, the light on the one in the middle of the view.

import { el, mark } from '../scripts/dom.js';
import { CELL, painter } from '../wake/draw.js';
import { cellsOf } from '../wake/score.js';
import { heights, hung, neighbour, signed, signers } from './model.js';

/** How deep a piece's label is taken to reach under it before it can be measured, in px. */
const LABEL = 75;
const inkOf = (node) => getComputedStyle(node).getPropertyValue('--ink').trim();

function hang(piece, text, stepUp) {
  const canvas = el('canvas', { 'aria-hidden': 'true' });
  const tag = el('span', { class: 'tag' }, el('span', { text: piece.title }), el('span', { class: 'who', text: signed(piece, text) }),
    Boolean(piece.date) && el('time', { class: 'when', datetime: piece.date, text: piece.date }));
  const node = el('button', { type: 'button', class: 'piece', 'data-palette': piece.palette || 'bone', on: { click: stepUp } }, canvas, tag);
  return {
    node,
    /** Hang the piece with lines of `line` px. */
    size(line) {
      canvas.style.width = `${piece.cols * CELL * line}px`;
      canvas.style.height = `${piece.rows * line}px`;
    },
    /** How deep the label reaches under the piece, in px. */
    label: () => tag.getBoundingClientRect().bottom - canvas.getBoundingClientRect().bottom,
    draw: () => painter(canvas, piece, inkOf(node)).whole(cellsOf(piece.frames[0].lines, piece.wide)),
  };
}

const endOf = (text, openFolder) => el('div', { class: 'open' }, el('p', { class: 'lid', text: text.open }),
  el('p', { class: 'walk', text: text.openFor }), el('button', { type: 'button', class: 'text-key', text: text.folder, on: { click: openFolder } }));

/** Fills the corridor and its ruler. `stepUp(index)` is called for the piece the visitor goes up to. */
export function mountWall(corridor, ruler, { pieces, text, still, stepUp, openFolder }) {
  const hanging = pieces.map((piece, index) => hang(piece, text, () => stepUp(index)));
  const size = (labels) => {
    const line = hung(pieces, corridor.clientHeight, labels);
    hanging.forEach((piece) => piece.size(line));
  };
  size(pieces.map(() => LABEL));
  const nodes = hanging.map((piece) => piece.node);
  let at = -1;
  // Where the visitor is being taken. On the way there, the pieces that pass do not take the light.
  let bound = null;

  const light = (index) => {
    at = index;
    nodes.forEach((node, place) => node.classList.toggle('lit', place === index));
    marks.forEach((key, place) => mark(key, 'aria-current', place === index ? 'true' : null));
  };
  const goTo = (index, behavior = still ? 'instant' : 'smooth') => {
    bound = index;
    nodes[index]?.scrollIntoView({ behavior, inline: 'center', block: 'nearest' });
    light(index);
  };
  const marks = heights(pieces).map((tall, index) => {
    const key = el('button', { type: 'button', class: 'mark', 'aria-label': pieces[index].title, title: pieces[index].title, on: { click: () => goTo(index) } });
    key.style.setProperty('--tall', tall);
    return key;
  });

  corridor.append(el('div', { class: 'entry' }, el('p', { class: 'lid', text: text.lid }), el('p', { class: 'walk', text: text.walk }),
    pieces.length > 0 && el('p', { class: 'count', text: text.count(pieces.length, signers(pieces)) })), ...nodes, endOf(text, openFolder));
  ruler.append(...marks);
  // A label is as deep as its words need. Where one needs more than was taken, the pieces make room for it.
  size(hanging.map((piece) => Math.max(LABEL, piece.label())));
  mark(corridor, 'aria-label', text.corridor);
  mark(ruler, 'aria-label', text.corridor);

  // A piece is drawn when the visitor comes near it, and once only.
  const coming = new IntersectionObserver((entries) => entries.filter((entry) => entry.isIntersecting).forEach((entry) => {
    coming.unobserve(entry.target);
    hanging[nodes.indexOf(entry.target)].draw();
  }), { root: corridor, rootMargin: '0px 60%' });
  // The light is on whatever crosses the middle of the view; between two pieces it stays where it was.
  const middle = new IntersectionObserver((entries) => {
    const here = entries.findLast((entry) => entry.isIntersecting);
    if (!here) return;
    const index = nodes.indexOf(here.target);
    if (bound !== null && bound !== index) return;
    bound = null;
    light(index);
  }, { root: corridor, rootMargin: '0px -49.5%' });
  nodes.forEach((node) => { coming.observe(node); middle.observe(node); });

  if (nodes.length) light(0);

  corridor.addEventListener('wheel', (event) => {
    bound = null;
    if (Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
    event.preventDefault();
    corridor.scrollLeft += event.deltaY;
  }, { passive: false });

  return {
    /** Walk `by` places along and stand before the piece there. */
    walk(by) {
      if (!nodes.length) return;
      const next = neighbour(at, by, nodes.length);
      goTo(next);
      nodes[next].focus({ preventScroll: true });
    },
    /** Stand before a piece at once: the visitor was up close to it. */
    stand(index) {
      goTo(index, 'instant');
      nodes[index].focus({ preventScroll: true });
    },
    light,
  };
}
