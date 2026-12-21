// One reply's row: the press that opens its conversation in its own app.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { host } from '../scripts/host.js';
import { groups } from '../scripts/model/inbox.js';
import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { replyPart } from '../scripts/views/reply.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

const ID = 'c3';

/**
 * The part for one reply, open, on a stand-in page, drawn again after every change. `answer(key)`
 * is what the window says when it is asked to open the reply's conversation.
 */
function opened(t, answer) {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const store = createStore(state({ ui: { app: 'claude', openReply: ID } }));
  const asked = [];
  t.mock.method(host, 'open', (key) => { asked.push(key); return answer(key); });
  const line = () => groups(store.get()).flatMap((group) => group.rows).find((row) => row.id === ID);
  const part = replyPart(line(), { store, now: () => NOW, text: () => stringsFor('en'), strip: '' });
  const draw = () => { if (line()) part.update(line()); };
  store.subscribe(draw);
  draw();
  const settle = async () => { for (let turn = 0; turn < 5; turn++) await Promise.resolve(); };
  const key = part.node.querySelector('.lk button');
  return { store, asked, settle, press: async () => { key.click(); await settle(); }, key, open: () => store.get().ui.openReply };
}

test('the press asks the window for the conversation of this very reply, and its row shuts once that is on its way', async (t) => {
  const made = opened(t, async () => true);
  assert.equal(made.key.children[0].textContent, 'Open conversation');
  await made.press();
  assert.deepEqual([made.asked, made.open()], [[ID], null]);
});

test('where the window could not open it the reply stays open, to be read on and tried again', async (t) => {
  const answers = [false, true];
  const made = opened(t, async () => answers.shift());
  await made.press();
  assert.deepEqual([made.asked, made.open()], [[ID], ID], 'not shut: nothing was opened');
  assert.equal(made.store.get().replies.some((reply) => reply.id === ID), true);
  await made.press();
  assert.deepEqual([made.asked, made.open()], [[ID, ID], null], 'tried again, it went');
});

test('on a page with no window to ask the row shuts as it always did', async (t) => {
  const made = opened(t, async () => null);
  await made.press();
  assert.equal(made.open(), null);
});

test('a second press while the first is still on its way asks nothing more', async (t) => {
  let say;
  const made = opened(t, () => new Promise((resolve) => { say = resolve; }));
  await made.press();
  await made.press();
  assert.deepEqual([made.asked, made.open()], [[ID], ID]);
  say(true);
  await made.settle();
  assert.equal(made.open(), null);
});
