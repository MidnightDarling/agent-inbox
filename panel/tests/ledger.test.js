// What an app did on this computer: worked out from its records' sums, and drawn on its card.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { hasLedger, ledger } from '../scripts/model/ledger.js';
import { cards, hasUsage, kindOf, local, quota, withLeave } from '../scripts/model/usage.js';
import { stringsFor } from '../scripts/strings.js';
import { localCard } from '../scripts/views/local-card.js';
import { quotaCard } from '../scripts/views/usage-card.js';
import { NOW, state } from './helpers.js';
import { page } from './standin.js';

const [zh, en, de] = ['zh-CN', 'en', 'de'].map(stringsFor);

const took = (steps, into, cached, out, more = {}) => ({ steps, in: into, cached, out, ...more });
const TOLD = {
  ...took(1339, 37.1e6, 32.6e6, 0.9e6),
  parts: { own: took(1201, 23.7e6, 21.3e6, 0.6e6, { conversations: 5 }), others: took(138, 13.4e6, 11.3e6, 0.3e6, { conversations: 7 }) },
  models: [took(1212, 33.2e6, 29.5e6, 0.8e6, { name: 'gemini-4-neon-xhigh' }), took(127, 3.9e6, 3.1e6, 0.1e6, { name: 'claude-opus-5-5-high' })],
};
const DAYS = [0, 1.2e6, 0, 0, 0, 3e6, 1.2e6].map((tokens, at) => ({ date: `2027-01-${String(9 + at).padStart(2, '0')}`, tokens }));
const models = (...names) => names.map((name, at) => took(1, 100 - 10 * at, 50, 10, { name }));

test('the table puts everything first, then each model with its share, what it was given, what it wrote and how much came from the cache', () => {
  const told = ledger(TOLD, en, 'en');
  assert.deepEqual(told.lines, [
    { name: 'All', share: '', in: '37.1M', out: '900K', cached: '88%', sum: true },
    { name: 'gemini-4-neon-xhigh', share: '83%', in: '33.2M', out: '800K', cached: '89%' },
    { name: 'claude-opus-5-5-high', share: '17%', in: '3.9M', out: '100K', cached: '79%' },
  ]);
  assert.deepEqual([told.title, told.note, told.hits], ['On this computer', '1,339 steps', 88]);
});

test('the conversations and the subagents are told apart, and their shares make a whole', () => {
  assert.deepEqual(ledger(TOLD, zh, 'zh-CN').kinds, [
    { label: '对话 ×5', amount: '300万 token', percent: 56 },
    { label: '子代理等 ×7', amount: '240万 token', percent: 44 },
  ]);
  const halves = { ...TOLD, parts: { own: took(1, 125, 0, 0, { conversations: 1 }), others: took(1, 75, 0, 0, { conversations: 1 }) } };
  assert.deepEqual(ledger(halves, en, 'en').kinds.map((part) => part.percent), [63, 37], 'half percents do not add up to more than all');
});

test('a share is one of the tokens by day, so a conversation that mostly reads its cache again does not outweigh the others', () => {
  const parts = { own: took(90, 9e6, 8.9e6, 0.1e6, { conversations: 1 }), others: took(12, 1e6, 0, 0.4e6, { conversations: 6 }) };
  const list = [took(90, 9e6, 8.9e6, 0.1e6, { name: 'long' }), took(12, 1e6, 0, 0.4e6, { name: 'short' })];
  const told = ledger({ ...took(102, 10e6, 8.9e6, 0.5e6), parts, models: list }, en, 'en');
  assert.deepEqual(told.kinds.map((part) => [part.amount, part.percent]), [['200K tokens', 13], ['1.4M tokens', 87]]);
  assert.deepEqual(told.lines.map((line) => line.share), ['', '13%', '87%']);
  // The amounts are those of the large figure and of the days: what the app used, 1.6 million tokens in all.
  assert.equal(told.hits, 89);
});

test('one kind alone is named beside the steps, and where the records do not tell nobody is named', () => {
  const alone = ledger({ ...TOLD, parts: { own: TOLD.parts.own, others: took(0, 0, 0, 0, { conversations: 0 }) } }, en, 'en');
  assert.deepEqual([alone.kinds, alone.note], [[], 'Conversations ×5 · 1,339 steps']);
  for (const parts of [null, undefined, 'none', []]) {
    const told = ledger({ ...TOLD, parts }, en, 'en');
    assert.deepEqual([told.kinds, told.note], [[], '1,339 steps']);
  }
  assert.equal(ledger({ ...TOLD, steps: 1, parts: null }, en, 'en').note, '1 step');
  assert.equal(ledger({ ...TOLD, steps: 1, parts: null }, de, 'de').note, '1 Schritt');
});

test('many models: the first ones have a line of their own and the last line sums up the others', () => {
  const names = (list) => ledger({ ...TOLD, models: list }, en, 'en').lines.map((line) => line.name);
  assert.deepEqual(names(models('a', 'b', 'c', 'd', 'e')), ['All', 'a', 'b', 'c', 'd', 'e']);
  assert.deepEqual(names(models('a', 'b', 'c', 'd', 'e', 'f')), ['All', 'a', 'b', 'c', 'd', '2 more']);
  const { lines } = ledger({ ...TOLD, models: models('a', 'b', 'c', 'd', 'e', 'f') }, en, 'en');
  assert.deepEqual(lines.at(-1), { name: '2 more', share: '14%', in: '110', out: '20', cached: '91%' }, 'given 60 and 50, of which 50 each from the cache');
});

test('what the app took to compact conversations is a line of its own after the models, and has its part in the whole', () => {
  const compacting = took(6, 1.2e6, 1.02e6, 0.03e6);
  const told = ledger({ ...TOLD, compacting }, en, 'en');
  assert.deepEqual(told.lines.map((line) => [line.name, line.share]), [['All', ''], ['gemini-4-neon-xhigh', '80%'], ['claude-opus-5-5-high', '16%'], ['Compaction', '4%']], '80.2, 16.0 and 3.7');
  assert.deepEqual(told.lines.at(-1), { name: 'Compaction', share: '4%', in: '1.2M', out: '30K', cached: '85%', tip: en.compactingTip });
  assert.deepEqual(told.lines.slice(0, -1).filter((line) => 'tip' in line), [], 'only that line needs a word more');
  const names = (more) => ledger({ ...TOLD, compacting, ...more }, zh, 'zh-CN').lines.map((line) => line.name);
  assert.deepEqual(names({ models: models('a', 'b', 'c', 'd', 'e') }), ['全部', 'a', 'b', 'c', 'd', 'e', '压缩'], 'it takes no line from the models');
  assert.deepEqual(names({ models: models('a', 'b', 'c', 'd', 'e', 'f') }), ['全部', 'a', 'b', 'c', 'd', '另外 2 个', '压缩'], 'and is not one of the others');
  assert.deepEqual(names({ models: models('a') }), ['全部', 'a', '压缩'], 'a model beside it is not everything');
  assert.deepEqual(names({ models: [] }), ['压缩']);
  for (const none of [null, undefined, 'much', took(0, 5, 5, 5)]) assert.deepEqual(names({ models: models('a', 'b'), compacting: none }), ['全部', 'a', 'b']);
});

test('the shares of the models make a whole, whatever rounding does to each', () => {
  const list = [took(1, 21.4e6, 0, 0.42e6, { name: 'a' }), took(1, 11.8e6, 0, 0.21e6, { name: 'b' }), took(1, 3.9e6, 0, 0.09e6, { name: 'c' })];
  assert.deepEqual(ledger({ ...took(3, 37.1e6, 0, 0.72e6), models: list }, en, 'en').lines.map((line) => line.share), ['', '58%', '32%', '10%'], '57.7, 31.8 and 10.5');
  const thirds = ledger({ ...took(3, 3, 0, 0), models: ['a', 'b', 'c'].map((name) => took(1, 1, 0, 0, { name })) }, en, 'en');
  assert.deepEqual(thirds.lines.map((line) => line.share), ['', '34%', '33%', '33%']);
});

test('a model that is alone is everything and has the only line, and one without a name says so', () => {
  assert.deepEqual(ledger({ ...TOLD, models: models('a') }, en, 'en').lines.map((line) => [line.name, line.sum]), [['a', undefined]]);
  assert.deepEqual(ledger({ ...TOLD, models: models('a', null, '', 7) }, zh, 'zh-CN').lines.map((line) => line.name), ['全部', 'a', '未注明', '未注明', '未注明']);
});

test('what makes no sense counts for nothing, and where nothing was given there is no share of it', () => {
  const told = ledger({ steps: 2, in: 'much', cached: 9, out: 5, models: [null, 'x', took(-1, 5, 5, 5), took(1, 0, 0, 5, { name: 'a' }), took(1, 10, 99, 0, { name: 'b' })] }, en, 'en');
  assert.deepEqual(told.lines, [
    { name: 'All', share: '', in: '0', out: '5', cached: '—', sum: true },
    { name: 'a', share: '100%', in: '0', out: '5', cached: '—' },
    { name: 'b', share: '0%', in: '10', out: '0', cached: '100%' },
  ]);
  for (const none of [undefined, null, {}, { ledger: null }, { ledger: 'all' }, { ledger: { steps: 0 } }, { ledger: { steps: NaN, in: 5 } }]) assert.equal(hasLedger(none), false);
});

test('an app without an allowance to show gets a card for what it did here, whether or not its vendor may be asked', () => {
  const entry = { windows: [], days: DAYS, ledger: TOLD, askable: true };
  assert.equal(kindOf(entry, false), 'local');
  assert.equal(kindOf(entry, true), 'local', 'allowed, and the answer has not come yet');
  assert.equal(kindOf({ ...entry, windows: [{}] }, true), 'quota');
  assert.equal(kindOf({ ...entry, ledger: { steps: 0 } }, false), 'ask');
  const now = state({ usage: { ...state().usage, gpt: entry }, usageAllowed: { claude: true } });
  assert.equal(hasUsage(now, 'gpt'), true);
  const card = (ui) => cards({ ...now, ui: { ...now.ui, ...ui } }, NOW, zh).find((one) => one.app.id === 'gpt');
  assert.deepEqual([card().kind, card().shown, card().open], ['local', true, false], 'it is there among all the others, folded');
  assert.equal(card({ openUsage: 'gpt' }).open, true);
  assert.deepEqual([card({ app: 'gpt' }).hero, card({ app: 'gpt' }).open], [true, true]);
});

test('that card says by its words that it is no quota, and its large figure is the sum of the days', () => {
  const entry = { windows: [], days: DAYS, ledger: TOLD, askable: true };
  const shown = local(entry, zh, 'zh-CN');
  assert.deepEqual([shown.label, shown.reset, shown.chip, shown.figure, shown.unit], ['近 7 天的 token', '本机统计', '', '540', '万']);
  assert.deepEqual([local(entry, en, 'en'), local(entry, de, 'de')].map((card) => [card.figure, card.unit]), [['5.4', 'M'], ['5,4', 'Mio.']]);
  assert.deepEqual([local({ ...entry, days: [DAYS[0], { ...DAYS[1], tokens: 950 }] }, en, 'en')].map((card) => [card.figure, card.unit]), [['950', '']]);
  assert.deepEqual(shown.others.map((row) => [row.label, row.percent]), [['对话 ×5', 56], ['子代理等 ×7', 44], ['缓存命中', 88]]);
  assert.equal(shown.pills, 3 * 19 + 2);
  assert.deepEqual([shown.ledger.title, shown.ledger.kinds], ['模型', []], 'what stands on its face is not told again under it');
  assert.equal(shown.canAsk, true);
  assert.equal(local({ ...entry, days: null }, en, 'en').figure, '0');
});

test('as soon as its switch is pressed the card says that asking is allowed, and nothing else on it changes', () => {
  const before = state({ usage: { gpt: { windows: [], days: DAYS, ledger: TOLD, askable: true } }, usageAllowed: {}, ui: { app: 'gpt' } });
  const card = (now) => cards(now, NOW, zh).find((one) => one.app.id === 'gpt');
  const { canAsk, waits, ...rest } = card(withLeave(before, 'gpt'));
  assert.deepEqual([canAsk, waits], [false, true]);
  assert.deepEqual({ ...rest, canAsk: true, waits: false }, card(before));
  // An app that had the switch and nothing else keeps its place, and says that an answer is awaited.
  const bare = state({ usage: { gpt: { windows: [], askable: true } }, usageAllowed: {}, ui: { app: 'gpt' } });
  assert.deepEqual([card(bare), card(withLeave(bare, 'gpt'))].map((one) => [one.kind, one.waits]), [['ask', false], ['ask', true]]);
  assert.deepEqual(withLeave(state({ usage: {} }), 'gpt').usage, {});
});

const env = { store: { set: () => {} }, refresh: () => {}, allow: () => {} };

/** A card's inside on a stand-in page. */
function mounted(t, make, id = 'ag') {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const card = make(id, env);
  const root = document.createElement('div');
  root.append(...card.nodes);
  return { root, update: (model, words = zh, more = {}) => card.update({ app: { id, name: 'Antigravity' }, open: true, hero: true, ...model, ...more }, words) };
}

test('on a quota card the plate stands under the two small wells, and is not there without a ledger', (t) => {
  const { root, update } = mounted(t, quotaCard);
  const windows = [{ kind: 'five_hour', used: 27, span: 18000, resetsAt: NOW + 60 }];
  const plate = () => root.querySelector('.ledger');
  update(quota({ windows, days: DAYS }, NOW, zh, 'zh-CN'));
  assert.equal(plate().parentElement.hidden, true);
  update(quota({ windows, days: DAYS, ledger: TOLD }, NOW, zh, 'zh-CN'));
  assert.equal(plate().parentElement.hidden, false);
  assert.equal(root.querySelector('.ubtn').getAttribute('aria-label'), 'Antigravity 的用量, 5 小时已用 27%, 1 分后重置', 'its face is as it was');
  const kinds = plate().querySelector('.lkinds').children;
  assert.deepEqual(kinds.map((kind) => kind.children.map((word) => word.textContent)), [['对话 ×5', '56%'], ['子代理等 ×7', '44%']]);
  assert.deepEqual(kinds.map((kind) => kind.getAttribute('title')), ['300万 token', `240万 token · ${zh.helpersTip}`]);
  assert.equal(plate().querySelector('.pl').getAttribute('aria-label'), '对话 ×5 56%, 子代理等 ×7 44%');
  assert.equal(plate().querySelector('.pl i').style.width, '56%');
  assert.deepEqual(plate().querySelector('thead tr').children.map((head) => head.textContent), ['近 7 天', '占比', '读入', '写出', '缓存']);
  const rows = plate().querySelector('tbody').children;
  assert.deepEqual(rows.map((row) => row.children.map((cell) => cell.textContent)), [
    ['全部', '', '3710万', '90万', '88%'], ['gemini-4-neon-xhigh', '83%', '3320万', '80万', '89%'], ['claude-opus-5-5-high', '17%', '390万', '10万', '79%']]);
  assert.deepEqual(rows.map((row) => row.classList.contains('sum')), [true, false, false]);
  const tips = () => plate().querySelector('tbody').children.map((row) => row.getAttribute('title'));
  assert.deepEqual(tips(), [null, null, null]);
  update(quota({ windows, days: DAYS, ledger: { ...TOLD, models: models('a'), compacting: took(1, 9, 0, 1) } }, NOW, zh, 'zh-CN'));
  assert.deepEqual(tips(), [null, null, zh.compactingTip], 'what compacting is, is said where it is asked for');
  update(quota({ windows, days: DAYS, ledger: { ...TOLD, models: models('a', 'b') } }, NOW, zh, 'zh-CN'));
  assert.deepEqual(tips(), [null, null, null], 'and does not stay with the line when a model takes it');
  update(quota({ windows, days: DAYS, ledger: { ...TOLD, parts: null, models: models('<b>a</b>') } }, NOW, zh, 'zh-CN'));
  assert.equal(plate().querySelector('.lkinds').hidden, true);
  assert.equal(plate().querySelector('.pl').hidden, true);
  assert.deepEqual(plate().querySelector('tbody').children.map((row) => [row.children[0].textContent, row.classList.contains('sum')]), [['<b>a</b>', false]], 'a name is text and nothing else');
});

test('the card without an allowance has a skyline for a ruler, and the switch only where there is somebody to ask', (t) => {
  const { root, update } = mounted(t, localCard);
  const entry = { windows: [], days: DAYS, ledger: TOLD, askable: true };
  update(local(entry, zh, 'zh-CN'));
  const days = root.querySelector('.sky').children;
  assert.deepEqual(days.map((day) => day.children[0].style.height), ['0px', '8px', '0px', '0px', '0px', '24px', '8px']);
  assert.deepEqual(days.map((day) => day.classList.contains('today')), [false, false, false, false, false, false, true]);
  assert.equal(days[5].getAttribute('title'), '四 300万 token');
  assert.equal(root.querySelector('.rf'), null, 'nothing on it measures an allowance');
  assert.equal(root.querySelector('.urf'), null, 'and there is nothing to refresh');
  assert.match(root.querySelector('.ubtn').getAttribute('aria-label'), /^Antigravity 的用量, 近 7 天: .*, 本机统计$/);
  const line = () => { const node = root.querySelector('.uask-live'); return [node.hidden, node.children[0].textContent, node.children[1].hidden]; };
  assert.deepEqual(line(), [false, '通过 agy 联网查询用量', false]);
  update(local({ ...entry, askable: false, onRequest: true }, zh, 'zh-CN'));
  assert.deepEqual(line(), [false, '已允许，agy 还没有给出限额', true], 'allowed: the line says so until the answer comes');
  update(local({ ...entry, askable: false }, zh, 'zh-CN'));
  assert.equal(line()[0], true, 'nobody to ask');
});

test('the figures of the table are never cut or wrapped, and a long name of a model wraps', () => {
  const css = readFileSync(new URL('../styles/usage-ledger.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  const rule = (selector) => css.split('}').map((part) => part.split('{')).filter(([names]) => names.split(',').some((name) => name.trim() === selector)).map(([, body]) => body).join('');
  assert.match(rule('.ledger td'), /white-space: nowrap/);
  assert.match(rule('.ledger th:first-child'), /white-space: normal/);
  assert.match(rule('.ledger th:first-child'), /overflow-wrap: anywhere/);
  assert.match(rule('.lkinds span'), /flex-wrap: wrap/);
});
