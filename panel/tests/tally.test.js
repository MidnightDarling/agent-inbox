// The compact panel's one row: each app's figure and how many of its replies are unread.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { receive, toggleReply } from '../scripts/model/inbox.js';
import { createStore, withUi } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { mountTally } from '../scripts/tally.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');

/** The row for a state, drawn again after every change, as the panel does it. */
function row(t, first) {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const node = document.createElement('div');
  const store = createStore(first);
  const update = mountTally(node, store);
  store.subscribe((next) => update(next, text));
  update(first, text);
  return { node, store };
}

/** The columns of a badge that are open, as the digits they show. */
const digitsOn = (badge) => badge.children.filter((part) => part.classList.contains('td') && !part.classList.contains('none'))
  .map((part) => part.style.properties.get('--d')).join('');

/** What one app's place in the row shows: its key raised or not, its figure lit or sunk, and the number on its badge, if it has one. */
function shown(item) {
  const [figure, badge] = item.children;
  const open = !badge.classList.contains('none');
  return {
    label: item.getAttribute('aria-label'),
    lit: item.classList.contains('lit') && !figure.children[0].classList.contains('off'),
    digits: open ? digitsOn(badge) : '',
    more: open && badge.querySelector('.tplus').classList.contains('on'),
  };
}

const unread = (count, app = 'claude') => Array.from({ length: count }, (_, at) => (
  { id: `${app}-${at}`, app, at: NOW - at, unread: true, title: 'a', body: 'b', full: null, steps: [], agent: null }
));

test('each shown app has its figure; one with unread replies is raised and carries their number at its corner, one with none sinks and has no badge', (t) => {
  const { node } = row(t, state({ ui: { compact: true } }));
  assert.deepEqual(node.children.map(shown), [
    { label: 'Claude Code, 2 unread', lit: true, digits: '2', more: false },
    { label: 'GPT, 1 unread', lit: true, digits: '1', more: false },
    { label: 'Hermes, nothing unread', lit: false, digits: '', more: false },
  ]);
  assert.equal(node.style.properties.get('--n'), 3);
  assert.deepEqual(node.children.map((item) => item.style.properties.get('--i')), [0, 1, 2]);
});

test('a number grows a column when it needs one, and above 99 a plus sign says there are more', (t) => {
  const { node, store } = row(t, state({ replies: unread(9) }));
  assert.equal(shown(node.children[0]).digits, '9');
  store.set((before) => ({ ...before, replies: unread(12) }));
  assert.equal(shown(node.children[0]).digits, '12');
  store.set((before) => ({ ...before, replies: unread(140) }));
  assert.deepEqual(shown(node.children[0]), { label: 'Claude Code, 140 unread', lit: true, digits: '99', more: true });
  store.set((before) => ({ ...before, replies: unread(3) }));
  assert.deepEqual(shown(node.children[0]), { label: 'Claude Code, 3 unread', lit: true, digits: '3', more: false });
});

test('a number that changes is read out of the flicker again, on its own badge and on no other', (t) => {
  const { node, store } = row(t, state({ ui: { compact: true } }));
  const again = () => node.children.map((item) => item.children[1].classList.contains('again'));
  assert.deepEqual(again(), [false, false, false], 'not when the row is first drawn');
  store.set((before) => withUi(before, { view: 'usage' }));
  assert.deepEqual(again(), [false, false, false], 'not when nothing was counted anew');
  store.set((before) => toggleReply(before, 'c1'));
  assert.deepEqual(again(), [true, false, false], 'a number that went down is read again too');
  store.set((before) => toggleReply({ ...before, ui: { ...before.ui, openReply: null } }, 'g1'));
  assert.deepEqual(again(), [true, false, false], 'a badge that is taken away is not');
  // Opened, the panel reads nothing out: at the next fold every badge is read in its turn, this one too.
  store.set((before) => withUi(before, { compact: false }));
  assert.deepEqual(again(), [false, false, false]);
  // Nor is a number that changes on the open panel read out again: folded afterwards, its badge takes its turn like the others.
  store.set((before) => receive(before, { id: 'c9', app: 'claude', at: NOW, unread: true, title: 'new', body: 'here', full: null, steps: [], agent: null }));
  assert.deepEqual(again(), [false, false, false]);
  store.set((before) => withUi(before, { compact: true }));
  assert.deepEqual(again(), [false, false, false]);
  // Each figure's flicker starts at its own place in the strip of signs.
  assert.deepEqual(node.children.map((item) => item.style.properties.get('--o')), [0, 1, 2]);
});

test('a reply that arrives lands on its app alone; reading one lands nowhere', (t) => {
  const { node, store } = row(t, state({ ui: { compact: true } }));
  const landed = () => node.children.map((item) => item.classList.contains('land'));
  assert.deepEqual(landed(), [false, false, false]);
  store.set((before) => receive(before, { id: 'h1', app: 'hermes', at: NOW, unread: true, title: 'new', body: 'here', full: null, steps: [], agent: null }));
  assert.deepEqual(landed(), [false, false, true]);
  assert.equal(shown(node.children[2]).digits, '1');
  node.children[2].classList.remove('land');
  store.set((before) => toggleReply(before, 'c1'));
  assert.deepEqual(landed(), [false, false, false]);
  assert.equal(shown(node.children[0]).digits, '1');
});

test('a badge that goes keeps its last number while it does, and comes back on the new one', (t) => {
  const { node, store } = row(t, state({ replies: unread(12) }));
  store.set((before) => ({ ...before, replies: [] }));
  assert.equal(shown(node.children[0]).digits, '');
  assert.equal(digitsOn(node.children[0].children[1]), '12', 'the number does not change to nothing on its way out');
  store.set((before) => ({ ...before, replies: unread(4) }));
  assert.equal(shown(node.children[0]).digits, '4');
});

test('the bare parts of the header still drag the window, with the row lying on it', () => {
  // Only an element that is itself a drag region starts a drag (app.py), and the row and its holder cover the header.
  const page = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  for (const part of ['rail', 'lead', 'tally', 'lights']) assert.match(page, new RegExp(`class="${part} pywebview-drag-region"`), part);
});

test('the measures of the folded panel stay out of the sheets the first run shares', () => {
  // The first run has a dock of its own that spans its window; given the panel's width it is a narrow strip.
  const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
  const shared = [...read('../first/index.html').matchAll(/href="\.\.\/styles\/([\w-]+\.css)"/g)].map(([, name]) => name);
  assert.ok(shared.includes('shell.css') && !shared.includes('fold.css') && !shared.includes('tally.css'), shared.join(' '));
  for (const name of shared) {
    const sheet = read(`../styles/${name}`).replace(/\/\*[\s\S]*?\*\//g, '');
    const dock = [...sheet.matchAll(/(?:^|\})\s*\.dock\s*\{([^}]*)\}/g)].map(([, body]) => body).join(';');
    assert.doesNotMatch(dock, /(?:^|;|\s)width\s*:/, name);
    assert.doesNotMatch(sheet, /data-host='window'\] body\s*\{[^}]*display\s*:\s*flex/, name);
  }
});

test('a figure that is held and moved drags the window and opens nothing; let go where it was pressed, it opens its app', (t) => {
  const { node, store } = row(t, state({ ui: { compact: true } }));
  const figure = node.children[1];
  const hear = (name, event) => figure.listeners.get(name).forEach((listener) => listener(event));
  assert.ok(figure.classList.contains('pywebview-drag-region'), 'the window can be dragged by it');
  hear('mousedown', { screenX: 900, screenY: 60 });
  hear('click', { screenX: 640, screenY: 300 });
  assert.equal(store.get().ui.compact, true, 'dragged: nothing opens');
  // Dragged fast, the window lags: the pointer is off the figure for a moment and back on it when it is let go.
  hear('mousedown', { screenX: 900, screenY: 60 });
  figure.listeners.get('mouseleave')?.forEach((listener) => listener({}));
  hear('click', { screenX: 700, screenY: 200, detail: 1 });
  assert.equal(store.get().ui.compact, true, 'still a drag');
  // A press that was let go off the figure leaves its place behind; a press from the keyboard is not measured against it.
  hear('mousedown', { screenX: 100, screenY: 100 });
  hear('click', { screenX: 0, screenY: 0, detail: 0 });
  assert.deepEqual([store.get().ui.compact, store.get().ui.app], [false, 'gpt']);
  store.set((before) => withUi(before, { compact: true, app: 'all' }));
  hear('mousedown', { screenX: 640, screenY: 300 });
  hear('click', { screenX: 642, screenY: 301 });
  assert.deepEqual([store.get().ui.compact, store.get().ui.app], [false, 'gpt'], 'a hand is never quite still');
});

test('where motion is to be reduced, what is drawn before and after the badges and rounds does not move either', () => {
  // The page's rule for reduced motion names every element, and that does not reach what is drawn before and after one.
  const sheet = readFileSync(new URL('../styles/tally.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  const moving = [...sheet.matchAll(/([^{}]*::(?:before|after))\s*\{[^}]*\b(?:animation|transition)\s*:/g)]
    .flatMap(([, selector]) => selector.split(',').map((part) => part.trim().split(/\s+/).at(-1).replace(/^(\.[\w-]+)\S*::(\w+)$/, '$1::$2')));
  const stilled = sheet.match(/@media \(prefers-reduced-motion: reduce\)\s*\{([^}]*)\{[^}]*animation: none !important;[^}]*transition: none !important;/);
  assert.ok(stilled, 'the sheet says nothing for reduced motion');
  const named = stilled[1].split(',').map((part) => part.trim());
  assert.ok(moving.length >= 3, 'the sheet was read');
  for (const part of new Set(moving)) assert.ok(named.includes(part), `${part} still moves`);
});

test('a press on a figure opens the panel on that app, in the inbox', (t) => {
  const { node, store } = row(t, state({ ui: { compact: true, view: 'usage', openTone: 'gpt' } }));
  node.children[1].click();
  const { compact, view, app, openTone } = store.get().ui;
  assert.deepEqual({ compact, view, app, openTone }, { compact: false, view: 'inbox', app: 'gpt', openTone: null });
});

test('the row answers only while the panel is compact', (t) => {
  const { node, store } = row(t, state());
  assert.equal(node.inert, true);
  store.set((before) => withUi(before, { compact: true }));
  assert.equal(node.inert, false);
});

test('an app that is hidden leaves the row, and one that is shown again comes back to its place', (t) => {
  const { node, store } = row(t, state({ ui: { compact: true } }));
  const hide = (hidden) => store.set((before) => ({ ...before, settings: { ...before.settings, hidden } }));
  hide({ gpt: true });
  assert.deepEqual(node.children.map((item) => shown(item).label), ['Claude Code, 2 unread', 'Hermes, nothing unread']);
  hide({});
  assert.deepEqual(node.children.map((item) => shown(item).label), ['Claude Code, 2 unread', 'GPT, 1 unread', 'Hermes, nothing unread']);
});
