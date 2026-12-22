// The foot of the setup view: our version, and the key beside it that looks for a newer one or leads to it.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { host } from '../scripts/host.js';
import { createStore, withUi } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { foot } from '../scripts/views/foot.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');
const NEWER = { version: '1.1.0', skipped: false };

const settled = () => new Promise((done) => { setImmediate(done); });

/** The foot for a state on a stand-in page. `answer` is what comes of looking; it comes when the test says `come`. `opens` is
 * whether the download page opens, or a list with one word on it for each press. */
function made(t, overrides = {}, answer = null, opens = true) {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  let come = null;
  const look = t.mock.method(host, 'look', () => new Promise((resolve) => { come = () => resolve(answer); }));
  const opening = [opens].flat();
  const download = t.mock.method(host, 'download', () => Promise.resolve(opening.length > 1 ? opening.shift() : opening[0]));
  const store = createStore(state({ version: '1.0.0', ...overrides, ui: { view: 'setup' } }));
  const { node, update } = foot(store);
  store.subscribe((next) => update(next, text));
  update(store.get(), text);
  const [version, key, heard] = node.children[0].children;
  return {
    store, look, download, version, key, words: () => key.textContent, heard,
    come: async () => { come(); await settled(); },
  };
}

test('it says which version this is, and offers to look for a newer one', (t) => {
  const { version, words } = made(t);
  assert.equal(version.textContent, 'v1.0.0');
  assert.equal(words(), text.lookNow);
});

test('a press looks once, says so meanwhile, and says what came of it', async (t) => {
  for (const [answer, said, known] of [[{ update: null }, text.newestHere, null], [false, text.noAnswer, null], [{ update: NEWER }, text.isOut('1.1.0'), NEWER]]) {
    const { store, look, key, words, come } = made(t, {}, answer);
    key.click();
    assert.equal(words(), text.looking);
    key.click();
    assert.equal(look.mock.callCount(), 1, 'one look at a time');
    await come();
    assert.equal(words(), said);
    assert.deepEqual(store.get().update, known);
    t.mock.restoreAll();
  }
});

test('what comes of looking is read out from beside the key: what is said within a key may never be heard', async (t) => {
  for (const [answer, said] of [[{ update: null }, text.newestHere], [false, text.noAnswer], [{ update: NEWER }, text.isOut('1.1.0')]]) {
    const { heard, key, come } = made(t, {}, answer);
    assert.equal(heard.getAttribute('role'), 'status');
    assert.ok(!key.contains(heard));
    assert.equal(heard.textContent, '', 'nothing is said before anyone has asked');
    key.click();
    await come();
    assert.equal(heard.textContent, said);
    t.mock.restoreAll();
  }
});

test('a download page that did not open is said in the place of the version, until the setup view is left', async (t) => {
  const { store, key, words, heard } = made(t, { update: NEWER }, null, false);
  key.click();
  await settled();
  assert.deepEqual([words(), heard.textContent], [text.notOpened, text.notOpened]);
  store.set((before) => withUi(before, { view: 'inbox' }));
  store.set((before) => withUi(before, { view: 'setup' }));
  assert.deepEqual([words(), heard.textContent], [text.isOut('1.1.0'), '']);
});

test('once the download page opens after all, the key names the version again', async (t) => {
  const { key, words, heard } = made(t, { update: NEWER }, null, [false, true]);
  key.click();
  await settled();
  assert.equal(words(), text.notOpened);
  key.click();
  await settled();
  assert.deepEqual([words(), heard.textContent], [text.isOut('1.1.0'), '']);
  assert.ok(key.classList.contains('out'));
});

test('an answer that makes no sense is no newer version', async (t) => {
  const { store, key, come } = made(t, {}, { update: { version: '<b>', skipped: false } });
  key.click();
  await come();
  assert.equal(store.get().update, null);
});

test('without a window to ask, as with made-up data, it says there is nothing newer', async (t) => {
  const { key, words, come } = made(t);
  key.click();
  await come();
  assert.equal(words(), text.newestHere);
});

test('what came of it is forgotten once the setup view is left, and not while it is still looking', async (t) => {
  const { store, key, words, come } = made(t, {}, false);
  key.click();
  store.set((before) => withUi(before, { view: 'inbox' }));
  assert.equal(words(), text.looking);
  await come();
  store.set((before) => withUi(before, { view: 'usage' }));
  store.set((before) => withUi(before, { view: 'setup' }));
  assert.equal(words(), text.lookNow);
});

test('a newer version that is known leads to the download page, also one that was skipped or with the looking switched off', (t) => {
  for (const overrides of [{ update: NEWER }, { update: { ...NEWER, skipped: true } }, { update: NEWER, settings: { updates: false } }]) {
    const { look, download, key, words } = made(t, overrides);
    assert.equal(words(), text.isOut('1.1.0'));
    assert.ok(key.classList.contains('out'));
    key.click();
    assert.equal(download.mock.callCount(), 1);
    assert.equal(look.mock.callCount(), 0);
    t.mock.restoreAll();
  }
});
