// The usage view as a whole: every kind of card gets its own inside, another one when its kind changes, and its switch
// gives the leave to ask.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { mountUsage } from '../scripts/views/usage.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

const zh = stringsFor('zh-CN');
const windows = [{ kind: 'five_hour', used: 27, span: 18000, resetsAt: NOW + 3600 }];
const days = [{ date: '2027-01-14', tokens: 0 }, { date: '2027-01-15', tokens: 5e6 }];
const ledger = { steps: 9, in: 20e6, cached: 16e6, out: 1e6, parts: null, models: [{ name: 'gemini-4-neon-xhigh', steps: 9, in: 20e6, cached: 16e6, out: 1e6 }] };
/** What the window hands over of Antigravity, by the card it makes. */
const ENTRIES = {
  ask: { windows: [], askable: true },
  local: { windows: [], days, ledger, askable: true },
  quota: { windows, days, ledger, onRequest: true, updatedAt: NOW },
};
/** What only the inside of each kind of card has. */
const INSIDE = { ask: '.uask .gslot', local: '.sky', quota: '.rf' };

/** The view on a stand-in page with Antigravity chosen. `allow` is how the window answers the switch, `refresh` how it is asked for new figures. */
function mounted(t, entry, allow = async () => true, { refresh = async () => true, ui = {}, app = { id: 'ag', name: 'Antigravity' } } = {}) {
  const made = page();
  const { createElement } = made;
  // What a part put before or after another needs besides what the stand-in has.
  made.createElement = (tag) => {
    const node = createElement(tag);
    const beside = (nodes, step) => nodes.forEach((other) => node.parent.insertBefore(other, node.parent.children[node.parent.children.indexOf(node) + step] ?? null));
    return Object.assign(node, { before: (...nodes) => beside(nodes, 0), after: (...nodes) => beside(nodes, 1) });
  };
  globalThis.document = made;
  globalThis.ResizeObserver = class { observe() {} };
  globalThis.window = { pywebview: { api: { allow, refresh } } };
  t.after(() => { delete globalThis.document; delete globalThis.ResizeObserver; delete globalThis.window; });
  const root = made.createElement('div');
  const store = createStore(state({ apps: [app], usage: { [app.id]: entry }, usageAllowed: entry.windows.length || entry.onRequest ? { [app.id]: true } : {}, ui: { view: 'usage', app: app.id, ...ui } }));
  const draw = mountUsage(root, store, () => NOW);
  store.subscribe((next, before) => draw(next, zh, before));
  draw(store.get(), zh, null);
  const has = () => Object.keys(INSIDE).filter((kind) => root.querySelector(INSIDE[kind]));
  /** What the panel does when it comes back into sight: it is drawn again as it is. */
  const again = () => draw(store.get(), zh, store.get());
  return { root, store, has, again, give: (next, allowed) => store.set((now) => ({ ...now, usage: { [app.id]: next }, usageAllowed: allowed ? { [app.id]: true } : {} })) };
}

test('every kind of card is drawn, and takes the place of the one before it', (t) => {
  const { has, give } = mounted(t, ENTRIES.ask);
  assert.deepEqual(has(), ['ask']);
  for (const kind of ['local', 'quota', 'local', 'ask', 'quota']) {
    give(ENTRIES[kind], kind === 'quota');
    assert.deepEqual(has(), [kind]);
  }
});

const line = (root) => { const node = root.querySelector('.uask-live'); return [node.children[0].textContent, node.children[1].hidden]; };

test('the switch on the card of what was done here gives the leave, and the card says so until the answer comes', async (t) => {
  const asked = [];
  const { root, store, has, give } = mounted(t, ENTRIES.local, async (id) => asked.push(id) > 0);
  assert.deepEqual(line(root), ['通过 agy 联网查询用量', false]);
  root.querySelector('.uask-live .usw').click();
  assert.deepEqual(line(root), ['已允许，agy 还没有给出限额', true], 'at once');
  await new Promise((done) => { setTimeout(done); });
  assert.deepEqual([asked, store.get().usageAllowed.ag, line(root)[1]], [['ag'], true, true]);
  give(ENTRIES.quota, true);
  assert.deepEqual(has(), ['quota']);
});

test('the switch on the card of Hermes says whose usage is asked for, for Hermes has none of its own', (t) => {
  const { root, give } = mounted(t, ENTRIES.ask, undefined, { app: { id: 'hermes', name: 'Hermes' } });
  const card = () => { const node = root.querySelector('.uask'); return [node.children[1].textContent, node.querySelector('.usw').getAttribute('aria-label')]; };
  assert.deepEqual(card(), ['通过 hermes 联网查询 Kimi 的用量', '通过 hermes 联网查询 Kimi 的用量']);
  give({ windows: [], onRequest: true }, true);
  assert.equal(card()[0], '已允许，hermes 还没有给出限额');
});

test('figures by day that had to be shared out say so where they are asked for, and exact ones do not', (t) => {
  const { root, give } = mounted(t, ENTRIES.quota);
  const tips = () => [root.querySelector('.days .wt'), root.querySelector('.ledger .wt')].map((node) => node.getAttribute('title').includes(zh.spreadTip));
  assert.deepEqual(tips(), [false, false]);
  give({ ...ENTRIES.quota, ledger: { ...ledger, spread: true } }, true);
  assert.deepEqual(tips(), [true, true]);
  give({ ...ENTRIES.local, ledger: { ...ledger, spread: true } });
  assert.equal(root.querySelector('.ledger .wt').getAttribute('title').includes(zh.spreadTip), true);
});

test('where the window could not keep the leave the switch comes back', async (t) => {
  const { root, store } = mounted(t, ENTRIES.local, async () => false);
  root.querySelector('.uask-live .usw').click();
  await new Promise((done) => { setTimeout(done); });
  assert.deepEqual([line(root), store.get().usageAllowed.ag], [['通过 agy 联网查询用量', false], false]);
});

/** Whoever comes to look, and which vendors are asked at each step. */
function visits(t, entry, ui) {
  const asked = [];
  const made = mounted(t, entry, undefined, { refresh: async (id) => asked.push(id) > 0, ui });
  const go = (fields) => made.store.set((state) => ({ ...state, ui: { ...state.ui, ...fields } }));
  // The window is asked a moment later, so that is waited for.
  return { ...made, go, asked: async () => { await new Promise((done) => { setTimeout(done); }); return asked.splice(0); } };
}

const told = (age) => ({ ...ENTRIES.quota, updatedAt: NOW - age });

test('who comes to look at the usage is shown a new figure, unless the last one is less than a minute old', async (t) => {
  const { go, give, asked } = visits(t, told(61), { view: 'inbox' });
  assert.deepEqual(await asked(), [], 'nobody is looking yet');
  go({ view: 'usage' });
  assert.deepEqual(await asked(), ['ag']);
  give(told(400), true);
  assert.deepEqual(await asked(), [], 'who stays gets the usual rhythm');
  go({ view: 'inbox' });
  give(told(59), true);
  go({ view: 'usage' });
  assert.deepEqual(await asked(), [], 'it says it was updated just now');
});

test('so is who unfolds the panel on it, or gets it back into sight', async (t) => {
  const { go, again, asked } = visits(t, told(300), { compact: true });
  again();
  assert.deepEqual(await asked(), [], 'the folded panel does not show it');
  go({ compact: false });
  assert.deepEqual(await asked(), ['ag']);
  again();
  assert.deepEqual(await asked(), ['ag']);
});

test('nobody is asked without leave, nor for an app that is not shown', async (t) => {
  const { store, go, give, asked } = visits(t, { ...told(300), onRequest: false, askable: true }, { view: 'inbox' });
  go({ view: 'usage' });
  assert.deepEqual(await asked(), []);
  go({ view: 'inbox' });
  give(told(300), true);
  store.set((state) => ({ ...state, settings: { ...state.settings, hidden: { ag: true } } }));
  go({ view: 'usage' });
  assert.deepEqual(await asked(), []);
});

test('a tool that nobody signed in to says what to do, in the place of the switch', (t) => {
  const { root, has, give } = mounted(t, { windows: [], onRequest: true, signedOut: true }, undefined, { app: { id: 'claude', name: 'Claude Code' } });
  assert.deepEqual(has(), ['ask']);
  const said = () => { const node = root.querySelector('.uask'); return [node.querySelector('.usw').hidden, node.children.some((part) => part.textContent.endsWith('claude auth login 即可'))]; };
  assert.deepEqual(said(), [true, true]);
  give({ ...told(300), signedOut: true }, true);
  assert.deepEqual([has(), said()], [['quota'], [true, true]], 'and under the figures there are');
  give(told(0), true);
  assert.equal(root.querySelector('.uask-live').hidden, true, 'signed in, it is gone');
});

test('so does one that is too old, on each kind of card', (t) => {
  const { root, give } = mounted(t, { windows: [], onRequest: true, tooOld: true }, undefined, { app: { id: 'grok', name: 'Grok' } });
  const said = () => { const node = root.querySelector('.uask'); return [node.querySelector('.usw').hidden, node.children.some((part) => part.textContent.endsWith('grok update 即可'))]; };
  assert.deepEqual(said(), [true, true]);
  for (const entry of [told(300), { ...ENTRIES.local, askable: false, onRequest: true }]) {
    give({ ...entry, tooOld: true }, true);
    assert.deepEqual(said(), [true, true]);
  }
});

test('without any figures the switch leaves a word that an answer is awaited, and who comes back to look asks again', async (t) => {
  const { root, has, go, give, asked } = visits(t, ENTRIES.ask);
  root.querySelector('.usw').click();
  const said = () => [has(), root.querySelector('.uask').children[1].textContent, root.querySelector('.usw').hidden];
  assert.deepEqual(said(), [['ask'], '已允许，agy 还没有给出限额', true], 'at once');
  for (const entry of [{ windows: [], onRequest: true }, { windows: [], onRequest: true, signedOut: true }]) {
    give(entry, true);
    go({ view: 'inbox' });
    await asked();
    go({ view: 'usage' });
    assert.deepEqual(await asked(), ['ag']);
  }
});

test('the oldest figure on a card decides whether to ask again', async (t) => {
  const mixed = { ...told(5), windows: [windows[0], { ...windows[0], kind: 'seven_day', updatedAt: NOW - 200 }] };
  const { go, asked } = visits(t, mixed, { view: 'inbox' });
  go({ view: 'usage' });
  assert.deepEqual(await asked(), ['ag']);
});

test('the panel tells its parts what was on screen before, or nobody could be seen coming', () => {
  assert.match(readFileSync(new URL('../scripts/main.js', import.meta.url), 'utf8'), /for \(const update of parts\) update\(state, text, before\);/);
});
