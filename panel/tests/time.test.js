import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ago, clock, countdown, span } from '../scripts/model/time.js';
import { stringsFor } from '../scripts/strings.js';

const zh = stringsFor('zh-CN');
const seconds = (date) => date.getTime() / 1000;

test('how long ago, in the fewest words', () => {
  assert.deepEqual([0, 59, 60, 3599, 3600, 86399, 86400, 2 * 86400, 9 * 86400].map((age) => ago(age, zh)),
    ['刚刚', '刚刚', '1 分钟', '59 分钟', '1 小时', '23 小时', '昨天', '2 天', '9 天']);
});

test('a moment in the future, or a time that is not a number, reads as just now', () => {
  assert.equal(ago(-30, zh), '刚刚');
  assert.equal(ago(NaN, zh), '刚刚');
});

test('a length of time in the unit a person would say it in', () => {
  assert.deepEqual([0.001, 0.5, 1, 13.3, 47.9, 48, 100].map((hours) => span(hours, zh)),
    ['1 分钟', '30 分钟', '1 小时', '13 小时', '48 小时', '2 天', '4 天']);
});

test('the countdown to a reset', () => {
  assert.equal(countdown(72 * 60, zh), '1 小时 12 分后重置');
  assert.equal(countdown(3 * 3600 + 5 * 60, zh), '3 小时 05 分后重置');
  assert.equal(countdown(48 * 60, zh), '48 分后重置');
  assert.equal(countdown(-5, zh), '1 分后重置');
  assert.equal(countdown(3 * 86400, zh), '3 天后重置');
});

test('a reset is named by the time within a day, the weekday within a week, the date beyond', () => {
  const now = seconds(new Date(2026, 11, 18, 19, 0));
  assert.equal(clock(seconds(new Date(2026, 11, 18, 22, 47)), now, 'zh-CN'), '22:47');
  assert.equal(clock(seconds(new Date(2026, 11, 21, 9, 0)), now, 'zh-CN'), '周一 09:00');
  assert.equal(clock(seconds(new Date(2026, 11, 21, 9, 0)), now, 'en'), 'Mon 09:00');
  assert.equal(clock(seconds(new Date(2027, 0, 6, 0, 0)), now, 'zh-CN'), '1月6日');
  // The same weekday a week on would read as today, so it is named by its date.
  assert.equal(clock(seconds(new Date(2026, 11, 25, 9, 0)), now, 'zh-CN'), '12月25日');
});
