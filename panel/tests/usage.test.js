import assert from 'node:assert/strict';
import { test } from 'node:test';

import { TICKS, cards, elapsedShare, hasUsage, kindOf, pace, percent, quota, ruler } from '../scripts/model/usage.js';
import { stringsFor } from '../scripts/strings.js';
import { NOW, state } from './helpers.js';

const zh = stringsFor('zh-CN');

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
  assert.equal(calm.chip, '');
  assert.equal(calm.reset, '1 小时 12 分后重置');
  assert.equal(calm.percent, 62);
  assert.deepEqual(calm.others.map((window) => [window.label, window.percent]), [['本周', 38]]);
  const warned = quota(state().usage.gpt, NOW, zh, 'zh-CN');
  assert.equal(warned.chip, '本周 13 小时后用完');
});

test('days without a figure show no dots, and a small figure still shows one', () => {
  const card = quota({ windows: [{ kind: 'five_hour', used: 5, span: 18000, resetsAt: NOW + 60 }], week: { values: [3, 0, 100], today: 2 } }, NOW, zh, 'zh-CN');
  assert.deepEqual(card.days.map((day) => day.dots), [1, 0, 6, 0, 0, 0, 0]);
  assert.deepEqual(card.days.map((day) => day.today), [false, false, true, false, false, false, false]);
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
  const entry = (age, resetsAt) => ({ windows: [{ kind: 'five_hour', used: 5, span: 18000, resetsAt }], week: null, updatedAt: NOW - age });
  assert.equal(quota(entry(60, NOW + 3600), NOW, zh, 'zh-CN').reset, '1 小时 00 分后重置');
  assert.equal(quota(entry(3 * 3600, NOW + 3600), NOW, zh, 'zh-CN').reset, '3 小时前更新');
  assert.equal(quota(entry(60, null), NOW, zh, 'zh-CN').reset, '1 分钟前更新');
});

test('an app that keeps no record of the week has no week to show', () => {
  assert.equal(quota({ windows: [{ kind: 'five_hour', used: 5, span: 18000, resetsAt: NOW + 60 }], week: null }, NOW, zh, 'zh-CN').days, null);
});

test('a window is called by its own label, else by its kind, else by its length', () => {
  const windows = [
    { kind: 'five_hour', used: 1, span: 18000, resetsAt: NOW + 60 },
    { kind: 'five_hour', label: '第三方 5 小时', used: 2, span: 18000, resetsAt: NOW + 60 },
    { kind: 'window', used: 3, span: 30 * 86400, resetsAt: NOW + 60 },
    { kind: 'window', used: 4, span: 3 * 3600, resetsAt: NOW + 60 },
    { kind: 'toString', used: 5, resetsAt: null },
  ];
  const card = quota({ windows, week: null }, NOW, zh, 'zh-CN');
  assert.deepEqual([card.label, ...card.others.map((window) => window.label)], ['5 小时', '第三方 5 小时', '30 天', '3 小时', 'toString']);
});

test('an app whose vendor has to be asked offers the switch first, and shows figures once it has them', () => {
  assert.equal(kindOf({ windows: [], askable: true }, false), 'ask');
  assert.equal(kindOf({ windows: [], askable: true }, true), null, 'allowed, and the answer has not come yet');
  assert.equal(kindOf({ windows: [{}], askable: true }, true), 'quota');
  assert.equal(kindOf({ windows: [] }, false), null);
});

test('a window of another allowance of the same app says which one', () => {
  const windows = [
    { kind: 'five_hour', used: 0, span: 18000, resetsAt: NOW + 60, group: null },
    { kind: 'seven_day', used: 44, span: 604800, resetsAt: NOW + 86400, group: null },
    { kind: 'five_hour', used: 0, span: 18000, resetsAt: null, group: 'third_party' },
    { kind: 'seven_day', used: 89, span: 604800, resetsAt: NOW + 86400, group: 'third_party' },
    { kind: 'seven_day', used: 5, span: 604800, resetsAt: NOW + 86400, group: 'Imagen' },
  ];
  const card = quota({ windows, week: null }, NOW, zh, 'zh-CN');
  assert.deepEqual([card.label, ...card.others.map((window) => window.label)], ['5 小时', '本周', '第三方 5 小时', '第三方 本周', 'Imagen 本周']);
  // 89 % used with six of seven days gone: at that rate the last 11 % lasts under a day.
  assert.equal(card.chip, '第三方 本周 18 小时后用完');
});

test('a hybrid card with local figures offers the live-usage switch until live asking is on', () => {
  const localOnly = quota({ windows: [{ kind: 'five_hour', used: 10, span: 18000, resetsAt: NOW + 60 }], askable: true, onRequest: false }, NOW, zh, 'zh-CN');
  assert.equal(localOnly.canAsk, true);
  assert.equal(localOnly.onRequest, false);
  const live = quota({ windows: [{ kind: 'five_hour', used: 10, span: 18000, resetsAt: NOW + 60 }], onRequest: true }, NOW, zh, 'zh-CN');
  assert.equal(live.canAsk, false);
  assert.equal(live.onRequest, true);
});
