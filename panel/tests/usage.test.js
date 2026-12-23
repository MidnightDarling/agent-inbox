import assert from 'node:assert/strict';
import { test } from 'node:test';

import { TICKS, cards, elapsedShare, hasUsage, kindOf, pace, percent, quota, ruler } from '../scripts/model/usage.js';
import { stringsFor } from '../scripts/strings.js';
import { askCard, quotaCard } from '../scripts/views/usage-card.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

const zh = stringsFor('zh-CN');
const en = stringsFor('en');

test('the ruler holds 69 ticks and puts its parts on five-pixel steps', () => {
  assert.equal(TICKS, 69);
  assert.deepEqual(ruler(62, 0.76), { fill: 212, head: 215, rest: 240, marker: 261 });
  assert.deepEqual(ruler(0, 0), { fill: 0, head: 0, rest: 25, marker: 1 });
});

test('a full window keeps room at the end of the ruler for the app figure', () => {
  const full = ruler(100, 1);
  assert.equal(full.head, (TICKS - 5) * 5);
  assert.equal(full.marker, (TICKS - 1) * 5 + 1);
});

test('without a reset time there is no marker and no share of time run', () => {
  assert.equal(elapsedShare({ span: 18000, resetsAt: null }, NOW), null);
  assert.equal(ruler(40, null).marker, null);
});

test('the share of time run stays between nothing and all of it', () => {
  assert.equal(elapsedShare({ span: 100, resetsAt: NOW + 25 }, NOW), 0.75);
  assert.equal(elapsedShare({ span: 100, resetsAt: NOW + 500 }, NOW), 0);
  assert.equal(elapsedShare({ span: 100, resetsAt: NOW - 500 }, NOW), 1);
});

test('a figure from outside becomes a whole percentage between 0 and 100', () => {
  assert.deepEqual([61.6, -4, 250, NaN, undefined, '7'].map(percent), [62, 0, 100, 0, 0, 0]);
});

test('pace names the window that runs out first, and none when all will last', () => {
  const slow = { used: 38, share: 4.6 / 7, span: 7 * 86400 };
  const fast = { used: 73, share: 1.5 / 7, span: 7 * 86400 };
  assert.equal(pace([slow]), null);
  const soonest = pace([slow, fast]);
  assert.equal(soonest.window, fast);
  assert.ok(Math.abs(soonest.hoursLeft - (27 / (73 / 36))) < 1e-9);
});

test('a quota card warns with the window that runs out, otherwise says when the first one resets', () => {
  const calm = quota(state().usage.claude, NOW, zh, 'zh-CN');
  assert.deepEqual([calm.label, calm.percent, calm.chip, calm.reset], ['本周', 38, '', '2 天后重置']);
  assert.deepEqual(calm.more.map((line) => [line.label, line.percent, line.chip, line.reset]), [['5 小时', 62, '', '1 小时 12 分后重置']]);
  assert.deepEqual(calm.others, []);
  const warned = quota(state().usage.gpt, NOW, zh, 'zh-CN');
  assert.equal(warned.chip, '本周 13 小时后用完');
});

/** The names of a card's large figures, and those of the small ones beside the first. */
const names = (card) => [[card, ...card.more].map((line) => line.label), card.others.map((window) => window.label)];
const limit = (kind, used, group = null, left = 3600) => ({ kind, used, span: { five_hour: 18000, seven_day: 604800, month: 30 * 86400 }[kind], resetsAt: NOW + left, group });
const drawn = (...windows) => quota({ windows, onRequest: true, updatedAt: NOW }, NOW, en, 'en');

test('the weeks have the large figures, for they are what a person plans by', () => {
  assert.deepEqual(names(drawn(limit('five_hour', 0), limit('seven_day', 72), limit('seven_day', 94, 'Fable'))), [['This week', 'Fable, this week'], ['5 hours']]);
  assert.deepEqual(names(drawn(limit('five_hour', 7, 'Kimi'), limit('seven_day', 10, 'Kimi'), limit('month', 40, 'Kimi'))), [['Kimi, this week', 'Kimi, this month'], ['Kimi, 5 hours']]);
  assert.deepEqual(names(drawn(limit('seven_day', 1), limit('seven_day', 2, 'Fable'), limit('seven_day', 3, 'Opus'))), [['This week', 'Fable, this week', 'Opus, this week'], []], 'each week has its line');
});

test('beside a single week the five hours have a line, too, and what an app offers of other makers stays small', () => {
  const ag = drawn(limit('five_hour', 23), limit('seven_day', 55), limit('five_hour', 0, 'third_party'), limit('seven_day', 0, 'third_party'));
  assert.deepEqual(names(ag), [['This week', '5 hours'], ['Claude, this week', 'Claude, 5 hours']]);
  assert.deepEqual(ag.resets.map((reset) => reset.label), ['This week', '5 hours', 'Claude, this week', 'Claude, 5 hours']);
  assert.deepEqual(names(drawn(limit('seven_day', 34))), [['This week'], []], 'many accounts of Codex have no five hours, and then nothing is said of them');
  assert.deepEqual(names(drawn(limit('five_hour', 1, 'third_party'))), [['Claude, 5 hours'], []], 'where there is nothing else it is large');
});

test('a warning stands on the line of the window it is about, and on the first where that one is small', () => {
  const week = 4 * 86400;
  const fable = drawn(limit('five_hour', 0), limit('seven_day', 20, null, week), limit('seven_day', 94, 'Fable', week));
  assert.deepEqual([fable.chip, fable.more[0].chip], ['', 'Fable, this week runs out in 5 h']);
  assert.equal(fable.reset, 'resets in 4 d');
  const small = drawn(limit('five_hour', 100), limit('seven_day', 20, null, week), limit('seven_day', 21, 'Fable', week));
  assert.deepEqual([small.chip, small.more[0].chip], ['5 hours used up', '']);
});

test('each large figure has a ruler of its own with the figure of the app on it, and is read out with its reset', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const card = quotaCard('claude', { store: { set: () => {} }, refresh: () => {}, allow: () => {} });
  const root = document.createElement('div');
  root.append(...card.nodes);
  const show = (...windows) => card.update({ app: { id: 'claude', name: 'Claude Code' }, open: true, hero: true, ...drawn(...windows) }, en);
  const count = (selector) => root.querySelectorAll(selector).length;
  show(limit('five_hour', 0), limit('seven_day', 72), limit('seven_day', 94, 'Fable'));
  assert.deepEqual([count('.rul'), count('.run'), count('.upct')], [2, 2, 2]);
  assert.match(root.querySelector('.ubtn').getAttribute('aria-label'), /This week: 72% used.*Fable, this week: 94% used.*5 hours: 0% used$/, 'the small ones are read out, too');
  /** What stands on each line: its name, its figure, its words and what they are, whether they make room for the refresh key, how many signs end it, and its ruler. */
  const lines = () => root.querySelectorAll('.uln').map((node) => {
    const [name, words, ...signs] = node.querySelector('.wa').children;
    return [name.textContent, node.querySelector('.upct').children[0].data, words.className, words.textContent, node.querySelector('.wa').classList.contains('man'), signs.length, node.querySelector('.rf').style.width];
  });
  const width = (used) => `${ruler(used, null).fill}px`;
  assert.deepEqual(lines(), [
    ['This week', '72', 'urst', 'resets in 1 h 00 min', true, 1, width(72)],
    ['Fable, this week', '94', 'urst', 'resets in 1 h 00 min', false, 0, width(94)],
  ]);
  show(limit('five_hour', 0), limit('seven_day', 73), limit('seven_day', 100, 'Fable'));
  assert.deepEqual(lines()[1], ['Fable, this week', '100', 'uchip', 'Fable, this week used up', false, 0, width(100)], 'a line that is there is drawn again');
  show(limit('seven_day', 72));
  assert.deepEqual([count('.rul'), count('.run')], [1, 1], 'a line that is gone leaves nothing behind');
});

test('an app that writes down nothing but its week has a card with that week alone, and it says how old it is', () => {
  const week = { kind: 'seven_day', used: 42, span: 7 * 86400, resetsAt: NOW + 2 * 86400, group: null };
  const card = (age) => {
    const usage = { grok: { windows: [week], days: null, onRequest: false, updatedAt: NOW - age } };
    return cards(state({ apps: [{ id: 'grok', name: 'Grok' }], usage, usageAllowed: { grok: true }, ui: { view: 'usage', app: 'grok' } }), NOW, en)[0];
  };
  const fresh = card(60);
  assert.deepEqual([fresh.kind, fresh.label, fresh.figure, fresh.reset, fresh.chip], ['quota', 'This week', '42', 'resets in 2 d', '']);
  assert.deepEqual([fresh.others, fresh.days, fresh.ledger, fresh.canAsk, fresh.onRequest], [[], null, null, false, false]);
  assert.equal(card(3 * 3600).reset, 'updated 3 h ago');
});

const byDay = (...tokens) => tokens.map((count, at) => ({ date: `2027-01-${String(9 + at).padStart(2, '0')}`, tokens: count }));
const withDays = (days, words = zh, language = 'zh-CN') => quota({ windows: [{ kind: 'five_hour', used: 5, span: 18000, resetsAt: NOW + 60 }], days }, NOW, words, language).days;

test('the last days stand beside the busiest one, a small day still shows a dot, and an empty one none', () => {
  const { columns } = withDays(byDay(0, 1000, 6e6, 12e6, 3e6));
  assert.deepEqual(columns.map((day) => day.dots), [0, 1, 3, 6, 2]);
  // 9 January 2027 is a Saturday; the last day given is today.
  assert.deepEqual(columns.map((day) => day.label), ['六', '日', '一', '二', '三']);
  assert.deepEqual(columns.map((day) => day.today), [false, false, false, false, true]);
});

test('the days say their amounts and their sum in the words of the language', () => {
  const days = withDays(byDay(2100000, 13300000), en, 'en');
  assert.equal(days.total, '15.4M');
  assert.deepEqual(days.columns.map((day) => day.amount), ['2.1M tokens', '13.3M tokens']);
  assert.equal(days.aria, 'Last 7 days: S 2.1M tokens, S 13.3M tokens');
});

test('days that make no sense are left out, and where none is left there is nothing to show', () => {
  assert.equal(withDays([...byDay(5), { date: 'today', tokens: 9 }, { date: '2027-01-10', tokens: -1 }, { date: '2027-01-11', tokens: 'many' }, null]).columns.length, 1);
  for (const none of [undefined, null, [], 'days', byDay(0, 0)]) assert.equal(withDays(none), null);
});

test('which card an app gets', () => {
  assert.equal(kindOf(undefined, true), null);
  assert.equal(kindOf({ agents: [{ name: 'a', route: 'b' }] }, false), 'agents');
  assert.equal(kindOf({ agents: [] }, true), null);
  assert.equal(kindOf({ windows: [{}] }, true), 'quota');
  assert.equal(kindOf({ windows: [{}] }, false), 'ask');
  assert.equal(kindOf({ windows: [] }, true), null);
});

test('with every app on screen, apps that would have to ask first are left out', () => {
  const all = cards(state(), NOW, zh);
  assert.deepEqual(all.map((card) => [card.app.id, card.kind, card.shown]), [['claude', 'quota', true], ['gpt', 'ask', false], ['hermes', 'agents', true]]);
  assert.equal(all[0].open, true);
  assert.equal(all[0].hero, false);
  assert.equal(hasUsage(state(), 'gpt'), false);
});

test('a chosen app shows only its own card: the hero when it has figures, the switch when it must ask', () => {
  const claude = cards(state({ ui: { app: 'claude', openUsage: null } }), NOW, zh);
  assert.deepEqual(claude.map((card) => [card.app.id, card.shown]), [['claude', true], ['gpt', false], ['hermes', false]]);
  assert.equal(claude[0].hero, true);
  assert.equal(claude[0].open, true);
  const gpt = cards(state({ ui: { app: 'gpt' } }), NOW, zh);
  assert.deepEqual(gpt.map((card) => [card.app.id, card.kind, card.shown]), [['claude', 'quota', false], ['gpt', 'ask', true], ['hermes', 'agents', false]]);
});

test('a window that is used up says so instead of counting down to running out', () => {
  const card = quota({ windows: [{ kind: 'five_hour', used: 100, span: 18000, resetsAt: NOW + 3600 }] }, NOW, zh, 'zh-CN');
  assert.equal(card.chip, '5 小时已用完');
});

test('figures fetched on request say how old they are, in words that still read right a day later', () => {
  const entry = (age) => ({ windows: [{ kind: 'five_hour', used: 5, span: 18000, resetsAt: NOW + 60 }], onRequest: true, updatedAt: NOW - age });
  assert.equal(quota(entry(10), NOW, zh, 'zh-CN').updated, '刚刚更新');
  assert.equal(quota(entry(180), NOW, zh, 'zh-CN').updated, '3 分钟前更新');
  assert.equal(quota(entry(30 * 3600), NOW, zh, 'zh-CN').updated, '30 小时前更新');
  assert.equal(quota({ ...entry(0), updatedAt: null }, NOW, zh, 'zh-CN').updated, '');
});

test('a recorded figure that is no longer fresh says how old it is instead of counting down', () => {
  const entry = (age, resetsAt) => ({ windows: [{ kind: 'five_hour', used: 5, span: 18000, resetsAt }], updatedAt: NOW - age });
  assert.equal(quota(entry(60, NOW + 3600), NOW, zh, 'zh-CN').reset, '1 小时 00 分后重置');
  assert.equal(quota(entry(3 * 3600, NOW + 3600), NOW, zh, 'zh-CN').reset, '3 小时前更新');
  assert.equal(quota(entry(60, null), NOW, zh, 'zh-CN').reset, '1 分钟前更新');
});

test('a figure that is no longer fresh says how old it is beside a warning, too', () => {
  const entry = (age, used) => ({ windows: [{ kind: 'five_hour', used, span: 18000, resetsAt: NOW + 3600 }], onRequest: true, updatedAt: NOW - age });
  const card = (age, used) => { const { label, chip, reset } = quota(entry(age, used), NOW, zh, 'zh-CN'); return [label, chip, reset]; };
  assert.deepEqual(card(2 * 3600, 95), ['5 小时 · 2 小时前更新', '5 小时 13 分钟后用完', '2 小时前更新']);
  assert.deepEqual(card(60, 95).slice(0, 2), ['5 小时', '5 小时 13 分钟后用完'], 'a fresh one has nothing to say');
  assert.deepEqual(card(2 * 3600, 5), ['5 小时', '', '2 小时前更新'], 'and without a warning its age stands in the usual place');
});

test('a window is called by its own label, else by its kind, else by its length', () => {
  const windows = [
    { kind: 'five_hour', used: 1, span: 18000, resetsAt: NOW + 60 },
    { kind: 'five_hour', label: '第三方 5 小时', used: 2, span: 18000, resetsAt: NOW + 60 },
    { kind: 'window', used: 3, span: 30 * 86400, resetsAt: NOW + 60 },
    { kind: 'window', used: 4, span: 3 * 3600, resetsAt: NOW + 60 },
    { kind: 'toString', used: 5, resetsAt: null },
  ];
  const card = quota({ windows }, NOW, zh, 'zh-CN');
  assert.equal(card.more[0].label, '5 小时');
  assert.deepEqual([card.label, ...card.others.map((window) => window.label)], ['30 天', '第三方 5 小时', '3 小时', 'toString']);
});

test('an app whose vendor has to be asked offers the switch first, and shows figures once it has them', () => {
  assert.equal(kindOf({ windows: [], askable: true }, false), 'ask');
  assert.equal(kindOf({ windows: [], askable: true }, true), null, 'allowed, and the answer has not come yet');
  assert.equal(kindOf({ windows: [{}], askable: true }, true), 'quota');
  assert.equal(kindOf({ windows: [] }, false), null);
  assert.equal(kindOf({ windows: [], onRequest: true }, true), 'ask', 'the leave is there, and an answer is awaited');
  assert.equal(kindOf({ windows: [], onRequest: true, signedOut: true }, true), 'ask', 'or cannot come, because nobody signed in to the tool');
});

test('a window of another allowance of the same app says which one', () => {
  const windows = [
    { kind: 'five_hour', used: 0, span: 18000, resetsAt: NOW + 60, group: null },
    { kind: 'seven_day', used: 44, span: 604800, resetsAt: NOW + 86400, group: null },
    { kind: 'five_hour', used: 0, span: 18000, resetsAt: null, group: 'third_party' },
    { kind: 'seven_day', used: 89, span: 604800, resetsAt: NOW + 86400, group: 'third_party' },
    { kind: 'seven_day', used: 5, span: 604800, resetsAt: NOW + 86400, group: 'Imagen' },
  ];
  const card = quota({ windows }, NOW, zh, 'zh-CN');
  assert.deepEqual(names(card), [['本周', 'Imagen 本周'], ['Claude 本周', '5 小时', 'Claude 5 小时']]);
  // 89 % used with six of seven days gone: at that rate the last 11 % lasts under a day.
  assert.equal(card.chip, 'Claude 本周 18 小时后用完');
});

test('a hybrid card with local figures offers the live-usage switch until live asking is on', () => {
  const localOnly = quota({ windows: [{ kind: 'five_hour', used: 10, span: 18000, resetsAt: NOW + 60 }], askable: true, onRequest: false }, NOW, zh, 'zh-CN');
  assert.equal(localOnly.canAsk, true);
  assert.equal(localOnly.onRequest, false);
  const live = quota({ windows: [{ kind: 'five_hour', used: 10, span: 18000, resetsAt: NOW + 60 }], onRequest: true }, NOW, zh, 'zh-CN');
  assert.equal(live.canAsk, false);
  assert.equal(live.onRequest, true);
});

test('gateway spend limits keep their period, draw a full bar past 100%, warn of overage, and omit span when period is unknown', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const env = { store: { set: () => {} }, refresh: () => {}, allow: () => {} };
  const mounted = quotaCard('claude', env);
  const root = document.createElement('div');
  root.append(...mounted.nodes);

  // Step 1: 92% of a daily spend limit resetting in 1 hour.
  const first = quota({ windows: [{ kind: 'spend_day', used: 92, span: 86400, resetsAt: NOW + 3600 }], updatedAt: NOW }, NOW, zh, 'zh-CN');
  mounted.update({ app: { id: 'claude', name: 'Claude Code' }, open: true, hero: true, ...first }, zh);
  assert.equal(first.label, '每日限额');
  assert.equal(first.percent, 92);
  assert.equal(first.chip, '');
  assert.equal(root.querySelector('.ubtn').getAttribute('aria-label'), 'Claude Code 的用量, 每日限额已用 92%, 1 小时 00 分后重置');

  // Step 2: consecutive update reaches 105% overage on the same daily spend limit.
  const second = quota({ windows: [{ kind: 'spend_day', used: 105, span: 86400, resetsAt: NOW + 3600 }], updatedAt: NOW + 10 }, NOW + 10, zh, 'zh-CN');
  mounted.update({ app: { id: 'claude', name: 'Claude Code' }, open: true, hero: true, ...second }, zh);
  assert.equal(second.label, '每日限额');
  assert.equal(second.percent, 105);
  assert.equal(second.chip, '每日限额已超额');
  assert.deepEqual(second.ruler.fill, ruler(100, second.ruler.marker).fill, 'the ruler fills to 100% without overflowing');
  assert.equal(root.querySelector('.ubtn').getAttribute('aria-label'), 'Claude Code 的用量, 每日限额已用 105%, 每日限额已超额');

  // Omitted period uses neutral label and no guessed span/marker, and secondary pills cap bar width at 100%.
  const unperioded = quota({
    windows: [
      { kind: 'five_hour', used: 20, span: 18000, resetsAt: NOW + 3600 },
      { kind: 'spend_limit', used: 112, span: null, resetsAt: NOW + 3600 },
    ],
    updatedAt: NOW,
  }, NOW, zh, 'zh-CN');
  mounted.update({ app: { id: 'claude', name: 'Claude Code' }, open: true, hero: true, ...unperioded }, zh);
  assert.equal(unperioded.others[0].label, '花费上限');
  assert.equal(unperioded.others[0].percent, 112);
  assert.equal(unperioded.others[0].fill, 100);
  assert.equal(unperioded.chip, '花费上限已超额');
  assert.equal(unperioded.resets[1].degrees, 0);
  assert.equal(root.querySelector('.pl i').style.width, '100%');
});

test('Claude tells the weekly limit of a single model beside its own, by the name of the model', () => {
  const week = (used, group = null) => ({ kind: 'seven_day', used, span: 604800, resetsAt: NOW + 86400, group });
  const told = (words, language) => { const card = quota({ windows: [week(41), week(44, 'Fable')] }, NOW, words, language); return [card.label, card.more[0].label, card.more[0].percent]; };
  assert.deepEqual(told(zh, 'zh-CN'), ['本周', 'Fable 本周', 44]);
  assert.deepEqual(told(en, 'en'), ['This week', 'Fable, this week', 44]);
  assert.deepEqual(told(stringsFor('de'), 'de'), ['Diese Woche', 'Fable, diese Woche', 44]);
});

test('the limits of the plan Hermes runs on carry its name, and the month has one, too', () => {
  const entry = { updatedAt: NOW, windows: [limit('five_hour', 7, 'Kimi', 7200), limit('seven_day', 10, 'Kimi', 100800), limit('month', 40, 'Kimi', 5 * 86400)] };
  const told = (words, language) => { const card = quota(entry, NOW, words, language); return [card, ...card.more, ...card.others].map((window) => `${window.label} ${window.percent}`); };
  assert.deepEqual(told(zh, 'zh-CN'), ['Kimi 本周 10', 'Kimi 本月 40', 'Kimi 5 小时 7']);
  assert.deepEqual(told(en, 'en'), ['Kimi, this week 10', 'Kimi, this month 40', 'Kimi, 5 hours 7']);
  assert.deepEqual(told(stringsFor('de'), 'de'), ['Kimi, diese Woche 10', 'Kimi, dieser Monat 40', 'Kimi, 5 Stunden 7']);
  const calm = quota(entry, NOW, zh, 'zh-CN');
  assert.deepEqual([calm.chip, calm.more[0].chip], ['', ''], 'at this rate all three last until they reset');
  entry.windows[2].used = 90;
  assert.match(quota(entry, NOW, zh, 'zh-CN').more[0].chip, /Kimi 本月/, 'the month warns as well');
});

test('a figure that is older than the rest of its card says so itself', () => {
  const window = (kind, used, extra = {}) => ({ kind, used, span: kind === 'five_hour' ? 18000 : 604800, resetsAt: NOW + 3600, group: null, ...extra });
  const old = { updatedAt: NOW - 3 * 86400 };
  const card = (...windows) => quota({ windows, onRequest: true, updatedAt: NOW - 60 }, NOW, zh, 'zh-CN');
  const model = card(window('seven_day', 8), window('seven_day', 4, { group: 'Fable', ...old }));
  assert.deepEqual([model.reset, model.more[0].label, model.more[0].reset], ['1 小时 00 分后重置', 'Fable 本周', '3 天前更新'], 'a large figure says it where it always does');
  assert.deepEqual(model.resets.map((reset) => reset.label), ['本周', 'Fable 本周'], 'once is enough');
  const small = (...third) => card(window('seven_day', 4), window('seven_day', 4, { group: 'Fable' }), ...third).others[0].label;
  assert.equal(small(window('five_hour', 8, old)), '5 小时 · 3 天前更新', 'a small one behind its name');
  assert.equal(small(window('five_hour', 8, { updatedAt: NOW - 300 })), '5 小时', 'a few minutes are not worth a word');
  const whole = quota({ windows: [window('five_hour', 8), window('seven_day', 4), window('seven_day', 4, { group: 'Fable' })], ...old }, NOW, zh, 'zh-CN');
  assert.deepEqual([whole.reset, whole.others[0].label], ['3 天前更新', '5 小时'], 'and for a card that is old as a whole the large ones will do');
});

test('a tool that cannot answer until the user did something is told of by its name, with the command that helps', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const env = { store: { set: () => {} }, refresh: () => {}, allow: () => {} };
  const cases = [['claude', { signedOut: true }, 'claude auth login'], ['grok', { signedOut: true }, 'grok login'], ['grok', { tooOld: true }, 'grok update']];
  for (const [id, stuck, command] of cases) {
    const card = askCard(id, env);
    const root = document.createElement('div');
    root.append(...card.nodes);
    const said = () => root.querySelector('.uask').children[1].textContent;
    for (const code of ['zh-CN', 'en', 'de']) {
      const words = stringsFor(code);
      card.update({ app: { id, name: 'An app' }, ...stuck }, words);
      assert.ok(said().startsWith(`${id} `) && said().includes(command), `${code}: ${said()}`);
      assert.equal(root.querySelector('.usw').hidden, true);
      card.update({ app: { id, name: 'An app' }, waits: true }, words);
      assert.deepEqual([said(), root.querySelector('.usw').hidden], [words.waitsFor(id), true]);
      card.update({ app: { id, name: 'An app' } }, words);
      assert.equal(root.querySelector('.usw').hidden, false);
      assert.match(said(), new RegExp(id));
    }
  }
});

test('both vendor switches tell the user before pressing that querying goes online via the vendor tool', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const env = { store: { set: () => {} }, refresh: () => {}, allow: () => {} };

  const ask = askCard('gpt', env);
  const askRoot = document.createElement('div');
  askRoot.append(...ask.nodes);
  for (const [code, visible, aria] of [
    ['zh-CN', '通过 Codex 联网查询用量', '通过 Codex 联网查询 GPT 的用量'],
    ['en', 'Query usage online via Codex', 'Query GPT usage online via Codex'],
    ['de', 'Nutzung online über Codex abfragen', 'Nutzung von GPT online über Codex abfragen'],
  ]) {
    const words = stringsFor(code);
    ask.update({ app: { id: 'gpt', name: 'GPT' } }, words);
    assert.equal(askRoot.querySelector('.uask').children[1].textContent, visible);
    assert.equal(askRoot.querySelector('.usw').getAttribute('aria-label'), aria);
  }

  const hybrid = quotaCard('gpt', env);
  const hybridRoot = document.createElement('div');
  hybridRoot.append(...hybrid.nodes);
  const model = quota({ windows: [{ kind: 'five_hour', used: 10, span: 18000, resetsAt: NOW + 60 }], askable: true, onRequest: false }, NOW, zh, 'zh-CN');
  hybrid.update({ app: { id: 'gpt', name: 'GPT' }, open: true, hero: true, ...model }, zh);
  assert.equal(hybridRoot.querySelector('.uask-live').hidden, false);
  assert.equal(hybridRoot.querySelector('.uask-live').children[0].textContent, '通过 Codex 联网查询用量');
  assert.equal(hybridRoot.querySelector('.uask-live .usw').getAttribute('aria-label'), '通过 Codex 联网查询 GPT 的用量');
});
