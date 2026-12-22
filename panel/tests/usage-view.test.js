// The usage view as a whole: every kind of card gets its own inside, another one when its kind changes, and its switch
// gives the leave to ask.

import assert from 'node:assert/strict';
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

/** The view on a stand-in page with Antigravity chosen. `allow` is how the window answers the switch. */
function mounted(t, entry, allow = async () => true) {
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
  globalThis.window = { pywebview: { api: { allow } } };
  t.after(() => { delete globalThis.document; delete globalThis.ResizeObserver; delete globalThis.window; });
  const root = made.createElement('div');
  const store = createStore(state({ apps: [{ id: 'ag', name: 'Antigravity' }], usage: { ag: entry }, usageAllowed: entry.windows.length ? { ag: true } : {}, ui: { view: 'usage', app: 'ag' } }));
  const draw = mountUsage(root, store, () => NOW);
  store.subscribe((next) => draw(next, zh));
  draw(store.get(), zh);
  const has = () => Object.keys(INSIDE).filter((kind) => root.querySelector(INSIDE[kind]));
  return { root, store, has, give: (next, allowed) => store.set((now) => ({ ...now, usage: { ag: next }, usageAllowed: allowed ? { ag: true } : {} })) };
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
  assert.deepEqual(line(root), ['已允许，等 agy 回答', true], 'at once');
  await new Promise((done) => { setTimeout(done); });
  assert.deepEqual([asked, store.get().usageAllowed.ag, line(root)[1]], [['ag'], true, true]);
  give(ENTRIES.quota, true);
  assert.deepEqual(has(), ['quota']);
});

test('where the window could not keep the leave the switch comes back', async (t) => {
  const { root, store } = mounted(t, ENTRIES.local, async () => false);
  root.querySelector('.uask-live .usw').click();
  await new Promise((done) => { setTimeout(done); });
  assert.deepEqual([line(root), store.get().usageAllowed.ag], [['通过 agy 联网查询用量', false], false]);
});
