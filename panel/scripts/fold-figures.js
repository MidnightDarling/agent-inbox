// The apps' figures on their way between the app bar and their seats in the compact row. Each is one figure all the way: it
// rides over the panel, while the bar and the row keep its two places free, and its badge hangs on behind it.

import { played, px } from './feel.js';
import { FRAME, at, midway, sprung, swinging, towed } from './physics.js';

/** A figure slides under its seat and then hops into it. On the way back it drops first and then slides to its tab. */
const FIGURE = {
  fold: { x: { pull: 235, drag: 27 }, y: { pull: 135, drag: 15 } },
  open: { x: { pull: 95, drag: 17 }, y: { pull: 165, drag: 18.5 } },
};
/** A badge is lighter than its figure and hangs on a softer spring. */
const CHARM = { pull: 640, drag: 19 };
/** Seconds between two figures that set out. */
const APART = 0.024;
/** How long after it has set out a figure begins to change its look, and for how long it does. */
const CHANGE = { after: 0.04, lasts: 0.17 };
/** A badge that only one end has comes out of its figure after a while, or goes into it at once. */
const POP = { pull: 420, drag: 24, wait: 0.2 };
/** When the bellows lands everyone in the row is shaken a little, one after the other. */
const SHAKE = { knock: -3.6, beats: 4.4, fade: 0.11 };

/**
 * A copy of a look to ride in. A mark owes its size, its colour and whether it is dimmed to the tab it stands in, and keeps
 * them when it leaves.
 */
function worn({ look, kept }) {
  const copy = look.cloneNode(true);
  copy.classList.add('worn');
  // A figure that is just letting go of its light (feel.js) rides without it: the copy would never go out.
  for (const light of copy.querySelectorAll('.afterglow')) light.remove();
  if (!kept) return copy;
  Object.assign(copy.style, { width: kept.width, height: kept.height });
  copy.style.setProperty('--full', kept.opacity);
  copy.classList.toggle('chosen', kept.chosen);
  return copy;
}

/**
 * Something that rides over the panel, moved by frames of its place, of how it is turned (in degrees) and of its size. It is
 * one thing to draw, whatever it wears.
 */
function ride(layer, looks, { x, y, turn = [0], size = [1] }) {
  const node = document.createElement('span');
  node.className = 'rider';
  node.append(...looks);
  layer.append(node);
  const frames = Array.from({ length: Math.max(x.length, y.length, turn.length, size.length) }, (_, frame) => ({
    transform: `translate(${px(at(x, frame))}, ${px(at(y, frame))}) rotate(${at(turn, frame).toFixed(2)}deg) scale(${at(size, frame).toFixed(3)})`,
  }));
  return { node, move: played(node, frames, { fill: 'forwards' }) };
}

/** How far a figure has changed from the look it sets out in to the one it arrives in, frame by frame, from `begun` on. */
function changing(begun, wait) {
  const frames = Array.from({ length: Math.ceil((wait + CHANGE.after + CHANGE.lasts) / FRAME) }, (_, frame) => {
    const part = Math.max(0, (frame * FRAME - wait - CHANGE.after) / CHANGE.lasts);
    return begun + (1 - begun) * part * part * (3 - 2 * part);
  });
  return [...frames, 1];
}

/** How far a badge stands off the middle of its figure. */
const off = ({ at: figure, badgeAt: badge }) => ({ x: badge.x - figure.x, y: badge.y - figure.y });

/**
 * The badge that hangs on a figure whose way is `x` and `y`, or null where neither end has one. It leans by as much as it
 * lags behind. The two ends' badges differ by a hair, so it is the one of the far end all the way.
 */
function hang(layer, { from, to, wait, was, springs, x, y }) {
  if (!from.badge && !to.badge) return null;
  // Where only one end has a badge it keeps the place it has there.
  const [start, end] = [from.badge ? from : to, to.badge ? to : from].map(off);
  const [bx, by] = [['x', x], ['y', y]].map(([way, led]) => {
    const stands = sprung({ from: start[way], to: end[way], ...springs.x, wait });
    return towed(led, stands, { from: led[0] + start[way], ...was?.[way], ...CHARM });
  });
  const turn = bx.map((place, frame) => Math.max(-22, Math.min(22, (at(x, frame) + end.x - place) * 2.1)));
  const grown = { from: from.badge ? 1 : 0, to: to.badge ? 1 : 0, ...POP, wait: from.badge ? 0 : POP.wait };
  const size = from.badge && to.badge ? [1] : sprung(grown).map((by) => Math.max(0, by));
  const { move } = ride(layer, [worn({ look: to.badge ?? from.badge })], { x: bx, y: by, turn, size });
  return { move, where: (time) => ({ x: midway(bx, time), y: midway(by, time) }) };
}

/** Send one figure on its way from `from` to `to`. `was` is where it is and how fast it goes when it is turned round. */
function send(layer, { mark, seat, folding, order, lands, was }) {
  const [from, to] = folding ? [mark, seat] : [seat, mark];
  const springs = FIGURE[folding ? 'fold' : 'open'];
  const wait = was ? 0 : 0.012 + order * APART;
  const [x, y] = ['x', 'y'].map((way) => sprung({ from: from.at[way], to: to.at[way], ...was?.[way], ...springs[way], wait }));
  const shake = folding ? swinging({ ...SHAKE, wait: lands + order * 0.022 }) : [0];
  const shaken = Array.from({ length: Math.max(y.length, shake.length) }, (_, frame) => at(y, frame) + at(shake, frame));
  const { node, move } = ride(layer, [worn(from), worn(to)], { x, y: shaken, turn: shake.map((by) => by * (order % 2 ? 1.6 : -1.6)) });
  const looks = changing(was ? 1 - was.worn : 0, wait);
  const change = played(node, looks.map((part) => ({ '--worn': part.toFixed(3) })), { fill: 'forwards' });
  const charm = hang(layer, { from, to, wait, was: was?.charm, springs, x, y });
  return {
    moves: [move, change, ...(charm ? [charm.move] : [])],
    where: (time) => ({ x: midway(x, time), y: midway(y, time), worn: midway(looks, time).from, charm: charm?.where(time) }),
  };
}

/**
 * Send every figure on its way over `dock`: into the row when `folding`, else back to the app bar. `marks` and `seats` are its
 * two places, one of each for every app: the `look` it has there and what that owes to its place (`kept`), its `badge` or
 * null, and the middle of both (`at`, `badgeAt`), counted from the dock's upper left. `lands` is when the bellows does, in
 * seconds. `was` is what `where` said when the fold was turned round. Answers the layer they ride in, what moves, and `where`
 * everyone is.
 */
export function sendFigures(dock, { marks, seats, folding, lands, was }) {
  const layer = document.createElement('div');
  layer.className = 'riders';
  layer.setAttribute('aria-hidden', 'true');
  dock.append(layer);
  // Into the row the first one leads; on the way out the last one leaves first.
  const turn = (index) => (folding ? index : seats.length - 1 - index);
  const sent = seats.map((seat, index) => send(layer, { mark: marks[index], seat, folding, order: turn(index), lands, was: was?.[index] }));
  return { layer, moves: sent.flatMap((one) => one.moves), where: (time) => sent.map((one) => one.where(time)) };
}
