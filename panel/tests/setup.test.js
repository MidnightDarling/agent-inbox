// The setup view as a whole: what the user can switch there reaches the settings, and its foot is there.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { createStore, withUi } from '../scripts/store.js';
import { LANGUAGES, stringsFor } from '../scripts/strings.js';
import { mountSetup } from '../scripts/views/setup.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');

/** The setup view for a state on a stand-in page, drawn again after every change, in the language of its settings: English unless a test says otherwise. */
function setup(t, overrides = {}) {
  globalThis.document = page();
  document.addEventListener = () => {};
  globalThis.ResizeObserver = class { observe() {} };
  t.after(() => { delete globalThis.document; delete globalThis.ResizeObserver; });
  const root = document.createElement('div');
  document.body.append(root);
  const store = createStore(state({ ...overrides, settings: { language: 'en', ...overrides.settings }, ui: { view: 'setup', ...overrides.ui } }));
  const update = mountSetup(root, store);
  const draw = (next) => update(next, stringsFor(next.settings.language));
  store.subscribe(draw);
  draw(store.get());
  return { root, store };
}

const lineOf = (root, name) => root.querySelectorAll('.line').find((node) => node.querySelector('.sw')?.getAttribute('aria-label') === name);

test('every on-off setting has its switch, and a press changes that setting alone', (t) => {
  for (const name of ['startup', 'sync', 'updates', 'wake', 'perch']) {
    const { root, store } = setup(t);
    const before = store.get().settings;
    const control = root.querySelectorAll('.sw').find((node) => node.getAttribute('aria-label') === text[name]);
    assert.ok(control, `${name} has a switch`);
    assert.equal(control.getAttribute('aria-checked'), 'true');
    control.click();
    assert.deepEqual(store.get().settings, { ...before, [name]: false });
    assert.equal(control.getAttribute('aria-checked'), 'false');
  }
});

test('a setting explains itself under the pointer, except starting at login, whose name says it all', (t) => {
  const { root } = setup(t);
  const tip = (name) => lineOf(root, text[name]).querySelector('.tt');
  for (const name of ['sync', 'updates', 'wake', 'perch']) assert.deepEqual([tip(name).hidden, tip(name).textContent], [false, text[`${name}Tip`]]);
  assert.equal(tip('startup').hidden, true);
});

test('a switch the window has no use for yet is left out', (t) => {
  const { root } = setup(t, { settings: { startup: null } });
  assert.equal(lineOf(root, text.startup).hidden, true);
});

/** What the line of starting at login says under its switch: what is to be seen, and what a screen reader is told. */
function under(root, words = text) {
  const line = lineOf(root, words.startup);
  const seen = line.querySelector('.fold-y');
  return [seen.classList.contains('shut') ? null : seen.querySelector('.why').textContent, line.querySelector('.heard').textContent || null];
}

test('why starting at login could not be switched is said under its switch, in the language of the panel, also when that changes', (t) => {
  for (const why of Object.keys(text.startupRefused)) {
    const { root, store } = setup(t, { settings: { startup: false } });
    assert.deepEqual(under(root), [null, null], 'nothing is said before anything was asked');
    store.set((now) => withUi(now, { refused: { stays: false, why } }));
    assert.deepEqual(under(root), [text.startupRefused[why], text.startupRefused[why]]);
    for (const { code } of LANGUAGES) {
      store.set((now) => ({ ...now, settings: { ...now.settings, language: code } }));
      const words = stringsFor(code);
      assert.deepEqual(under(root, words), [words.startupRefused[why], words.startupRefused[why]], code);
    }
  }
});

test('a reason the panel has no words for is told as one that is not known', (t) => {
  for (const why of ['constructor', 'somethingNew']) {
    const { root } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why } } });
    assert.deepEqual(under(root), [text.startupRefused.failed, text.startupRefused.failed]);
  }
});

test('it stands for as long as the switch stays as it was, whichever way that is', (t) => {
  for (const stays of [false, true]) {
    const { root, store } = setup(t, { settings: { startup: stays }, ui: { refused: { stays, why: 'denied' } } });
    assert.equal(under(root)[1], text.startupRefused.denied);
    // Pressed again, or allowed meanwhile in the system's own settings.
    store.set((now) => ({ ...now, settings: { ...now.settings, startup: !stays } }));
    assert.deepEqual(under(root), [null, null]);
  }
});

test('once the switch has moved it is over, and does not come back with the next press', (t) => {
  const { root, store } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why: 'switchedOff' } } });
  const move = (startup) => store.set((now) => ({ ...now, settings: { ...now.settings, startup } }));
  move(true);
  move(false);
  assert.deepEqual(under(root), [null, null], 'allowed in System Settings meanwhile, and then switched off here');
});

test('an answer that comes while the user looks elsewhere is told when they are back', (t) => {
  const { root, store } = setup(t, { settings: { startup: false }, ui: { view: 'inbox' } });
  store.set((now) => withUi(now, { refused: { stays: false, why: 'denied' } }));
  store.set((now) => withUi(now, { view: 'setup' }));
  assert.equal(under(root)[1], text.startupRefused.denied);
});

test('it is forgotten once the setup view is left, and said again when it happens again', (t) => {
  const { root, store } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why: 'denied' } } });
  store.set((now) => withUi(now, { view: 'inbox' }));
  store.set((now) => withUi(now, { view: 'setup' }));
  assert.deepEqual(under(root), [null, null]);
  store.set((now) => withUi(now, { refused: { stays: false, why: 'denied' } }));
  assert.equal(under(root)[1], text.startupRefused.denied);
});

test('no other line has words under it', (t) => {
  const { root } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why: 'denied' } } });
  assert.equal(root.querySelectorAll('.why').length, 1);
});

test('the foot says which version this is and lets the user look for a newer one', (t) => {
  const { root } = setup(t, { version: '1.0.0' });
  const foot = root.querySelector('.sfoot');
  assert.equal(foot.querySelector('.ver').textContent, 'v1.0.0');
  assert.deepEqual(foot.querySelectorAll('button').map((key) => key.textContent), [text.lookNow, text.quit]);
});
