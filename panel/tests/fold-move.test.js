// Folding and opening the panel as it is carried out: what moves, from where to where, and that nothing is left behind.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';

import { LINES, begin, carryOut, rest } from '../scripts/fold-move.js';
import { mountFrame } from '../scripts/frame.js';
import { stringsFor } from '../scripts/strings.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const FULL = 392;
const ROW = 254;

const made = (tag, name, box, more = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), { className: name, box, offsetWidth: box?.width ?? 0, offsetHeight: box?.height ?? 0, offsetLeft: 0, offsetTop: 0, offsetParent: null }, more);
  node.append(...children);
  return node;
};
const square = (left, top, size) => ({ left, top, width: size, height: size });

/** One app's tab on the app bar, and its seat in the row, each with a badge where `tabs` and `seats` say so. */
function app(at, { tabs, seats }) {
  const x = 100 + at * 60;
  const tab = made('button', at ? 'ntab' : 'ntab on', square(x, 66, 36), {}, made('span', 'mark', square(x + 9, 75, 18)), ...(tabs[at] ? [made('span', 'nb', square(x + 23, 68, 14))] : []));
  const seat = made('button', 'ti', square(145 + at * 35, 7, 30), { offsetLeft: 7 + at * 35, offsetTop: 7 },
    made('span', 'tf', square(150 + at * 35, 12, 20)), made('span', seats[at] ? 'tb' : 'tb none', square(166 + at * 35, 4, 13), { offsetLeft: 21, offsetTop: -3 }));
  return { tab, seat };
}

/**
 * An open panel with an app bar and four lines, on a stand-in page. `unread` says which apps have something unread, `seats` the
 * same of the row where it differs, and `bar: false` is the setup view, which has no app bar.
 */
function panel(t, { unread = [true, true, false], seats = unread, bar = true } = {}) {
  globalThis.document = page();
  globalThis.getComputedStyle = (node) => ({ width: `${node.box?.width}px`, height: `${node.box?.height}px`, opacity: node.style.opacity ?? '1' });
  t.after(() => { delete globalThis.document; delete globalThis.getComputedStyle; });
  const apps = unread.map((_, at) => app(at, { tabs: unread, seats }));
  const lines = [[115, 32], [147, 30], [177, 32], [209, 30]].map(([top, height], at) => made('div', at % 2 ? 'item' : 'hd', { left: 0, top, width: FULL, height }));
  const parts = {
    rail: made('header', 'rail', { left: 0, top: 0, width: FULL, height: 52 }),
    tally: made('div', 'tally', null, {}, ...apps.map(({ seat }) => seat)),
    bar: made('div', 'fold-y', bar ? { left: 0, top: 53, width: FULL, height: 62 } : null, {}, made('div', '', null, {}, made('button', 'ntab', null), ...apps.map(({ tab }) => tab))),
    fold: made('div', 'fold-y', { left: 0, top: 115, width: FULL, height: 134 }, {}, made('section', 'view on', null, {}, made('div', 'grp', null, {}, ...lines))),
  };
  parts.shell = made('main', 'shell', null, {}, parts.rail, parts.tally, parts.bar, parts.fold);
  Object.defineProperty(parts.shell, 'offsetWidth', { get: () => (parts.shell.classList.contains('small') ? ROW : FULL) });
  parts.shell.getAnimations = () => [];
  parts.dock = made('div', 'dock', { left: 0, top: 0, width: FULL, height: 249 }, {}, parts.shell);
  document.body.append(parts.dock);
  return { parts, lines };
}

/** Everything that was asked to move and has neither ended nor been called off. */
const running = (node) => [node, ...node.querySelectorAll('div, span, main, header, button')].flatMap((one) => one.played).filter((one) => one.playState === 'running');

/** Fold the panel or open it, as fold.js does. */
function turn({ parts }, folding) {
  const begun = begin(parts, folding);
  parts.shell.classList.add('turning');
  parts.shell.classList.toggle('small', folding);
  parts.shell.classList.toggle('tells', folding);
  carryOut(parts, folding, begun);
  return begun;
}

const settled = () => new Promise((done) => { setTimeout(done, 0); });
const finish = async (node) => { for (const one of running(node)) one.finish(); await settled(); };
const classes = (node) => [...node.classes].sort().join(' ');
/** The run of one size through the last animation of a part. */
const sizes = (part, name = 'height') => part.played[part.played.length - 1].frames.map((frame) => parseFloat(frame[name]));
const widths = ({ parts }) => sizes(parts.shell, 'width');
const riders = ({ parts }) => [...parts.dock.querySelectorAll('.rider')];
/** Where a rider is at one of its frames, and how large. */
const place = (rider, frame) => /translate\(([-\d.]+)px, ([-\d.]+)px\)/.exec(rider.played[0].frames.at(frame).transform).slice(1).map(Number);
const size = (rider, frame) => Number(/scale\(([\d.]+)\)/.exec(rider.played[0].frames.at(frame).transform)[1]);

test('folded, the panel goes from its width to that of the row, and every figure with it', async (t) => {
  const whole = panel(t);
  const { parts } = whole;
  turn(whole, true);
  assert.deepEqual([widths(whole)[0], widths(whole).pop()], [FULL, ROW]);
  assert.ok(widths(whole).every(Number.isInteger), 'at a fraction of a px the web engine draws all of it anew');
  // Three figures, and the badges of the two that have something unread.
  assert.equal(riders(whole).length, 5);
  assert.equal(parts.tally.played.length, 1, 'the empty seats come into sight for those who take them');
  // The header shrinks to the row, the app bar is pushed up into it, and what lands gives.
  assert.deepEqual([sizes(parts.rail)[0], sizes(parts.rail).pop(), sizes(parts.bar)[0], sizes(parts.bar).pop()], [52, 44, 62, 0]);
  assert.equal(parts.bar.children[0].played[0].frames.at(-1).transform, 'translateY(-62.00px)');
  assert.equal(parts.dock.played.length, 1);
  assert.ok(riders(whole)[0].played[0].frames.some(({ transform }) => !transform.includes('rotate(0.00deg)') && !transform.includes('rotate(-0.00deg)')), 'and everyone in the row is shaken');
  assert.equal(classes(parts.shell), 'brought riding shell small tells turning');
  await finish(parts.dock);
  assert.equal(parts.dock.querySelector('.riders'), null, 'nobody is left on the way');
  assert.equal(classes(parts.shell), 'brought shell small tells');
  assert.deepEqual(running(parts.dock), []);
});

test('folded, the body is held shut until everyone is there; opened, it is let go as soon as it has its height', async (t) => {
  const whole = panel(t);
  const { parts } = whole;
  turn(whole, true);
  assert.deepEqual([sizes(parts.fold)[0], sizes(parts.fold).pop(), parts.fold.played[0].timing.fill], [134, 0, 'forwards']);
  assert.deepEqual([parts.bar, parts.fold].map((part) => part.classList.contains('held')), [true, true]);
  await finish(parts.dock);
  assert.deepEqual([parts.bar, parts.fold].map((part) => part.classList.contains('held')), [false, false]);
  turn(whole, false);
  const [, opening] = parts.fold.played;
  assert.deepEqual([sizes(parts.fold)[0], sizes(parts.fold).pop(), opening.timing.fill], [0, 134, undefined]);
  // A reply that arrives then finds a body as high as what it holds, although the lines may still give.
  assert.notEqual(sizes(parts.fold).at(-2), 134);
  assert.equal(parts.dock.played.length, 1, 'what is opened does not land');
  await finish(parts.dock);
});

test('the lines turn one after the other, the lowest first, each with the sheet of ground it fades into', async (t) => {
  const whole = panel(t);
  const { parts, lines } = whole;
  turn(whole, true);
  for (const line of lines) {
    const [turns, fades] = line.played;
    assert.equal(line.played.length, 2);
    assert.deepEqual([turns.timing.pseudoElement, fades.timing.pseudoElement], [undefined, '::after']);
    assert.equal(turns.timing.delay, fades.timing.delay);
    assert.deepEqual([Object.keys(turns.frames[0]), Object.keys(fades.frames[0])], [['--off', '--flat', '--sheet'], ['--dim']]);
  }
  const waits = lines.map((line) => line.played[0].timing.delay);
  assert.ok(waits.every((wait, at) => at === 0 || wait < waits[at - 1]), `they set out after ${waits.join(', ')} ms`);
  assert.deepEqual(lines.map((line) => line.classList.contains('up')), [false, true, false, true]);
  await finish(parts.dock);
  assert.ok(lines.every((line) => !line.classList.contains('up')));
});

test('a figure sets out from its tab and arrives in its seat, and the other way round', async (t) => {
  const whole = panel(t);
  const { parts } = whole;
  const ways = () => riders(whole).slice(0, 2).map((rider) => [place(rider, 0), place(rider, -1)]);
  const [tab, itsBadge, seat, seatsBadge] = [[118, 84], [130, 75], [160, 22], [172.5, 10.5]];
  turn(whole, true);
  assert.deepEqual(ways(), [[tab, seat], [itsBadge, seatsBadge]]);
  await finish(parts.dock);
  turn(whole, false);
  assert.deepEqual(ways(), [[seat, tab], [seatsBadge, itsBadge]]);
  await finish(parts.dock);
  assert.equal(classes(parts.shell), 'shell', 'opened, no trace of the fold is left');
});

test('into the row the first figure leads, on the way out the last one, and all of them stay where they arrive', async (t) => {
  const whole = panel(t, { unread: [false, false, false] });
  const setsOut = (rider) => rider.played[0].frames.findIndex((_, frame) => place(rider, frame).some((at, way) => Math.abs(at - place(rider, 0)[way]) > 0.5));
  const order = () => riders(whole).map(setsOut);
  turn(whole, true);
  const into = order();
  assert.ok(into[0] < into[1] && into[1] < into[2], into.join(' '));
  assert.ok(riders(whole).flatMap((rider) => rider.played).every((one) => one.timing.fill === 'forwards'));
  await finish(whole.parts.dock);
  turn(whole, false);
  const out = order();
  assert.ok(out[2] < out[1] && out[1] < out[0], out.join(' '));
});

test('a figure wears the look of both its places, and changes from the first to the last', (t) => {
  const whole = panel(t);
  turn(whole, true);
  const [chosen, , other] = riders(whole);
  assert.deepEqual(chosen.children.map(classes), ['chosen mark worn', 'tf worn']);
  assert.deepEqual(other.children.map(classes), ['mark worn', 'tf worn']);
  // What a mark owes to its tab it takes along.
  const { style } = chosen.children[0];
  assert.deepEqual([style.width, style.height, style.properties.get('--full')], ['18px', '18px', '1']);
  const change = chosen.played[1].frames.map((frame) => Number(frame['--worn']));
  assert.deepEqual([change[0], change[change.length - 1]], [0, 1]);
  assert.ok(change.every((part, at) => at === 0 || part >= change[at - 1]));
});

test('a badge that only one of the two places has comes out of its figure, or goes into it', async (t) => {
  const whole = panel(t, { unread: [true, false, false], seats: [false, true, false] });
  turn(whole, true);
  const [, goes, , comes] = riders(whole);
  assert.equal(riders(whole).length, 5);
  assert.deepEqual([size(goes, 0), size(goes, -1)], [1, 0]);
  assert.deepEqual([size(comes, 0), size(comes, -1)], [0, 1]);
  assert.deepEqual(place(comes, -1), [207.5, 10.5], 'where the row has it');
  await finish(whole.parts.dock);
});

test('turned round on its way, the panel calls the fold off and goes on from where everything is', async (t) => {
  const whole = panel(t);
  const { parts } = whole;
  turn(whole, true);
  const first = running(parts.dock);
  for (const one of first) one.currentTime = 200;
  const [reached, high] = [widths(whole)[12], sizes(parts.fold)[12]];
  const sent = riders(whole).map((rider) => place(rider, 12));
  const changed = Number(riders(whole)[0].played[1].frames[12]['--worn']);
  const begun = turn(whole, false);
  assert.ok(first.every((one) => one.playState === 'idle'), 'the first fold is called off as a whole');
  assert.equal(parts.dock.querySelectorAll('.riders').length, 1, 'and its figures are off the page');
  assert.ok(begun.was.shut.from > 0 && begun.was.shut.from < 1);
  assert.equal(begun.was.figures.length, 3);
  assert.ok(Math.abs(widths(whole)[0] - reached) <= 1, `${widths(whole)[0]} is not where it was: ${reached}`);
  assert.equal(widths(whole).pop(), FULL);
  assert.ok(high < 130 && Math.abs(sizes(parts.fold)[0] - high) <= 1, `the body jumps from ${high} to ${sizes(parts.fold)[0]} px`);
  riders(whole).forEach((rider, at) => {
    const [is, wanted] = [place(rider, 0), sent[at]];
    assert.ok(Math.hypot(is[0] - wanted[0], is[1] - wanted[1]) < 0.1, `rider ${at} jumps from ${wanted} to ${is}`);
  });
  // It wears its two looks the other way round now, and is as far from each as it was.
  assert.ok(changed > 0 && changed < 1);
  assert.ok(Math.abs(Number(riders(whole)[0].played[1].frames[0]['--worn']) - (1 - changed)) < 0.002);
  await finish(parts.dock);
  assert.equal(classes(parts.shell), 'shell');
});

test('a fold that has ended before anyone could clear up has ended: the next one begins where it led', async (t) => {
  const whole = panel(t);
  turn(whole, true);
  for (const one of running(whole.parts.dock)) one.finish();
  const { was } = begin(whole.parts, false);
  assert.deepEqual([was.shut.from, was.wide.from, was.figures[0].x.from], [1, ROW, 160]);
});

test('a figure that is just letting go of its light rides without it', (t) => {
  const whole = panel(t);
  const seat = whole.parts.tally.querySelector('.tf');
  seat.append(made('span', 'g3 off', null), made('span', 'g3 afterglow', null));
  turn(whole, true);
  assert.deepEqual(riders(whole)[0].children[1].children.map(classes), ['g3 off']);
  assert.equal(seat.children.length, 2, 'the row keeps its own');
});

test('brought to rest on its way, the panel has its new shape at once and nothing of the fold is left', async (t) => {
  const whole = panel(t);
  const { parts, lines } = whole;
  rest(parts);
  turn(whole, true);
  rest(parts);
  assert.deepEqual(running(parts.dock), []);
  assert.equal(parts.dock.querySelector('.riders'), null);
  assert.equal(classes(parts.shell), 'brought shell small tells');
  assert.ok(lines.every((line) => !line.classList.contains('up')));
  assert.equal(begin(parts, false).was, null, 'the next fold does not go on from this one');
});

test('folded with a window key under the pointer, the panel goes to the width it will have once the keys are lights again', (t) => {
  // The three keys are 24 px each under the pointer and shrink to 7 px meanwhile. A badge that gains a digit takes no room in the row.
  const whole = panel(t);
  const changing = (from, to, kind) => ({ transitionProperty: 'width', effect: { target: { classList: { contains: (name) => name === kind } }, getKeyframes: () => [{ width: `${from}px` }, { width: `${to}px` }] } });
  whole.parts.shell.getAnimations = () => [changing(24, 7, 'light'), changing(24, 7, 'light'), changing(24, 7, 'light'), changing(0, 6, 'td')];
  turn(whole, true);
  assert.equal(widths(whole).pop(), ROW - 51);
});

test('from the setup view, which has no app bar, no figure rides, and the numbers are read out in the row', async (t) => {
  const whole = panel(t, { bar: false });
  const { parts } = whole;
  turn(whole, true);
  assert.equal(parts.dock.querySelector('.riders'), null);
  assert.equal(classes(parts.shell), 'shell small tells turning');
  assert.deepEqual([parts.bar, parts.fold].map((part) => part.classList.contains('held')), [false, true], 'the app bar does not come up on the way');
  await finish(parts.dock);
  assert.equal(classes(parts.shell), 'shell small tells');
});

test('the page hands the fold every part it moves', async (t) => {
  const { parts } = panel(t);
  const named = { shell: parts.shell, 'nav-wrap': parts.bar, fold: parts.fold, tally: parts.tally };
  const found = { '.dock': parts.dock, '.rail': parts.rail, '.name': made('div', 'name', null), '.perch': made('button', 'perch', null) };
  const doc = { documentElement: { dataset: {} }, defaultView: { matchMedia: () => ({ matches: false }) }, getElementById: (id) => named[id] ?? made('section', 'view', null), querySelector: (selector) => found[selector] };
  const [update, text] = [mountFrame(doc), stringsFor('en')];
  const [open, small] = [state(), state({ ui: { compact: true } })];
  update(open, text, null);
  update(small, text, open);
  await settled();
  for (const name of ['shell', 'rail', 'bar', 'fold', 'tally', 'dock']) assert.equal(parts[name].played.length, 1, name);
});

test('every kind of line that folds is one the views make', () => {
  const views = new URL('../scripts/views/', import.meta.url);
  const written = readdirSync(views).filter((name) => /^\w.*\.js$/.test(name)).map((name) => readFileSync(new URL(name, views), 'utf8')).join('\n');
  const kinds = [...LINES.matchAll(/\.([\w-]+)/g)].map(([, name]) => name).filter((name) => !['view', 'on', 'shut'].includes(name));
  assert.ok(kinds.length >= 8);
  for (const name of kinds) assert.match(written, new RegExp(`(class: |className = )['\`]([^'\`]* )?${name}[ '\`]`), name);
});

test('the styles hold open what the script moves, and hide each figure in both its places while it rides', () => {
  const sheet = (name) => readFileSync(new URL(`../styles/${name}`, import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ');
  assert.ok(sheet('fold-move.css').includes('.shell.turning > .held { grid-template-rows: 1fr; }'));
  assert.ok(sheet('fold-move.css').includes('.shell.riding .ntab:not(:first-child) :is(.mark, .nb) { visibility: hidden; }'));
  assert.ok(sheet('tally.css').includes('.shell.riding .ti > * { visibility: hidden; }'));
});
