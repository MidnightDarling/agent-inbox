// The window keys: three lights that grow into keys under the pointer on the open panel, and at a press on the folded one.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { host } from '../scripts/host.js';
import { mountKeys } from '../scripts/keys.js';
import { createStore, withUi } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');

/** The keys for a state on a stand-in page, drawn again after every change. `heard` holds what the page and the panel listen for. */
function keys(t, first) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  globalThis.document = page();
  const heard = { page: {}, panel: {} };
  document.addEventListener = (name, listener) => { heard.page[name] = listener; };
  t.after(() => { delete globalThis.document; });
  const lights = document.createElement('div');
  const panel = document.createElement('main');
  panel.addEventListener = (name, listener) => { heard.panel[name] = listener; };
  const store = createStore(first);
  const clock = { at: 10_000 };
  const update = mountKeys(lights, store, panel, () => clock.at);
  store.subscribe((next) => update(next, text));
  update(first, text);
  const [pin, compact, away, gather] = lights.children;
  return { lights, store, heard, clock, three: [pin, compact, away], gather, tick: (ms) => t.mock.timers.tick(ms) };
}

/** What can be used: the three keys, what takes a press on the lights as one, and whether the lights have become keys. */
const usable = ({ lights, three, gather }) => ({
  three: three.every((key) => !key.inert), gather: !gather.inert, spread: lights.classList.contains('spread') && lights.classList.contains('held'),
  expanded: gather.getAttribute('aria-expanded'),
});

test('on the open panel the three keys are there, each for itself', (t) => {
  const made = keys(t, state());
  assert.deepEqual(usable(made), { three: true, gather: false, spread: false, expanded: 'false' });
  assert.ok(!made.lights.classList.contains('held'));
});

test('on the folded panel the three lights are pressed as one, and that press makes them keys', (t) => {
  const made = keys(t, state({ ui: { compact: true } }));
  assert.deepEqual(usable(made), { three: false, gather: true, spread: false, expanded: 'false' });
  assert.equal(made.gather.children.length, 0, 'nothing is drawn for it: the lights are all there is to see');
  made.gather.click();
  assert.deepEqual(usable(made), { three: true, gather: false, spread: true, expanded: 'true' });
  // Each key knows its place among the three, for leaving and coming back one after the other.
  assert.deepEqual(made.three.map((key) => key.style.properties.get('--j')), [0, 1, 2]);
});

test('spread keys are gathered again by a press anywhere else and by Escape, and not by a press on themselves', (t) => {
  const made = keys(t, state({ ui: { compact: true, keys: true } }));
  made.heard.page.click({ target: made.three[0].children[0] });
  assert.equal(made.store.get().ui.keys, true);
  made.heard.page.click({ target: document.body });
  assert.equal(made.store.get().ui.keys, false);
  made.store.set((before) => withUi(before, { keys: true }));
  made.heard.page.keydown({ key: 'a' });
  assert.equal(made.store.get().ui.keys, true);
  made.heard.page.keydown({ key: 'Escape' });
  assert.equal(made.store.get().ui.keys, false);
});

test('spread keys are gathered once the pointer has stayed off the panel, and not if it comes back', (t) => {
  const made = keys(t, state({ ui: { compact: true, keys: true } }));
  made.heard.panel.mouseleave();
  made.tick(1000);
  made.heard.panel.mouseenter();
  made.tick(2000);
  assert.equal(made.store.get().ui.keys, true);
  made.heard.panel.mouseleave();
  made.tick(1399);
  assert.equal(made.store.get().ui.keys, true);
  made.tick(1);
  assert.equal(made.store.get().ui.keys, false);
});

test('the three lights can be held to drag the window, and are not pressed by that', (t) => {
  const made = keys(t, state({ ui: { compact: true } }));
  const hear = (name, event) => made.gather.listeners.get(name).forEach((listener) => listener(event));
  assert.ok(made.gather.classList.contains('pywebview-drag-region'));
  hear('mousedown', { screenX: 1500, screenY: 50 });
  hear('click', { screenX: 1200, screenY: 400 });
  assert.equal(made.store.get().ui.keys, false);
  hear('mousedown', { screenX: 1200, screenY: 400 });
  hear('click', { screenX: 1200, screenY: 400 });
  assert.equal(made.store.get().ui.keys, true);
});

test('a second press that was meant for the lights reaches no key: they answer once they stand', (t) => {
  // The lights lie where the key that puts the panel away comes to stand.
  const made = keys(t, state({ ui: { compact: true } }));
  made.gather.click();
  made.clock.at += 699;
  made.three[1].children[0].click();
  assert.equal(made.store.get().ui.compact, true);
  made.clock.at += 1;
  made.three[1].children[0].click();
  assert.equal(made.store.get().ui.compact, false);
});

test('pressing the lights twice never puts the panel away: the key that does is still on its way when the second press lands', (t) => {
  // Put away ends the program. The rightmost key starts 60 ms after the first and slides for 520 ms.
  const made = keys(t, state({ ui: { compact: true } }));
  const away = t.mock.method(host, 'putAway', () => true);
  const key = made.three[2].children[0];
  const hear = (name) => key.listeners.get(name).forEach((listener) => listener({ target: key }));
  for (const wait of [120, 276, 490, 579, 699]) {
    made.store.set((before) => withUi(before, { keys: false }));
    made.gather.click();
    made.clock.at += wait;
    hear('mousedown');
    hear('click');
    assert.equal(away.mock.callCount(), 0, `${wait} ms after the first press`);
  }
  // Pressed before the keys were there and let go once they stood: not answered either.
  made.store.set((before) => withUi(before, { keys: false }));
  made.gather.click();
  made.clock.at += 300;
  hear('mousedown');
  made.clock.at += 900;
  hear('click');
  assert.equal(away.mock.callCount(), 0);
  // Once the keys stand, the key alone does what it says.
  made.clock.at += 100;
  hear('mousedown');
  hear('click');
  assert.equal(away.mock.callCount(), 1);
});

test('a press that began before the keys stood is not answered, however late it is let go', (t) => {
  const made = keys(t, state({ ui: { compact: true } }));
  const key = made.three[1].children[0];
  const hear = (name) => key.listeners.get(name).forEach((listener) => listener({ target: key }));
  made.gather.click();
  made.clock.at += 300;
  hear('mousedown');
  made.clock.at += 400;
  hear('click');
  assert.equal(made.store.get().ui.compact, true, 'held past the moment the keys stood, and still not answered');
  hear('mousedown');
  hear('click');
  assert.equal(made.store.get().ui.compact, false, 'a press that begins once they stand is');
});

test('a press of the pointer that was given up outside its key does not cost the keyboard its next press', (t) => {
  // Pressed too early and let go somewhere else, no click follows: what was noted of that press must not outlast it.
  const made = keys(t, state({ ui: { compact: true } }));
  const key = made.three[1].children[0];
  const hear = (name, event = {}) => key.listeners.get(name).forEach((listener) => listener({ target: key, ...event }));
  made.gather.click();
  made.clock.at += 300;
  hear('click', { detail: 0 });
  assert.equal(made.store.get().ui.compact, true, 'the keyboard too is answered only once the keys stand');
  hear('mousedown');
  made.clock.at += 900;
  hear('click', { detail: 0 });
  assert.equal(made.store.get().ui.compact, false, 'Return or Space on the key, once it stands');
});

test('on the open panel a key answers at once', (t) => {
  const made = keys(t, state());
  made.three[1].children[0].click();
  assert.equal(made.store.get().ui.compact, true);
});

test('the key that opens the panel makes the keys lights again as it does so', (t) => {
  const made = keys(t, state({ ui: { compact: true, keys: true } }));
  made.three[1].children[0].click();
  const { compact, keys: spread } = made.store.get().ui;
  assert.deepEqual({ compact, spread }, { compact: false, spread: false });
  assert.deepEqual(usable(made), { three: true, gather: false, spread: false, expanded: 'false' });
});
