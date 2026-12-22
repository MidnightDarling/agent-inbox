// The setup view as a whole: what the user can switch there reaches the settings, and its foot is there.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { mountSetup } from '../scripts/views/setup.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');

/** The setup view for a state on a stand-in page, drawn again after every change. */
function setup(t, overrides = {}) {
  globalThis.document = page();
  document.addEventListener = () => {};
  globalThis.ResizeObserver = class { observe() {} };
  t.after(() => { delete globalThis.document; delete globalThis.ResizeObserver; });
  const root = document.createElement('div');
  document.body.append(root);
  const store = createStore(state({ ...overrides, ui: { view: 'setup' } }));
  const update = mountSetup(root, store);
  store.subscribe((next) => update(next, text));
  update(store.get(), text);
  return { root, store };
}

test('every on-off setting has its switch, says what it does, and a press changes that setting alone', (t) => {
  for (const name of ['startup', 'sync', 'updates', 'wake', 'perch']) {
    const { root, store } = setup(t);
    const before = store.get().settings;
    const control = root.querySelectorAll('.sw').find((node) => node.getAttribute('aria-label') === text[name]);
    assert.ok(control, `${name} has a switch`);
    assert.equal(control.getAttribute('aria-checked'), 'true');
    assert.ok(root.querySelectorAll('.tt').some((node) => node.textContent === text[`${name}Tip`]), `${name} explains itself`);
    control.click();
    assert.deepEqual(store.get().settings, { ...before, [name]: false });
    assert.equal(control.getAttribute('aria-checked'), 'false');
  }
});

test('a switch the window has no use for yet is left out', (t) => {
  const { root } = setup(t, { settings: { startup: null } });
  const line = root.querySelectorAll('.line').find((node) => node.querySelector('.sw')?.getAttribute('aria-label') === text.startup);
  assert.equal(line.hidden, true);
});

test('the foot says which version this is and lets the user look for a newer one', (t) => {
  const { root } = setup(t, { version: '1.0.0' });
  const foot = root.querySelector('.sfoot');
  assert.equal(foot.querySelector('.ver').textContent, 'v1.0.0');
  assert.deepEqual(foot.querySelectorAll('button').map((key) => key.textContent), [text.lookNow, text.quit]);
});
