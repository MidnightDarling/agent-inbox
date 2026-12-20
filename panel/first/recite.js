// Saying the poem on the page. Each line stands there first as its own shape in the field's characters, and
// becomes its words a character at a time; the page follows the line being said. Once the last line is said
// and the page has come to rest, nothing here draws any more.

import { el } from '../scripts/dom.js';
import { LETTERS, SIGNS, noise } from './field.js';
import { arrived, isApart, next, score, whole } from './pace.js';

/** Where on the page the line being said stands, from the top, while reciting and once the poem rests. */
const READ = .56;
const REST = .9;
/** How many characters ahead of the words are still turning, and how long each turn lasts, in ms. */
const HEAD = 3;
const TURN = 70;
/** How quickly the page catches up with the line, in ms; the longest step of time taken at once. */
const FOLLOW = 260;
const STEP = 64;

const TAGS = { title: 'h1', dedication: 'p', line: 'p', signature: 'p' };

/** The page's elements for the poem: one for each stanza, and in it one for each line. */
function build(root, parts) {
  const stanzas = [];
  const rows = parts.map((part, at) => {
    if (part.first) {
      if (at && part.kind !== parts[at - 1].kind && part.kind !== 'dedication') root.append(el('hr', { class: 'rule' }));
      stanzas.push(root.appendChild(el(TAGS[part.kind], { class: `st ${part.kind === 'line' ? '' : part.kind}`.trim() })));
    }
    const signs = part.kind === 'title' ? LETTERS : SIGNS;
    const shape = noise(part.text, 1000 + at, signs);
    const row = { said: el('span', { class: 'said' }), head: el('span', { class: 'head', 'aria-hidden': 'true' }), rest: el('span', { 'aria-hidden': 'true', text: shape }) };
    const node = stanzas.at(-1).appendChild(el('span', { class: 'ln' }, row.said, row.head, row.rest));
    return { ...row, node, signs, shape, shown: -1 };
  });
  return { stanzas, rows };
}

/** Show `count` characters of a line as said; the next few are still turning, the rest is its shape. */
function show(row, text, count, turn) {
  if (count === row.shown && (count === 0 || count >= text.length)) return row;
  const ahead = count > 0 && count < text.length ? Math.min(HEAD, text.length - count) : 0;
  row.said.textContent = text.slice(0, count);
  row.head.textContent = ahead ? noise(text.slice(count, count + ahead), turn, row.signs) : '';
  row.rest.textContent = count >= text.length ? '' : row.shape.slice(count + ahead);
  return { ...row, shown: count };
}

/**
 * The function that puts the light on a stanza: it is the one being said, those before it were said, and the
 * poem's closing stanza keeps its light. `turned` is called when the light comes to the line that stands apart.
 */
function lighter(root, stanzas, parts, turned) {
  const closing = parts.findLast((part) => part.kind === 'line').stanza;
  let lit = -1;
  return (stanza) => {
    if (stanza === lit) return;
    for (let index = Math.max(0, lit); index <= stanza; index += 1) {
      stanzas[index].classList.toggle('now', index === stanza && stanza !== closing);
      stanzas[index].classList.toggle('kept', index === closing);
      stanzas[index].classList.toggle('past', index < stanza);
    }
    lit = stanza;
    const turning = stanza < closing && isApart(parts, stanza);
    root.classList.toggle('turn', turning);
    if (turning) turned();
  };
}

/**
 * The function that moves the page towards a line, `passed` ms after the last move (null goes there at once),
 * so that the line stands `read` of the way down. It answers whether there is still some way to go, and calls
 * `titleGone` once, when the title has left the page at the top.
 */
function follower(scroller, title, titleGone) {
  let [at, gone] = [0, false];
  return (node, passed, read) => {
    const most = scroller.scrollHeight - scroller.clientHeight;
    const target = Math.max(0, Math.min(most, node.offsetTop + node.offsetHeight / 2 - scroller.clientHeight * read));
    at += (target - at) * (passed === null ? 1 : 1 - Math.exp(-passed / FOLLOW));
    scroller.scrollTop = at;
    if (!gone && at > title.offsetTop + title.offsetHeight) {
      gone = true;
      titleGone();
    }
    return Math.abs(target - at) > .5;
  };
}

/** The function that draws every line as far as it has been said at `clock`, and answers the line being said. */
function painter(built, parts, times, light) {
  let rows = built.rows;
  let first = 0;
  return (clock, now) => {
    const turn = Math.floor(now / TURN);
    let started = -1;
    rows = rows.map((row, index) => {
      if (index < first || times[index].at > clock) return row;
      started = index;
      return show(row, parts[index].text, arrived(parts[index].text, times[index], clock), turn);
    });
    while (first < rows.length && rows[first].shown >= parts[first].text.length) first += 1;
    if (started >= 0) light(parts[started].stanza);
    return rows[Math.max(started, first - 1, 0)].node;
  };
}

/**
 * Bring the poem to the page. `scroller` is the part of the page it moves in, `root` holds its lines.
 * `titleGone` is called once, when the poem's title has left the page at the top; `turned` when the poem turns.
 */
export function mountPoem(scroller, root, parts, { titleGone, turned }) {
  const built = build(root, parts);
  const times = score(parts);
  const end = whole(times);
  const paint = painter(built, parts, times, lighter(root, built.stanzas, parts, turned));
  const follow = follower(scroller, built.stanzas[0], titleGone);
  let [clock, last, until, running, read, said] = [0, 0, 0, false, READ, null];
  const rested = new Promise((resolve) => { said = resolve; });

  function frame(now) {
    const passed = Math.min(STEP, now - (last || now));
    last = now;
    clock = Math.min(end, clock + passed);
    const moving = follow(paint(clock, now), passed, read);
    if (clock >= end) said();
    if (clock < end || moving || now < until) requestAnimationFrame(frame);
    else running = false;
  }
  function run() {
    if (running) return;
    [running, last] = [true, 0];
    requestAnimationFrame(frame);
  }
  return {
    rested,
    /** Start saying the poem. */
    recite: run,
    /** The whole poem at once, from its top: for when nothing is to move. */
    lay() {
      paint(end, 0);
      scroller.scrollTop = 0;
      titleGone();
      said();
    },
    /** Finish the stanza being said and start the next one. */
    advance() { clock = Math.max(clock, next(parts, times, clock)); },
    /** Everything has been said. */
    finish() { clock = end; },
    /** The poem rests lower on the page from now on. Keep following for `ms`, while the page around it changes. */
    settle(ms) {
      [read, until] = [REST, performance.now() + ms];
      run();
    },
  };
}
