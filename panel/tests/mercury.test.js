// The line of each app has a colour of its own, and that of GPT is quicksilver, as fine as every other.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { atWork, groups, toggleReply } from '../scripts/model/inbox.js';
import { workingOf } from '../scripts/model/way.js';
import { createStore } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { halfAt, outlineOf, sheen } from '../scripts/views/mercury.js';
import { replyPart } from '../scripts/views/reply.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

const sheet = readFileSync(new URL('../styles/way.css', import.meta.url), 'utf8');

/** One of `app` at work, open on the stand-in page. */
function open(t, app, calm = false) {
  Object.assign(globalThis, { document: page(), matchMedia: () => ({ matches: calm }) });
  t.after(() => { delete globalThis.document; delete globalThis.matchMedia; });
  const stages = ['past', 'here'].map((kind) => ({ kind, said: '', does: 'run', what: '', count: 1, more: 0, less: 0, bad: false, took: 0, deeds: [] }));
  const working = (calls) => workingOf([{ id: 'live:a', app, thread: 'shop', title: 'The shop', at: NOW - 1, work: { model: 'M', calls, earlier: 0, took: null, began: NOW - 30, waits: false, stages } }]);
  const store = createStore(state({ working: working(2) }));
  const line = () => groups(store.get(), NOW).flatMap((group) => group.rows).find((one) => one.id === 'live:a');
  const part = replyPart(line(), { store, now: () => NOW, text: () => stringsFor('en'), strip: '' });
  const inside = ['grp', 'view on', 'shell'].reduce((held, name) => { const node = document.createElement('div'); node.className = name; node.append(held); return node; }, part.node);
  document.body.append(inside);
  store.subscribe(() => part.update(line()));
  part.update(line());
  store.set((before) => toggleReply(before, 'live:a'));
  return { part, go: (calls) => store.set((before) => atWork(before, working(calls))), count: (name) => part.node.querySelectorAll(name).length };
}

test('every app has a colour of its own for its line', () => {
  const colours = ['claude', 'duet', 'gpt', 'ag', 'grok', 'hermes', 'muse'].map((app) => {
    const own = [...sheet.matchAll(/([^{}]+)\{([^{}]*)\}/g)].find(([, names, body]) => names.includes(`.v-${app}`) && body.includes('--near:'));
    assert.ok(own, app);
    return /--near: ([\d ]+);/.exec(own[2])[1];
  });
  assert.equal(new Set(colours).size, 6, 'Duet is Claude too');
});

test('the light on the metal meets itself where its picture is laid end to end', () => {
  for (const x of [0, 0.3, 0.77]) assert.ok(Math.abs(sheen(x, 0) - sheen(x, 1)) < 1e-9);
  const seen = Array.from({ length: 400 }, (_, at) => sheen((at % 20) / 20, Math.floor(at / 20) / 20));
  assert.ok(Math.min(...seen) >= 0 && Math.max(...seen) <= 1);
  assert.ok(Math.max(...seen) - Math.min(...seen) > 0.5, 'it shines, and has its shade');
});

test('the quicksilver is as fine as the other lines, and its drops are as large as their points', () => {
  const hair = Number(/\.band \.hair \{[^}]*stroke-width: ([\d.]+);/.exec(sheet)[1]);
  assert.ok(Math.abs(2 * halfAt(100, []) - hair) < 0.2);
  const point = Number(/r: ([\d.]+), class: 'stop'/.exec(readFileSync(new URL('../scripts/views/band.js', import.meta.url), 'utf8'))[1]);
  assert.ok(Math.abs(halfAt(50, [50]) - point) < 0.1);
  assert.match(outlineOf([{ x: 25.5, y: 0 }, { x: 25.5, y: 2 }], []), /^M[\d. L]+Z$/);
});

test('only the line of GPT is quicksilver, with a drop for each stage in place of a point', (t) => {
  const { count } = open(t, 'gpt');
  assert.deepEqual([count('.metal-rim'), count('.hair'), count('.stop')], [1, 0, 0]);
  const other = open(t, 'claude');
  assert.deepEqual([other.count('.metal-rim'), other.count('.hair'), other.count('.stop')], [0, 1, 1]);
});

test('each thing GPT does is one bead, which is gone once it has arrived', async (t) => {
  const { part, go, count } = open(t, 'gpt');
  assert.equal(count('.band-light'), 1);
  go(4);
  assert.equal(count('.band-light'), 3);
  const flow = part.node.querySelector('.metal-flow');
  assert.ok(flow.played.length && flow.played.every(({ timing }) => timing.iterations === undefined), 'the metal flows along, and does not go on');
  for (const light of part.node.querySelectorAll('.band-light')) for (const bead of light.children) for (const run of bead.played) run.finish();
  await new Promise(setImmediate);
  assert.equal(count('.band-light'), 0);
});

test('where the system asks for reduced motion the quicksilver lies still', (t) => {
  const { part, count } = open(t, 'gpt', true);
  assert.equal(count('.band-light'), 0);
  assert.equal(part.node.querySelector('.metal-flow').played?.length ?? 0, 0);
});
