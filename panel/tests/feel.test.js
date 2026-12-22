// What keeps a change from being a cut: numbers that roll, lights that go out slowly. And that where nothing is to move each
// change is simply made.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { dim, leave, roll } from '../scripts/feel.js';
import { figure } from '../scripts/figures.js';
import { mountNav } from '../scripts/nav.js';
import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

/** A stand-in page whose reader wants motion, or has asked the system for less of it (`calm`), or that has no window at all (`null`). */
function room(t, calm = false) {
  globalThis.document = page();
  if (calm !== null) globalThis.matchMedia = () => ({ matches: calm });
  t.after(() => { delete globalThis.document; delete globalThis.matchMedia; });
}

const put = (parent, name, top, text = '') => {
  const node = Object.assign(document.createElement('div'), { className: name, textContent: text, box: { left: 0, top, width: 100, height: 30 } });
  parent.append(node);
  return node;
};
const settled = () => new Promise((done) => { setTimeout(done, 0); });
const finish = async (...nodes) => { for (const node of nodes) for (const one of node.played) one.finish(); await settled(); };

/** A badge as the app bar makes it: its digits in a window of their own. */
function badge(number) {
  const node = put(document.body, 'nb', 0);
  const pane = put(node, 'nw', 0);
  put(pane, 'nd', 0, number);
  return { node, pane, shown: () => pane.children.map((digit) => digit.textContent) };
}

test('a number that grows comes up from below as the old one leaves, and one that shrinks comes down', async (t) => {
  room(t);
  const { node, pane, shown } = badge('9');
  roll(node, '10', true);
  assert.deepEqual(shown(), ['9', '10'], 'for a moment both are there');
  assert.match(pane.children[1].played[0].frames[0].transform, /translateY\(8px\)/);
  assert.equal(node.played.length, 1, 'and the badge gives a little');
  await finish(pane.children[0]);
  assert.deepEqual(shown(), ['10']);
  roll(node, '3', false);
  assert.match(pane.children[1].played[0].frames[0].transform, /translateY\(-8px\)/);
  assert.equal(node.played.length, 1, 'a number that shrinks is no news');
});

test('a badge that has nothing left to count shrinks away and is then off the page', async (t) => {
  room(t);
  const { node } = badge('1');
  leave(node);
  assert.equal(node.isConnected, true);
  await finish(node);
  assert.equal(node.isConnected, false);
});

test('a figure is sunk at once, under a lit copy of it that goes out slowly', async (t) => {
  room(t);
  const slot = put(document.body, 'gslot', 40);
  const figure = put(slot, 'g3', 47);
  dim(figure, () => figure.classList.add('off'));
  assert.ok(figure.classList.contains('off'));
  const [, light] = slot.children;
  assert.equal(light.classList.contains('off'), false);
  assert.equal(light.style.top, '7.00px', 'it lies where the figure does');
  assert.ok(light.classList.contains('afterglow'), 'a copy of the figure can leave it out (fold-figures.js)');
  await finish(light);
  assert.deepEqual(slot.children, [figure]);
});

test('only a figure that was lit has a light to let go of', (t) => {
  room(t);
  const slot = put(document.body, 'gslot', 0);
  const { node, light } = figure('gpt');
  slot.append(node);
  light(false);
  assert.equal(slot.children.length, 1, 'sunk from the start');
  light(true);
  light(false);
  assert.equal(slot.children.length, 2);
  light(false);
  assert.equal(slot.children.length, 2, 'drawn again it does not go out again');
});

test('where nothing is to move, and on a page without a window, each change is simply made', (t) => {
  for (const calm of [true, null]) {
    room(t, calm);
    const { node, shown } = badge('1');
    roll(node, '2', true);
    assert.deepEqual(shown(), ['2']);
    leave(node);
    assert.equal(node.isConnected, false);
    const slot = put(document.body, 'gslot', 0);
    const figure = put(slot, 'g3', 0);
    dim(figure, () => figure.classList.add('off'));
    assert.deepEqual([slot.children.length, figure.classList.contains('off')], [1, true]);
    delete globalThis.matchMedia;
  }
});

test('the app bar counts up and down on one badge, and takes it off with the last reply read', async (t) => {
  room(t);
  const nav = document.createElement('nav');
  document.body.append(nav);
  const text = stringsFor('en');
  const store = createStore(state());
  const update = mountNav(nav, store);
  store.subscribe((next, before) => update(next, text, before));
  update(store.get(), text, null);
  const claude = nav.querySelectorAll('.ntab')[1];
  const shown = () => claude.querySelectorAll('.nd').map((digit) => digit.textContent);
  assert.deepEqual(shown(), ['2']);
  const first = claude.querySelector('.nb');
  const said = { id: 'c9', app: 'claude', at: NOW, unread: true, title: 'new', body: 'here', full: null, steps: [], agent: null };
  store.set((before) => ({ ...before, replies: [said, ...before.replies] }));
  await finish(...claude.querySelectorAll('.nd'));
  assert.deepEqual([shown(), claude.querySelector('.nb') === first], [['3'], true]);
  const wayOf = () => claude.querySelectorAll('.nd').pop().played[0].frames[0].transform;
  assert.equal(wayOf(), 'translateY(8px)');
  store.set((before) => ({ ...before, replies: before.replies.filter((reply) => reply.id !== 'c9') }));
  assert.equal(wayOf(), 'translateY(-8px)', 'back again on the way down');
  await finish(...claude.querySelectorAll('.nd'));
  const read = (before) => ({ ...before, replies: before.replies.map((reply) => ({ ...reply, unread: false })) });
  store.set(read);
  store.set((before) => ({ ...before }));
  await finish(first);
  assert.equal(claude.querySelector('.nb'), null);
  store.set((before) => ({ ...before, replies: [{ ...said, id: 'c10' }, ...before.replies] }));
  assert.deepEqual(shown(), ['1'], 'the next one gets a badge of its own');
});
