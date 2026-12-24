// A stage for the inbox: the real list on the stand-in page, with a small model of what the styles lay out and a clock that a
// test sets. It knows only what decides where a line is and how high the list is: how high each part is, the groups and
// drawers the styles open and shut, and what the scripts have set going.

import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { mountInbox } from '../scripts/views/inbox.js';
import { NOW } from './helpers.js';
import { page } from './standin.js';

/** The most the list is ever high, where it begins on screen, and how high a drawer's one part is (shell.css, reply.css). */
export const MOST = 668;
export const TOP = 100;
const DRAWER = 126;
/** What the styles open and shut, in ms (tokens.css, reply.css). */
const UNFOLD = { duration: 450, easing: 'cubic-bezier(.16, 1, .3, 1)' };
const DRAW = { duration: 380, easing: 'cubic-bezier(.215, .61, .355, 1)' };
const FADE = { duration: 300, easing: 'cubic-bezier(.25, .1, .25, 1)' };
const FRAME = 1000 / 60;

/** What a curve of the styles makes of the part `x` of the time. */
function eased(easing, x) {
  const curve = /cubic-bezier\(([^)]+)\)/.exec(easing);
  if (!curve) return x;
  const [x1, y1, x2, y2] = curve[1].split(',').map(Number);
  const at = (a, b, s) => 3 * (1 - s) ** 2 * s * a + 3 * (1 - s) * s * s * b + s ** 3;
  let [low, high] = [0, 1];
  for (let turn = 0; turn < 30; turn += 1) {
    const middle = (low + high) / 2;
    if (at(x1, x2, middle) < x) low = middle; else high = middle;
  }
  return at(y1, y2, low);
}

/** What an animation makes of the property `name` after `time` ms, as a number, or null where it has no say. */
function valueAt({ frames, timing }, name, time) {
  const number = (frame) => Number(/-?[\d.]+/.exec(frame[name] === 'none' ? '0' : frame[name])[0]);
  if (frames[0][name] === undefined) return null;
  const part = (time - (timing.delay ?? 0)) / timing.duration;
  if (part < 0) return timing.fill === 'backwards' ? number(frames[0]) : null;
  if (part >= 1) return timing.fill === 'forwards' ? number(frames[frames.length - 1]) : null;
  const place = eased(timing.easing, part) * (frames.length - 1);
  const [before, after] = [Math.floor(place), Math.ceil(place)].map((at) => number(frames[at]));
  return before + (after - before) * (place - Math.floor(place));
}

/** The inbox for `replies` on its stage. `calm` says that the system asks for reduced motion, `now()` what time it is. */
export function stage(t, state, { calm = false, now = () => NOW } = {}) {
  const clock = { now: 0 };
  const doc = page();
  const [folds, fades] = [new Map(), new Map()];
  Object.assign(globalThis, { document: doc, matchMedia: () => ({ matches: calm }), ResizeObserver: class { observe() {} }, getComputedStyle: (node) => ({ opacity: String(shown(node)), maxHeight: `${MOST}px` }) });
  t.after(() => { for (const name of ['document', 'matchMedia', 'ResizeObserver', 'getComputedStyle']) delete globalThis[name]; });

  /** What is under way on a node. An animation begins at the time at which it is first looked at: the clock stands still until then. */
  const running = (node) => node.played.filter((one) => one.playState === 'running').map((one) => Object.assign(one, { born: one.born ?? clock.now }));
  const says = (node, name) => running(node).map((one) => valueAt(one, name, clock.now - one.born)).findLast((value) => value !== null) ?? null;
  /** How far the styles have opened a part, or faded it in. Its way begins at the first look after it was told to, as on the page. */
  const openness = (node, open, timing, known = folds) => {
    const goal = Number(open);
    const way = known.get(node) ?? { from: goal, goal, since: -Infinity };
    const now = way.from + (way.goal - way.from) * eased(timing.easing, Math.min(1, (clock.now - way.since) / timing.duration));
    known.set(node, way.goal === goal ? way : { from: now, goal, since: clock.now });
    return now;
  };
  const sum = (nodes) => nodes.reduce((all, node) => all + high(node), 0);
  const has = (node, name) => node.classList.contains(name);
  const HIGH = {
    scroll: (node) => Math.min(MOST, says(node, 'height') ?? sum(node.children)),
    quiet: (node) => (node.hidden ? 0 : 66),
    ghosts: () => 0, hov: () => 0,
    grp: (node) => sum(node.firstElementChild.children) * openness(node, !has(node, 'shut'), UNFOLD),
    rule: (node) => Number(!has(node.parent.parent, 'first')),
    hd: (node) => (has(node, 'tall') ? 54 : 32),
    item: (node) => 30 + high(node.lastElementChild),
    dr: (node) => high(node.firstElementChild.lastElementChild) * openness(node, has(node.parent, 'open'), DRAW),
    lk: () => DRAWER,
  };
  const high = (node) => (HIGH[[...node.classes].find((name) => HIGH[name])] ?? ((one) => sum(one.children)))(node);
  const shown = (node) => says(node, 'opacity') ?? openness(node, !has(node, 'shut'), FADE, fades);
  const shift = (node) => says(node, 'transform') ?? 0;
  function topOf(node) {
    if (has(node, 'scroll')) return TOP;
    if (has(node.parent, 'ghosts')) return TOP - node.parent.parent.scrollTop + parseFloat(node.style.top);
    const start = has(node.parent, 'scroll') ? TOP - node.parent.scrollTop : topOf(node.parent);
    return start + sum(node.parent.children.slice(0, node.parent.children.indexOf(node))) + shift(node);
  }
  const make = doc.createElement;
  doc.createElement = (tag) => {
    const node = Object.assign(make(tag), { scrollTop: 0 });
    // What sticks out below, a line on its way included, can be scrolled to.
    const lowest = () => Math.max(0, ...node.querySelectorAll('.grp:not(.shut) :is(.hd, .item)').map((line) => topOf(line) + high(line))) - TOP + node.scrollTop;
    return Object.defineProperties(node, {
      clientHeight: { get: () => Math.round(high(node)) },
      scrollHeight: { get: () => Math.round(Math.max(high(node), lowest())) },
      box: { get: () => (node.isConnected ? { left: 0, width: 392, top: topOf(node), height: high(node) } : null), set() {} },
      offsetHeight: { get: () => Math.round(high(node)) },
      offsetTop: { get: () => 0 },
    });
  };

  const root = doc.createElement('div');
  doc.body.append(root);
  const store = createStore(state);
  const update = mountInbox(root, store, now);
  const text = stringsFor('en');
  store.subscribe((next, before) => update(next, text, before));
  update(store.get(), text, null);
  const scroll = root.querySelector('.scroll');
  const all = () => [scroll, ...scroll.querySelectorAll('.grp, .hd, .item')];
  /** Let `ms` go by, frame by frame, with a look at each. What has come to its end by then is over. */
  const run = async (ms, look = () => {}) => {
    const end = clock.now + ms;
    all().forEach(running);
    look(0);
    for (let frame = 1; clock.now < end; frame += 1) {
      clock.now += FRAME;
      for (const one of all().flatMap(running)) if (clock.now - one.born >= (one.timing.delay ?? 0) + one.timing.duration) one.finish();
      await new Promise((done) => { setImmediate(done); });
      look(frame);
    }
  };
  return { root, scroll, store, run, high: () => high(scroll), top: (node) => node.getBoundingClientRect().top, shown, lines: () => scroll.querySelectorAll('.grp:not(.shut) :is(.hd, .item)'), ghosts: () => scroll.querySelector('.ghosts').children };
}

/**
 * `count` conversations of an app with `said` replies each, the first `lately` of them from the last day, the newest of all
 * `ago` seconds old, and the newest `unread` of each unread.
 */
export const talks = (app, count, { ago = 0, lately = 3, said = 1, unread = 0 } = {}) => Array.from({ length: count }, (_, at) => Array.from({ length: said }, (__, nth) => ({
  id: `${app}-${at}-${nth}`, app, thread: `${app}-${at}`, at: NOW - ago - (at < lately ? 600 * (at + 1) : 86400 * (1 + (at * 5) / count)) - nth * 60, unread: nth < unread, title: `${app} ${at}`, body: `words ${app} ${at} ${nth}`, full: null, agent: null,
}))).flat();
