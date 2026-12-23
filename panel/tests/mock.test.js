import assert from 'node:assert/strict';
import { test } from 'node:test';

import { arrival, snapshot } from '../scripts/data/mock.js';
import { LANGUAGES } from '../scripts/strings.js';

const NOW = 1_000_000;
const CODES = LANGUAGES.map((language) => language.code);
const HAN = /\p{Script=Han}/u;

/** Every word of the made-up data that a person can read on the panel. */
function words(state) {
  const replies = state.replies.flatMap((reply) => [
    reply.title, reply.body, reply.full ?? '', ...reply.steps.map((step) => step.label), reply.agent?.route ?? '', reply.bot?.name ?? '',
  ]);
  const usage = Object.values(state.usage).flatMap((entry) => [
    ...(entry.windows ?? []).map((window) => window.label ?? ''), ...(entry.agents ?? []).map((agent) => agent.route),
  ]);
  return [...replies, ...usage];
}

function arrivals(code) {
  const all = [];
  for (let index = 0, reply; (reply = arrival(index, NOW, code)); index += 1) all.push(reply);
  return all;
}

/** What the made-up data says apart from its wording. */
const shape = (state) => state.replies.map((reply) => [reply.id, reply.app, reply.thread, reply.at, reply.unread, reply.steps.length, reply.full !== null]);

test('the made-up data speaks every language the panel speaks', () => {
  assert.deepEqual(CODES, ['zh-CN', 'en', 'de']);
  for (const code of CODES) {
    const state = snapshot(NOW, code);
    assert.equal(state.settings.language, code);
    for (const reply of state.replies) assert.ok(reply.title && reply.body, `${code}: ${reply.id} has a title and first words`);
  }
});

test('the English and the German made-up data hold no Chinese', () => {
  for (const code of ['en', 'de']) {
    const read = [...words(snapshot(NOW, code)), ...arrivals(code).flatMap((reply) => [reply.title, reply.body, reply.agent?.route ?? '', reply.bot?.name ?? ''])];
    assert.deepEqual(read.filter((text) => HAN.test(text)), [], code);
  }
  assert.ok(words(snapshot(NOW, 'zh-CN')).some((text) => HAN.test(text)), 'the Chinese one is in Chinese');
});

test('the three languages tell the same story', () => {
  const [first, ...rest] = CODES.map((code) => snapshot(NOW, code));
  for (const other of rest) {
    assert.deepEqual(shape(other), shape(first));
    assert.deepEqual(Object.keys(other.usage), Object.keys(first.usage));
  }
  const counts = CODES.map((code) => arrivals(code).map((reply) => reply.app));
  assert.deepEqual(counts[1], counts[0]);
  assert.deepEqual(counts[2], counts[0]);
});

test('without a language, or with one the panel does not speak, the made-up data is in Chinese as before', () => {
  for (const state of [snapshot(NOW), snapshot(NOW, null), snapshot(NOW, 'fr')]) {
    assert.equal(state.settings.language, 'zh-CN');
    assert.equal(state.replies[0].title, '平台层重构');
  }
  assert.equal(arrival(0, NOW).title, arrival(0, NOW, 'zh-CN').title);
});

test('the made-up data shows only the five apps we use ourselves', () => {
  // In the order the panel shows them in (panel_prefs.py).
  const ours = ['claude', 'gpt', 'ag', 'grok', 'hermes'];
  for (const code of CODES) {
    const state = snapshot(NOW, code);
    assert.deepEqual(state.apps.map((app) => app.id), ours);
    assert.deepEqual([...new Set([...state.replies, ...arrivals(code)].map((reply) => reply.app))].filter((app) => !ours.includes(app)), []);
    assert.deepEqual(Object.keys(state.usage).filter((app) => !ours.includes(app)), []);
  }
});

test('the made-up data shows the usage of every app that has any, and only where a switch was needed is one pressed already', () => {
  const { usage, usageAllowed } = snapshot(NOW, 'en');
  assert.deepEqual(Object.keys(usage).sort(), ['ag', 'claude', 'gpt', 'grok', 'hermes']);
  assert.deepEqual(usage.grok.windows.map((window) => window.kind), ['seven_day'], 'Grok Bot writes down its week and nothing else');
  assert.deepEqual([usage.grok.days, usage.grok.onRequest, usageAllowed.grok], [null, false, true]);
});
