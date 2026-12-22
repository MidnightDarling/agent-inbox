// How the panel gets from one of its two shapes into the other, as one thing made of parts that weigh something. The body folds
// up line by line, from the lowest, or is let down again; the app bar is pushed up into the header; the figures take their
// seats in the row, or go back; and what lands gives a little.

import { played, px } from './feel.js';
import { sendFigures } from './fold-figures.js';
import { facesUp, pleated } from './fold-pleats.js';
import { FRAME, bellows, midway, sprung, swinging } from './physics.js';

/** The row's height, in px (fold.css). */
const ROW = 44;
/** What folds as one line, in each of the views, and what of it lies on the panel's bare ground. */
export const LINES = '.view.on :is(.grp:not(.shut) :is(.rule, .hd, .item), .uitem, .sect-head, .line, .sfoot)';
const BARE = '.hd, .item';
/** How the panel's width, and the header and the app bar, are held. */
const WIDE = { fold: { pull: 150, drag: 22.5 }, open: { pull: 190, drag: 25 } };
const LID = { fold: { pull: 120, drag: 21 }, open: { pull: 170, drag: 20 } };
/** How the empty seats come into sight, a moment before the figures take them. */
const SEATS = { duration: 240, delay: 60, easing: 'ease', fill: 'backwards' };
/** For how many frames the lines still give after the bellows has come to rest open. */
const RESTING = 20;

/**
 * A size in whole px. Every part of the panel lies below or beside one that changes its size: at a fraction of a px each of
 * them would come to lie between two dots of the screen, and the web engine would draw it anew in every frame.
 */
const whole = (length) => `${Math.round(length)}px`;

/** The fold each panel is on, if it has not ended: how to call it off, and where its parts are. */
const under = new WeakMap();

const middle = (node, dock) => {
  const [box, around] = [node.getBoundingClientRect(), dock.getBoundingClientRect()];
  return { x: box.left + box.width / 2 - around.left, y: box.top + box.height / 2 - around.top };
};

/** One end of a figure's way: what it looks like there, and where it and its badge are. */
const place = (look, badge, dock) => ({ look, badge, at: middle(look, dock), badgeAt: badge && middle(badge, dock) });

/** The open panel as it lies: how large its parts are, its lines from top to bottom, and the apps' marks on the app bar. */
function layOut({ shell, dock, rail, bar, fold }) {
  const body = fold.getBoundingClientRect();
  const port = (fold.querySelector('.view.on .scroll') ?? fold).getBoundingClientRect();
  const lines = [...fold.querySelectorAll(LINES)]
    .map((node) => ({ node, box: node.getBoundingClientRect() }))
    .filter(({ box }) => box.height > 0 && box.bottom > port.top && box.top < port.bottom)
    .map(({ node, box }) => ({ node, top: box.top - body.top, height: box.height, bare: node.matches(BARE) }));
  // The first tab stands for every app at once, and has no seat in the row. In the setup view there is no app bar.
  const tabs = bar.offsetHeight ? [...bar.querySelectorAll('.ntab')].slice(1) : [];
  const marks = tabs.map((tab) => {
    const look = tab.querySelector('.mark');
    const { width, height, opacity } = getComputedStyle(look);
    return { ...place(look, tab.querySelector('.nb'), dock), kept: { width, height, opacity, chosen: tab.classList.contains('on') } };
  });
  return { wide: shell.offsetWidth, rail: parseFloat(getComputedStyle(rail).height), bar: bar.offsetHeight, body: body.height, lines, marks };
}

const badgeOf = (seat) => {
  const badge = seat.querySelector('.tb');
  return badge.classList.contains('none') ? null : badge;
};

/** The row as it stands. */
const rowNow = ({ shell, dock, tally }) => ({
  wide: shell.offsetWidth,
  seats: [...tally.querySelectorAll('.ti')].map((seat) => place(seat.querySelector('.tf'), badgeOf(seat), dock)),
});

/**
 * How much narrower the row will be, in px, once its window keys have shrunk back to lights. They are still as wide as the
 * pointer made them when the panel is folded with one of them.
 */
function yetToShrink(shell) {
  // Only the window keys: a badge's digits change width too, but a badge lies on its figure and takes no room in the row.
  return shell.getAnimations({ subtree: true })
    .filter((moving) => moving.transitionProperty === 'width' && moving.effect.target.classList.contains('light'))
    .reduce((sum, moving) => {
      const [from, to] = moving.effect.getKeyframes().map((frame) => parseFloat(frame.width));
      return sum + (from - to);
    }, 0);
}

/** The row as it will stand once the panel has folded: it hangs from the dock's right end, and its seats are still on their way there. */
function rowToBe({ shell, dock, tally }) {
  const wide = shell.offsetWidth - yetToShrink(shell);
  const seats = [...tally.querySelectorAll('.ti')].map((node) => {
    let x = dock.offsetWidth - wide + node.offsetWidth / 2;
    for (let part = node; part && part !== shell; part = part.offsetParent) x += part.offsetLeft;
    const badge = badgeOf(node);
    const off = badge && { x: badge.offsetLeft + (badge.offsetWidth - node.offsetWidth) / 2, y: badge.offsetTop + (badge.offsetHeight - node.offsetHeight) / 2 };
    return { look: node.querySelector('.tf'), badge, at: { x, y: ROW / 2 }, badgeAt: off && { x: x + off.x, y: ROW / 2 + off.y } };
  });
  return { wide, seats };
}

/** Let one line turn when it is its turn, and with it the sheet of ground over it, into which it fades (fold-move.css). */
function turnLine({ node }, index, { from, looks, fades }) {
  const delay = from * FRAME * 1000;
  node.classList.toggle('up', facesUp(index));
  return [played(node, looks, { delay }), played(node, fades, { delay, pseudoElement: '::after' })];
}

/**
 * Give a part that folds away its height at each frame; the styles keep it open to it (fold-move.css). Folded, it is held shut
 * until all the others are there. Opened, it is let go as soon as it has its height, and is as high as what it holds.
 */
function hold(part, heights, folding) {
  part.classList.add('held');
  const sizes = heights.map((height) => whole(Math.max(0, height)));
  let there = sizes.length - 1;
  while (there > 0 && sizes[there - 1] === sizes[there]) there -= 1;
  return played(part, sizes.slice(0, there + 1).map((height) => ({ height })), folding ? { fill: 'forwards' } : {});
}

/** Let the parts glide from one shape into the other: the lines and the body, the panel's width, the header and the app bar. */
function moveParts({ shell, rail, bar, fold }, { open, row, was, folding, shut }) {
  const way = folding ? 'fold' : 'open';
  const { turns, high } = pleated(open, shut, folding);
  const glide = (key, from, to, kind) => sprung({ ...(folding ? { from, to } : { from: to, to: from }), ...was?.[key], ...kind[way] });
  const runs = { shut, wide: glide('wide', open.wide, row.wide, WIDE), rail: glide('rail', open.rail, ROW, LID), bar: glide('bar', open.bar, 0, LID) };
  const moves = [
    hold(fold, high, folding),
    ...turns.flatMap((turn, index) => (turn ? turnLine(open.lines[index], index, turn) : [])),
    played(shell, runs.wide.map((width) => ({ width: whole(width) }))),
    played(rail, runs.rail.map((height) => ({ height: whole(height) }))),
  ];
  if (open.bar) {
    // The list pushes the app bar up into the header, or lets it out again.
    const pushed = (height) => ({ transform: `translateY(${px(height - open.bar)})`, opacity: Math.min(1, Math.max(0, height / open.bar)) ** 1.6 });
    moves.push(hold(bar, runs.bar, folding), played(bar.firstElementChild, runs.bar.map(pushed)));
  }
  return { moves, where: (time) => Object.fromEntries(Object.entries(runs).map(([key, frames]) => [key, midway(frames, time)])) };
}

/** Folded, the panel lands and gives, the harder the faster it came. It hangs from its upper edge, and the row is `wide` px. */
function land(dock, wide, lands, speed) {
  const give = swinging({ knock: Math.min(0.07, 0.02 * speed), beats: 3.7, fade: 0.14, wait: lands - FRAME });
  return played(dock, give.map((by) => ({ transform: `scale(${(1 + by * 0.3).toFixed(4)}, ${(1 - by).toFixed(4)})`, transformOrigin: `calc(100% - ${px(wide / 2)}) 0` })));
}

/**
 * To be called before the panel takes its other shape: where everything is now. A fold that is still under way is called off,
 * and what is on its way goes on from there.
 */
export function begin(parts, folding) {
  const before = under.get(parts.shell);
  const was = before?.where() ?? null;
  before?.stop();
  return folding ? { was, open: layOut(parts) } : { was, row: rowNow(parts) };
}

/** Bring a panel that is still on its way to rest in its new shape at once. */
export const rest = ({ shell }) => under.get(shell)?.stop();

/** Move the panel into the shape it has just taken, from what `begin` found. */
export function carryOut(parts, folding, begun) {
  const { shell, dock, tally } = parts;
  const { was, open = layOut(parts), row = rowToBe(parts) } = begun;
  const { frames, landing } = bellows(was?.shut ?? { from: Number(!folding), speed: 0 }, folding);
  const lands = (frames.length - 1) * FRAME;
  const shut = folding ? frames : [...frames, ...Array.from({ length: RESTING }, () => 0)];
  const body = moveParts(parts, { open, row, was, folding, shut });
  const figures = open.marks.length === row.seats.length && row.seats.length ? sendFigures(dock, { marks: open.marks, seats: row.seats, folding, lands, was: was?.figures }) : null;
  const seated = figures && folding ? [tally.animate([{ opacity: 0 }, { opacity: 1 }], SEATS)] : [];
  const moves = [...body.moves, ...(figures?.moves ?? []), ...seated, ...(folding ? [land(dock, row.wide, lands, landing)] : [])];
  shell.classList.toggle('riding', Boolean(figures));
  // A number that came along with its figure is the same number, and is not read out anew (tally.css).
  shell.classList.toggle('brought', folding && Boolean(figures));
  const stop = () => {
    for (const move of moves) move.cancel();
    for (const { node } of open.lines) node.classList.remove('up');
    for (const part of [parts.bar, parts.fold]) part.classList.remove('held');
    figures?.layer.remove();
    // All of this is so before the styles may move anything again: they would else shut before everyone's eyes what is shut already.
    void shell.offsetWidth;
    shell.classList.remove('turning', 'riding');
    under.delete(shell);
  };
  const where = () => {
    // Once all of them have ended, and nobody has cleared up yet, everyone is where they were going.
    const time = (moves.find((move) => move.playState !== 'finished')?.currentTime ?? Infinity) / 1000;
    return { ...body.where(time), figures: figures?.where(time) };
  };
  under.set(shell, { stop, where });
  // What is called off never finishes: whoever called it off has cleared up.
  Promise.all(moves.map((move) => move.finished)).then(stop, () => {});
}
