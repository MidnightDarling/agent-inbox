import assert from 'node:assert/strict';
import { test } from 'node:test';

import { arrival, snapshot } from '../scripts/data/mock.js';
import { groups } from '../scripts/model/inbox.js';
import { cards } from '../scripts/model/usage.js';
import { LANGUAGES, stringsFor } from '../scripts/strings.js';

const NOW = 1_000_000;
const CODES = LANGUAGES.map((language) => language.code);
const HAN = /\p{Script=Han}/u;

/** Every word of the made-up data that a person can read on the panel. */
function words(state) {
  const replies = state.replies.flatMap((reply) => [
    reply.title, reply.body, reply.full ?? '', reply.agent?.route ?? '', reply.bot?.name ?? '',
  ]);
  const usage = Object.values(state.usage).flatMap((entry) => [
    ...entry.windows.map((window) => window.label ?? ''),
  ]);
  const ways = [...state.working.map((one) => one.way), ...Object.values(state.ways)].flatMap((way) => way.stages.flatMap((one) => [one.said, one.what, ...one.deeds.map((deed) => deed.what)]));
  return [...replies, ...usage, ...state.working.map((one) => one.title), ...ways];
}

function arrivals(code) {
  const all = [];
  for (let index = 0, reply; (reply = arrival(index, NOW, code)); index += 1) all.push(reply);
  return all;
}

/** What the made-up data says apart from its wording. */
const shape = (state) => state.replies.map((reply) => [reply.id, reply.app, reply.thread, reply.at, reply.unread, reply.full !== null]);

test('the made-up data speaks every language the panel speaks', () => {
  assert.deepEqual(CODES, ['zh-CN', 'zh-TW', 'en', 'de']);
  for (const code of CODES) {
    const state = snapshot(NOW, code);
    assert.equal(state.settings.language, code);
    for (const reply of state.replies) assert.ok(reply.title && (reply.body || reply.news), `${code}: ${reply.id} has a title and first words`);
  }
});

test('in the made-up data starting at login is off, as it is for everybody who has not switched it on', () => {
  for (const code of CODES) assert.equal(snapshot(NOW, code).settings.startup, false, code);
});

test('the English and the German made-up data hold no Chinese', () => {
  for (const code of ['en', 'de']) {
    const read = [...words(snapshot(NOW, code)), ...arrivals(code).flatMap((reply) => [reply.title, reply.body, reply.agent?.route ?? '', reply.bot?.name ?? ''])];
    assert.deepEqual(read.filter((text) => HAN.test(text)), [], code);
  }
  assert.ok(words(snapshot(NOW, 'zh-CN')).some((text) => HAN.test(text)), 'the Chinese one is in Chinese');
});

test('every language tells the same story', () => {
  const [first, ...rest] = CODES.map((code) => snapshot(NOW, code));
  for (const other of rest) {
    assert.deepEqual(shape(other), shape(first));
    assert.deepEqual(Object.keys(other.usage), Object.keys(first.usage));
  }
  const counts = CODES.map((code) => arrivals(code).map((reply) => reply.app));
  for (const other of counts) assert.deepEqual(other, counts[0]);
});

test('without a language, or with one the panel does not speak, the made-up data is in Chinese as before', () => {
  for (const state of [snapshot(NOW), snapshot(NOW, null), snapshot(NOW, 'fr')]) {
    assert.equal(state.settings.language, 'zh-CN');
    assert.equal(state.replies[0].title, '平台层重构');
  }
  assert.equal(arrival(0, NOW).title, arrival(0, NOW, 'zh-CN').title);
});

test('the made-up data shows all eight sources including a live Build turn in Grok', () => {
  // In the order the panel shows them in (panel_prefs.py).
  const ours = ['claude', 'duet', 'gpt', 'ag', 'grok', 'hermes', 'muse', 'build'];
  for (const code of CODES) {
    const state = snapshot(NOW, code);
    assert.deepEqual(state.apps.map((app) => app.id), ours);
    const { rows } = groups(state, NOW).find((group) => group.app.id === 'grok');
    assert.equal(rows.find((row) => row.kind === 'head' && row.app === 'build').badge, 'claude');
    assert.ok(rows.find((row) => row.app === 'build' && row.live && row.way)?.way.tools.at(-1).running);
    assert.deepEqual([...new Set([...state.replies, ...arrivals(code)].map((reply) => reply.app))].filter((app) => !ours.includes(app)), []);
    assert.deepEqual(Object.keys(state.usage).filter((app) => !ours.includes(app)), []);
  }
});

test('the made-up data shows the usage of every app that has any, and only where a switch was needed is one pressed already', () => {
  const { usage, usageAllowed } = snapshot(NOW, 'en');
  assert.deepEqual(Object.keys(usage).sort(), ['ag', 'claude', 'gpt', 'grok', 'hermes', 'muse']);
  assert.deepEqual(usage.grok.windows.map((window) => window.kind), ['seven_day'], 'Grok Bot writes down its week and nothing else');
  assert.deepEqual([usage.grok.days, usage.grok.onRequest, usageAllowed.grok], [null, false, true]);
  // The week of a single model, Antigravity's limits and those of the plan behind Hermes are known to the vendor's tool alone.
  assert.deepEqual(Object.keys(usage).filter((app) => usage[app].onRequest).sort(), ['ag', 'claude', 'hermes', 'muse']);
});

test('Claude has the week of a single model under its own', () => {
  for (const [code, week] of [['en', 'Fable, this week'], ['de', 'Fable, diese Woche'], ['zh-CN', 'Fable 本周'], ['zh-TW', 'Fable 本週']]) {
    const claude = cards(snapshot(NOW, code), NOW, stringsFor(code)).find((card) => card.app.id === 'claude');
    assert.equal(claude.more.at(-1).label, week);
  }
});

test('Hermes has the card the program makes for it: the limits of a Kimi plan, then its days and its models', () => {
  const state = snapshot(NOW, 'en');
  const card = cards({ ...state, ui: { ...state.ui, view: 'usage', app: 'hermes' } }, NOW, stringsFor('en')).find(({ app }) => app.id === 'hermes');
  assert.deepEqual([card.kind, card.label, ...[...card.more, ...card.others].map((window) => window.label)], ['quota', 'Kimi, this week', 'Kimi, this month', 'Kimi, 5 hours']);
  assert.equal(card.chip, '', 'nothing runs out in the made-up plan');
  // Hermes tells no conversations from subagents, and one sum for a conversation of several days.
  assert.deepEqual([card.ledger.kinds, card.ledger.spread], [[], true]);
  assert.ok(card.ledger.lines.length > 2);
});

test('who took the tokens agrees with the days, in all and model by model', () => {
  const { usage } = snapshot(NOW, 'en');
  const used = (sum) => sum.in - sum.cached + sum.out;
  const told = Object.entries(usage).filter(([, entry]) => entry.ledger);
  assert.deepEqual(told.map(([id]) => id), ['ag', 'hermes']);
  for (const [id, { days, ledger }] of told) {
    const parts = [...ledger.models, ...(ledger.compacting ? [ledger.compacting] : [])];
    for (const name of ['steps', 'in', 'cached', 'out']) assert.equal(Math.round(parts.reduce((all, part) => all + part[name], 0)), Math.round(ledger[name]), `${id}: ${name}`);
    assert.equal(days.reduce((all, day) => all + day.tokens, 0), Math.round(used(ledger)), id);
    assert.deepEqual(ledger.models.map(used), ledger.models.map(used).sort((a, b) => b - a), `${id}: the one that used most first`);
  }
});
