// The header: the word and the three marks beside it both lead from view to view.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { el } from '../scripts/dom.js';
import { mountRail, VIEWS } from '../scripts/rail.js';
import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { state } from './helpers.js';
import { page } from './standin.js';

function header(t, view) {
  globalThis.document = page();
  // The window keys listen on the page for a press beside them; nothing here presses there.
  document.addEventListener = () => {};
  t.after(() => { delete globalThis.document; });
  const marks = el('span', { class: 'caret' });
  const drum = el('span', { class: 'drum' }, el('span', { class: 'dstrip' }));
  const node = el('header', { class: 'rail' }, el('div', { class: 'name' }, drum, marks), el('div', { class: 'lights' }));
  const shell = el('main', { class: 'shell' }, node);
  node.closest = () => shell;
  const store = createStore(state({ ui: { view, openTone: 'claude' } }));
  const update = mountRail(node, store);
  const draw = () => update(store.get(), stringsFor('en'));
  store.subscribe(draw);
  draw();
  return { store, marks };
}

test('each of the three marks beside the name leads to its own view, from wherever one is', (t) => {
  for (const from of VIEWS) {
    const { store, marks } = header(t, from);
    assert.equal(marks.children.length, VIEWS.length);
    VIEWS.forEach((view, at) => {
      marks.children[at].click();
      assert.equal(store.get().ui.view, view);
      assert.deepEqual([...marks.children].map((mark) => mark.classList.contains('on')), VIEWS.map((name) => name === view));
    });
  }
});

test('going to another view by a mark shuts an open list of sounds, and the mark of the showing view changes nothing', (t) => {
  const { store, marks } = header(t, 'setup');
  const before = store.get();
  marks.children[VIEWS.indexOf('setup')].click();
  assert.equal(store.get(), before);
  marks.children[VIEWS.indexOf('inbox')].click();
  assert.equal(store.get().ui.openTone, null);
});

test('the marks say where they lead', (t) => {
  const { marks } = header(t, 'inbox');
  assert.deepEqual([...marks.children].map((mark) => mark.getAttribute('title')), ['INBOX', 'USAGE', 'SETUP']);
});

test('the panel is headed HOWL, and the word that turns stands close beside it', () => {
  const read = (name) => readFileSync(new URL(`../${name}`, import.meta.url), 'utf8');
  // No space between them: it would be as wide as a letter. The room is the drum's own.
  assert.match(read('index.html'), /<span class="wm">HOWL<span class="drum" role="group">/);
  const drum = /^\.drum \{([^}]*)\}/m.exec(read('styles/rail.css'))[1];
  assert.match(drum, /margin-left: 5px;/);
});
