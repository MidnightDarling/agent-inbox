import assert from 'node:assert/strict';
import { test } from 'node:test';

import { figure } from '../scripts/figures.js';
import { headPart } from '../scripts/views/head.js';
import { page } from './standin.js';

const PICTURE = 'data:image/png;base64,iVBORw0KGgo=';

function onPage(t) {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
}

test("an agent of Hermes shows its own picture, ringed in its color, and sinks into the panel once read", (t) => {
  onPage(t);
  const face = figure('hermes', null, { color: '#7a3ec8', picture: PICTURE });
  assert.equal(face.node.className, 'face');
  assert.equal(face.node.children[0].tagName, 'img');
  assert.equal(face.node.children[0].getAttribute('src'), PICTURE);
  assert.equal(face.node.style.properties.get('--tint'), '#7a3ec8');
  face.light(false);
  assert.ok(face.node.classList.contains('off'));
});

test('an agent drawn as a shape is a ball in its color', (t) => {
  onPage(t);
  const { node } = figure('hermes', null, { color: '#d9542b', picture: null });
  assert.equal(node.tagName, 'svg');
  assert.ok(node.classList.contains('ball'));
  assert.equal(node.style.properties.get('--tint'), '#d9542b');
});

test('without a face, Hermes keeps its own mark, and a bot of Grok keeps its head', (t) => {
  onPage(t);
  assert.equal(figure('hermes', null, null).node.className, 'g3');
  assert.equal(figure('hermes', null, { color: null, picture: null }).node.className, 'g3');
  assert.ok(figure('grok', { id: 'demo-bot' }, { color: '#d9542b', picture: null }).node.classList.contains('head'));
});

test("the title line names the agent that spoke, with no route when it goes through none", (t) => {
  onPage(t);
  const line = headPart({ now: () => 0, text: () => ({ conversation: (app) => app, justNow: 'now', way: {} }) });
  const said = { app: 'hermes', appName: 'Hermes', title: 'Plans', lit: true, bot: null };
  line.update({ ...said, agent: { name: 'scout', route: '', inverse: false, face: { color: '#7a3ec8', picture: PICTURE } } });
  assert.equal(line.node.querySelector('span.ag').textContent, 'scout');
  assert.equal(line.node.querySelector('span.tag'), null);
  // The face stands beside the title, so the name needs no initial of its own.
  assert.equal(line.node.querySelector('span.av'), null);
  assert.equal(line.node.querySelector('span.face img').getAttribute('src'), PICTURE);
  line.update({ ...said, agent: { name: 'muse', route: 'OpenRouter · API', inverse: false, face: null } });
  assert.equal(line.node.querySelector('span.ag').textContent, 'muse');
  assert.equal(line.node.querySelector('span.tag').textContent, 'OpenRouter · API');
  assert.equal(line.node.querySelector('span.av').textContent, 'M');
  assert.equal(line.node.querySelector('span.face'), null);
});
