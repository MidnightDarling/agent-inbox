// The sign for a newer version: what lights up under the header's glass, and the sheet that a press on it lets down.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { records } from '../scripts/data/adopt.js';
import { LETTER, span, spell } from '../scripts/dots.js';
import { host } from '../scripts/host.js';
import { signed, strip } from '../scripts/model/news.js';
import { mountNews } from '../scripts/news.js';
import { createStore, withSettings, withUi } from '../scripts/store.js';
import { LANGUAGES, stringsFor } from '../scripts/strings.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');
const NEWER = { version: '1.1.0', skipped: false };

/** The sign for a state on a stand-in page, drawn again after every change. */
function sign(t, first) {
  globalThis.document = page();
  const heard = {};
  document.addEventListener = (name, listener) => { heard[name] = listener; };
  t.after(() => { delete globalThis.document; });
  const node = document.createElement('div');
  document.body.append(node);
  const store = createStore(first);
  const update = mountNews(node, store);
  store.subscribe((next) => update(next, text));
  update(first, text);
  const [key, sheet] = node.children;
  const [skip, go] = sheet.querySelectorAll('button');
  return { node, store, heard, key, sheet, skip, go };
}

/** What a person has before them: whether the sign is lit and can be pressed, and whether the sheet is down. */
const seen = ({ node, key, sheet }) => ({
  lit: !node.classList.contains('none'), usable: !node.inert, down: sheet.classList.contains('open') && !sheet.inert && key.getAttribute('aria-expanded') === 'true',
});
const LIT = { lit: true, usable: true, down: false };
const BARE = { lit: false, usable: false, down: false };

test('digits and the full stop are spelled in the same dots as the letters', () => {
  for (const sign of '0123456789') {
    const dots = spell(sign);
    assert.ok(dots.length >= 7, sign);
    for (const [across, down] of dots) assert.ok(across < LETTER.across && down < LETTER.down, sign);
    assert.equal(new Set(dots.map(([, down]) => down)).size, LETTER.down, `${sign} is as tall as a letter`);
  }
  assert.equal(new Set([...'0123456789'].map((sign) => JSON.stringify(spell(sign)))).size, 10, 'no two digits look alike');
  // A full stop is one dot wide, at the foot.
  assert.deepEqual(spell('.'), [[0, LETTER.down - 1]]);
  assert.equal(span('1.1'), 2 * LETTER.across + 1 + 2 * LETTER.apart);
  assert.ok(spell('1.1').some(([across]) => across === LETTER.across + LETTER.apart), 'the stop stands right after the first digit');
});

test('the strip holds the word and, one window further on, the version, each in the middle of its window', () => {
  for (const version of ['1.1.0', '10.12.13', '1000.1000.1000']) {
    const { wide, dots } = strip(version);
    assert.equal(wide % 2, 0, 'it runs on two dots at a time');
    const pages = [dots.filter(([across]) => across < wide), dots.filter(([across]) => across >= wide).map(([across, down]) => [across - wide, down])];
    for (const [at, word] of ['UPDATE', version].entries()) {
      const across = pages[at].map(([place]) => place);
      const [left, right] = [Math.min(...across), wide - 1 - Math.max(...across)];
      // Some of the letters and digits are narrower than their place, so an edge may lie one dot further in.
      assert.ok(left >= 3 && right >= 3, `${word} keeps clear of the ends, where the glass fades out: ${left}, ${right}`);
      assert.ok(Math.abs(left - right) <= 3, `${word} stands in the middle: ${left}, ${right}`);
      assert.equal(pages[at].length, spell(word).length);
    }
  }
});

test('the sign tells of a newer version unless it was skipped or the user does not want to be told', () => {
  assert.equal(signed(state({ update: NEWER })), '1.1.0');
  assert.equal(signed(state()), null);
  assert.equal(signed(state({ update: null })), null);
  assert.equal(signed(state({ update: { ...NEWER, skipped: true } })), null);
  assert.equal(signed(state({ update: NEWER, settings: { updates: false } })), null);
  assert.equal(signed(state({ update: NEWER }), '1.1.0'), null, 'just skipped on this page');
  assert.equal(signed(state({ update: { version: '1.2.0', skipped: false } }), '1.1.0'), '1.2.0');
});

test('only a version the page can spell is taken over from the window', () => {
  assert.deepEqual(records({ update: NEWER }).update, NEWER);
  assert.deepEqual(records({ update: { version: '1.1.0', skipped: 'yes', more: 1 } }).update, NEWER);
  for (const version of ['', '1.1', '1.1.0-rc.1', '<b>1.1.0</b>', '1.1.0\n', '12345.0.0', 7, null, undefined]) {
    assert.equal(records({ update: { version, skipped: false } }).update, null, String(version));
  }
  for (const update of [null, undefined, 'x', [], 7]) assert.equal(records({ update }).update, null);
});

test('with nothing to tell the glass is bare and there is nothing to press', (t) => {
  assert.deepEqual(seen(sign(t, state())), BARE);
});

test('a newer version lights up as soon as the window tells of it, and says its number to a reader of the screen', (t) => {
  const made = sign(t, state());
  made.store.set((before) => ({ ...before, update: NEWER }));
  assert.deepEqual(seen(made), LIT);
  assert.equal(made.key.getAttribute('aria-label'), text.newer('1.1.0'));
  assert.match(made.key.querySelector('path').getAttribute('d'), /^M/);
});

test('in every language the sign is called by the word that is seen on it, so that it can be asked for by voice', () => {
  for (const { code } of LANGUAGES) assert.match(stringsFor(code).newer('1.1.0'), /update.*1\.1\.0/i, code);
});

test('a version that comes out after the first is spelled anew, on a strip as wide as it needs', (t) => {
  const made = sign(t, state({ update: NEWER }));
  const [path, glass] = [made.key.querySelector('path'), made.key.querySelector('.news-glass')];
  const before = [path.getAttribute('d'), glass.style.properties.get('--wide')];
  made.store.set((was) => ({ ...was, update: { version: '1.2.0', skipped: false } }));
  assert.notEqual(path.getAttribute('d'), before[0]);
  assert.equal(glass.style.properties.get('--wide'), before[1], 'the word is still the widest');
  assert.equal(made.key.getAttribute('aria-label'), text.newer('1.2.0'));
  made.store.set((was) => ({ ...was, update: { version: '1000.1000.1000', skipped: false } }));
  assert.ok(parseFloat(glass.style.properties.get('--wide')) > parseFloat(before[1]));
});

test('the page has a place for the sign, beside the window keys, and the panel brings it to life there', () => {
  const read = (name) => readFileSync(new URL(`../${name}`, import.meta.url), 'utf8');
  const header = /<header class="rail[\s\S]*?<\/header>/.exec(read('index.html'))[0];
  assert.match(header, /<div class="news none" id="news"><\/div>\s*<div class="lights /);
  assert.match(read('scripts/main.js'), /mountNews\(document\.getElementById\('news'\), store\)/);
});

test('a press lets the sheet down: what is out, what you have, and the two ways to go on', (t) => {
  const made = sign(t, state({ version: '1.0.0', update: NEWER }));
  made.key.click();
  assert.deepEqual(seen(made), { ...LIT, down: true });
  const [name, say] = made.sheet.children;
  assert.equal(name.textContent, 'Howlbox 1.1.0 is out');
  assert.match(say.textContent, /1\.0\.0/);
  assert.deepEqual([made.skip.textContent, made.go.textContent], [text.skipVersion, text.toDownload]);
  made.key.click();
  assert.deepEqual(seen(made), LIT);
});

test('nothing in the sheet can be reached while it is up', (t) => {
  const made = sign(t, state({ update: NEWER }));
  assert.equal(made.sheet.inert, true);
  made.key.click();
  assert.equal(made.sheet.inert, false);
});

test('the sheet goes up at a press anywhere else and at Escape, and not at a press on itself', (t) => {
  const made = sign(t, state({ update: NEWER }));
  made.key.click();
  made.heard.click({ target: made.sheet.children[0] });
  assert.equal(seen(made).down, true);
  made.heard.click({ target: document.body });
  assert.equal(seen(made).down, false);
  made.key.click();
  made.heard.keydown({ key: 'a' });
  assert.equal(seen(made).down, true);
  made.skip.focus();
  made.heard.keydown({ key: 'Escape' });
  assert.equal(seen(made).down, false);
  assert.equal(document.activeElement, made.key, 'the keyboard is back where it came from');
});

test('Escape with the sheet up leaves the keyboard where it is', (t) => {
  const made = sign(t, state({ update: NEWER }));
  document.activeElement = document.body;
  made.heard.keydown({ key: 'Escape' });
  assert.equal(document.activeElement, document.body);
});

/** A press on a key from the keyboard, as the page would have it: its click says so with a `detail` of 0. */
const byKeyboard = (key) => key.listeners.get('click').forEach((listener) => listener({ target: key, detail: 0 }));
const settled = () => new Promise((done) => { setImmediate(done); });

test('the white key opens the download page, and the sign stays: nobody knows yet whether it was installed', async (t) => {
  // null: there is no window to ask, as with made-up data.
  for (const answer of [true, null]) {
    const download = t.mock.method(host, 'download', () => Promise.resolve(answer));
    const made = sign(t, state({ update: NEWER }));
    made.key.click();
    made.go.click();
    await settled();
    assert.equal(download.mock.callCount(), 1);
    assert.deepEqual(download.mock.calls[0].arguments, [], 'the page names no address');
    assert.deepEqual(seen(made), LIT);
    assert.equal(document.activeElement, null, 'a press of the pointer moves no keyboard');
    t.mock.restoreAll();
  }
});

test('from the keyboard the way to the download page leads back to the sign, and not into the shut sheet', async (t) => {
  t.mock.method(host, 'download', () => Promise.resolve(true));
  const made = sign(t, state({ update: NEWER }));
  made.key.click();
  made.go.focus();
  byKeyboard(made.go);
  await settled();
  assert.deepEqual(seen(made), LIT);
  assert.equal(document.activeElement, made.key);
});

test('a download page that did not open is said on the sheet, which stays down, and is forgotten when it goes up', async (t) => {
  t.mock.method(host, 'download', () => Promise.resolve(false));
  const made = sign(t, state({ version: '1.0.0', update: NEWER }));
  made.key.click();
  made.go.click();
  await settled();
  const say = made.sheet.children[1];
  assert.equal(seen(made).down, true);
  assert.equal(say.textContent, text.notOpened);
  assert.equal(say.getAttribute('role'), 'status', 'it is read out');
  made.key.click();
  made.key.click();
  assert.equal(say.textContent, text.stillYours('1.0.0'));
});

test('skipping takes the sign away at once, and it stays away when a snapshot from before says otherwise', async (t) => {
  const skip = t.mock.method(host, 'skip', () => Promise.resolve(true));
  const made = sign(t, state({ update: NEWER }));
  made.key.click();
  made.skip.click();
  assert.deepEqual(skip.mock.calls[0].arguments, ['1.1.0']);
  assert.deepEqual(seen(made), BARE);
  await null;
  made.store.set((before) => ({ ...before, update: { ...NEWER } }));
  assert.deepEqual(seen(made), BARE);
  made.store.set((before) => ({ ...before, update: { version: '1.2.0', skipped: false } }));
  assert.deepEqual(seen(made), LIT, 'the version after it is told of again');
});

test('a version that could not be skipped is told of again', async (t) => {
  t.mock.method(host, 'skip', () => Promise.resolve(false));
  const made = sign(t, state({ update: NEWER }));
  made.key.click();
  made.skip.click();
  await new Promise((done) => { setImmediate(done); });
  assert.deepEqual(seen(made), LIT);
});

test('folded, the panel has no sign, and its sheet does not come back by itself when it is opened again', (t) => {
  const made = sign(t, state({ update: NEWER }));
  made.key.click();
  made.store.set((before) => withUi(before, { compact: true }));
  assert.deepEqual(seen(made), { lit: true, usable: false, down: false });
  made.store.set((before) => withUi(before, { compact: false }));
  assert.deepEqual(seen(made), LIT);
});

test('switching it off in setup takes the sign away, and on again brings it back', (t) => {
  const made = sign(t, state({ update: NEWER }));
  made.store.set((before) => withSettings(before, { updates: false }));
  assert.deepEqual(seen(made), BARE);
  made.store.set((before) => withSettings(before, { updates: true }));
  assert.deepEqual(seen(made), LIT);
});

test('every language says the sheet in few words and without raising its voice', () => {
  for (const { code } of LANGUAGES) {
    const words = stringsFor(code);
    const said = [words.newer('1.1.0'), words.stillYours('1.0.0'), words.skipVersion, words.toDownload, words.notOpened, words.updatesTip];
    for (const line of said) assert.doesNotMatch(line, /[!！]/, code);
    assert.ok(words.skipVersion.length + words.toDownload.length <= 36, `${code}: the two keys fit side by side`);
  }
});
