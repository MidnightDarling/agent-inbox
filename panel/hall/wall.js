// The corridor: every piece on one line of sight, the light on the one in the middle of the view.

import { el, mark } from '../scripts/dom.js';
import { CELL, painter } from '../wake/draw.js';
import { cellsOf } from '../wake/score.js';
import { heights, neighbour, settled, shown, signed, signers } from './model.js';

/** How deep a piece's label is taken to reach under it before it can be measured, in px. */
const LABEL = 75;
/** How long the corridor's size has to stay as it is before the pieces are hung again, in ms. */
const STAYS = 150;
const inkOf = (node) => getComputedStyle(node).getPropertyValue('--ink').trim();

function hang(piece, text, stepUp) {
  const canvas = el('canvas', { 'aria-hidden': 'true' });
  const view = el('span', { class: 'view' }, canvas);
  let drawn = false;
  const paint = () => painter(canvas, piece, inkOf(node)).whole(cellsOf(piece.frames[0].lines, piece.wide));
  const tag = el('span', { class: 'tag' }, el('span', { text: piece.title }), el('span', { class: 'who', text: signed(piece, text) }),
    Boolean(piece.date) && el('time', { class: 'when', datetime: piece.date, text: piece.date }));
  const node = el('button', { type: 'button', class: 'piece', 'data-palette': piece.palette || 'bone', on: { click: stepUp } }, view, tag);
  return {
    node,
    /** Hang the piece with lines of `line` px. Of its height `most` px are shown: all of it, if nothing is said. */
    size(line, most = Infinity) {
      const tall = piece.rows * line;
      canvas.style.width = `${piece.cols * CELL * line}px`;
      canvas.style.height = `${tall}px`;
      view.style.height = `${Math.min(tall, most)}px`;
      node.classList.toggle('cut', tall > most);
    },
    /** How deep the label reaches under the piece, in px. */
    label: () => tag.getBoundingClientRect().bottom - view.getBoundingClientRect().bottom,
    draw() {
      drawn = true;
      paint();
    },
    /** Draw the piece once more, at the size it has now, if it was drawn before. */
    again() {
      if (drawn) paint();
    },
  };
}

/** Hangs the pieces at the size the corridor has room for now, every label included. */
function fit(corridor, pieces, hanging) {
  const height = corridor.clientHeight;
  const depths = (line) => {
    hanging.forEach((piece) => piece.size(line));
    return hanging.map((piece) => Math.max(LABEL, piece.label()));
  };
  // A label is as deep as its words need. Where one needs more than was taken, the pieces make room for it.
  const line = settled(pieces, height, LABEL, depths);
  // No piece is made smaller than the smallest line. One still too tall for its label to have a place is seen from its top.
  const labels = depths(line);
  hanging.forEach((piece, at) => piece.size(line, shown(pieces[at].rows, line, height, labels[at])));
}

/**
 * Hangs the pieces now, and again whenever the corridor has a new height that stays: the hall is given the whole
 * screen a moment after it opens. Pieces already drawn are drawn again. `standing()` is the piece the visitor is at.
 */
function keepFitted(corridor, pieces, hanging, standing) {
  fit(corridor, pieces, hanging);
  const centre = (node) => node.getBoundingClientRect().left + node.getBoundingClientRect().width / 2;
  let fitted = corridor.clientHeight;
  let waiting = null;
  new ResizeObserver(() => {
    clearTimeout(waiting);
    waiting = setTimeout(() => {
      // Hidden behind a piece seen up close, the corridor has no height to hang anything in.
      if (!corridor.clientHeight || corridor.clientHeight === fitted) return;
      fitted = corridor.clientHeight;
      // A visitor who has walked stays before the piece they stand at; one still at the entrance stays there.
      const node = corridor.scrollLeft > 0 ? standing() : null;
      const stood = node ? centre(node) : 0;
      fit(corridor, pieces, hanging);
      hanging.forEach((piece) => piece.again());
      if (node) corridor.scrollLeft += centre(node) - stood;
    }, STAYS);
  }).observe(corridor);
}

const endOf = (text, openFolder) => el('div', { class: 'open' }, el('p', { class: 'lid', text: text.open }),
  el('p', { class: 'walk', text: text.openFor }), el('button', { type: 'button', class: 'text-key', text: text.folder, on: { click: openFolder } }));

/** Fills the corridor and its ruler. `stepUp(index)` is called for the piece the visitor goes up to. */
export function mountWall(corridor, ruler, { pieces, text, still, stepUp, openFolder }) {
  const hanging = pieces.map((piece, index) => hang(piece, text, () => stepUp(index)));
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
  keepFitted(corridor, pieces, hanging, () => nodes[at]);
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
