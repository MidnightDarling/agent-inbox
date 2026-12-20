// A piece that is a page leaves nothing behind in the window that showed it, however its visit ends.

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { playPage } from '../wake/page.js';

/** Plays a page in a stand-in for the browser. `end` ends it; answers how many listeners and timers are left. */
async function left(t, end, { piece = {}, calm = false } = {}) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const heard = new Set();
  const faded = [];
  const frame = { contentWindow: {}, setAttribute() {}, animate: () => { faded.push(1); return { finish() {} }; } };
  globalThis.document = { createElement: () => frame };
  globalThis.window = {
    addEventListener: (name, listener) => heard.add(listener),
    removeEventListener: (name, listener) => heard.delete(listener),
  };
  t.after(() => { delete globalThis.document; delete globalThis.window; });
  const leaving = new AbortController();
  const done = playPage({ replaceWith() {} }, { title: 'a', page: 'file:///a.html', ...piece }, leaving.signal, calm);
  assert.equal(heard.size, 1);
  assert.equal(faded.length, piece.still && !calm ? 1 : 0);
  end({ timers: t.mock.timers, leaving, say: (data, source = frame.contentWindow) => heard.forEach((listener) => listener({ data, source })) });
  await done;
  return heard.size;
}

test('a page that says it rests is over', async (t) => {
  assert.equal(await left(t, ({ say }) => { say('rested', {}); say('hello'); say('rested'); }), 0);
});

test('a page that never says so is over after a while', async (t) => {
  assert.equal(await left(t, ({ timers }) => timers.tick(60000)), 0);
});

test('a page the visitor leaves early is over at once', async (t) => {
  assert.equal(await left(t, ({ leaving }) => leaving.abort()), 0);
});

test('a still page comes out of the dark and then rests, sooner than one that has to say so', async (t) => {
  assert.equal(await left(t, ({ timers }) => timers.tick(4000), { piece: { still: true } }), 0);
});

test('a still page is there at once when nothing is to move', async (t) => {
  assert.equal(await left(t, ({ timers }) => timers.tick(0), { piece: { still: true }, calm: true }), 0);
});
