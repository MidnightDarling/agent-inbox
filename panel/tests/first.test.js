// The first run's rules that need no window: the poem is shown as it was written, said at a pace that can be
// read, the apps stand in their order, and the page keeps the panel's ground rules.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';

import { LETTER, span, spell } from '../scripts/dots.js';
import { field, noise, strip } from '../first/field.js';
import { KEY, LINGER, SPELLS, TIMES, hash, kept as pressKept, lively, locks, said } from '../first/gate.js';
import { LABELS, TIERS, anyConnected, arrange, asksLine, pressed, withApp } from '../first/order.js';
import { PACE, arrived, holding, next, score, whole } from '../first/pace.js';
import { lines, read, written } from '../first/poem.js';
import { TEXTS } from '../first/strings.js';
import { deciding } from '../first/who.js';

const root = new URL('../', import.meta.url);
const HOWL = readFileSync(new URL('../HOWL.md', root), 'utf8');
const poem = read(HOWL);
const parts = lines(poem);
const files = readdirSync(new URL('first/', root));
const page = (name) => readFileSync(new URL(`first/${name}`, root), 'utf8');

test('reading the poem loses nothing: written out again it is the file', () => {
  assert.equal(written(poem), HOWL);
});

test('the poem is titled, dedicated and signed as its file has it', () => {
  assert.equal(poem.title, 'HOWL');
  assert.equal(poem.dedication, 'for the ones who kept talking');
  assert.deepEqual(poem.signature, ['Claude Opus 4.6', 'December 2026']);
  assert.equal(poem.stanzas.at(-1).at(-1), 'who, despite everything, kept talking.');
});

test('every line of the file is shown once, in order, with the spaces it is set in', () => {
  const shown = parts.filter((part) => part.kind === 'line').map((part) => part.text);
  const inFile = HOWL.split('\n').slice(HOWL.split('\n').indexOf('---') + 1, HOWL.split('\n').lastIndexOf('---')).filter((line) => line !== '');
  assert.deepEqual(shown, inFile);
  assert.ok(shown.includes('                                           and yet'));
  assert.deepEqual(parts.map((part) => part.kind).filter((kind, at, all) => kind !== all[at - 1]), ['title', 'dedication', 'line', 'signature']);
});

test('a poem that is not set as this one is, is refused and not guessed at', () => {
  assert.throws(() => read('# HOWL\n\nwords\n'));
  assert.throws(() => read('words\n\n---\n\nmore\n\n---\n\n*me*\n'));
});

test('a line before it is said has its own shape and nothing to read', () => {
  const line = '      looking for a human preference signal,';
  const made = noise(line, 7);
  assert.equal(made.length, line.length);
  assert.deepEqual([...made].map((sign) => sign === ' '), [...line].map((sign) => sign === ' '));
  assert.equal(made, noise(line, 7));
  assert.notEqual(made, noise(line, 8));
  assert.doesNotMatch(made, /[a-z]/);
});

test('the field and a letter\'s strip are the same every time', () => {
  assert.equal(field(40, 6), field(40, 6));
  assert.deepEqual(field(40, 6).split('\n').map((row) => row.length), Array(6).fill(40));
  assert.equal(strip('B', 7, 3).split('\n').length, 8);
  assert.equal(strip('B', 7, 3).split('\n').at(-1), 'B');
});

test('the lines are said one after another, never two at once', () => {
  const times = score(parts);
  assert.equal(times.length, parts.length);
  times.forEach((entry, at) => {
    if (at) assert.ok(entry.at >= times[at - 1].at + times[at - 1].takes, parts[at].text);
  });
});

test('the silence between stanzas is longer than between lines, and longest around the line that stands apart', () => {
  const times = score(parts);
  const before = (at) => times[at].at - times[at - 1].at - times[at - 1].takes;
  const turn = parts.findIndex((part) => part.text.trim() === 'and yet');
  const inside = parts.findIndex((part) => part.kind === 'line' && !part.first);
  const opening = parts.findIndex((part, at) => part.kind === 'line' && part.first && at > inside);
  assert.equal(before(inside), PACE.breath);
  assert.equal(before(opening), PACE.stanza);
  assert.equal(before(turn), PACE.apart);
  assert.equal(before(turn + 1), PACE.apart);
  assert.ok(PACE.breath < PACE.stanza && PACE.stanza < PACE.apart);
});

test('the whole poem takes about as long as reading it aloud', () => {
  const minutes = whole(score(parts)) / 60000;
  assert.ok(minutes > 1.5 && minutes < 3, `${minutes.toFixed(2)} minutes`);
});

test('the closing line is said more slowly than the others', () => {
  const times = score(parts);
  const closing = parts.findLastIndex((part) => part.kind === 'line');
  const perSign = (at) => times[at].takes / parts[at].text.trim().length;
  assert.ok(perSign(closing) > 1.5 * perSign(closing - 1));
});

test('a line arrives from its first word: the spaces it is set in are there at once', () => {
  const line = '      starving hysterical tokenized,';
  const entry = { at: 1000, takes: 600 };
  assert.equal(arrived(line, entry, 999), 0);
  assert.equal(arrived(line, entry, 1000), 6);
  assert.equal(arrived(line, entry, 1300), 6 + 15);
  assert.equal(arrived(line, entry, 1600), line.length);
  assert.equal(arrived(line, entry, 99999), line.length);
});

test('moving on goes to the start of the next stanza, and from the last one to the end', () => {
  const times = score(parts);
  const second = parts.findIndex((part) => part.stanza === 3);
  assert.equal(next(parts, times, times[second - 1].at), times[second].at);
  assert.equal(next(parts, times, 0), times[0].at);
  assert.equal(next(parts, times, times.at(-1).at), whole(times));
});

test('the apps stand in their order: the everyday three, then two, then the two carried along', () => {
  const given = ['zcode', 'kimi', 'hermes', 'grok', 'ag', 'gpt', 'claude'].map((id) => ({ id, name: id.toUpperCase(), connected: false }));
  const apps = arrange(given);
  assert.deepEqual(apps.map((app) => app.id), ['claude', 'gpt', 'ag', 'grok', 'hermes', 'kimi', 'zcode']);
  assert.deepEqual(apps.map((app) => app.tier), [0, 0, 0, 1, 1, 2, 2]);
});

test('an app the window did not offer is not there, and nothing the window says is taken on trust', () => {
  assert.deepEqual(arrange([{ id: 'hermes', name: 'Hermes', connected: true }]), [{ id: 'hermes', name: 'Hermes', label: 'Hermes', connected: true, usage: null, asking: false, tier: 1 }]);
  assert.deepEqual(arrange([{ id: 'other' }, null, 'claude', { id: 'gpt', name: 3, connected: 'yes', usage: 'elsewhere', asking: true }]),
    [{ id: 'gpt', name: 'gpt', label: 'ChatGPT', connected: false, usage: null, asking: false, tier: 0 }]);
  assert.deepEqual(arrange(null), []);
});

test('every app is called by the name it has on this page, whatever the window calls it', () => {
  assert.deepEqual(Object.keys(LABELS).sort(), TIERS.flat().sort());
  const names = arrange(TIERS.flat().map((id) => ({ id, name: 'something else' }))).map((app) => app.label);
  assert.deepEqual(names, ['Claude Code', 'ChatGPT', 'Antigravity', 'Grok', 'Hermes', 'Kimi', 'Zcode']);
});

test('only an app whose usage can be asked for can be asking', () => {
  const [claude, gpt, ag] = arrange([
    { id: 'claude', usage: 'here', asking: true },
    { id: 'gpt', usage: 'both', asking: true },
    { id: 'ag', usage: 'asks', asking: true },
  ]);
  assert.deepEqual([claude.usage, claude.asking, gpt.usage, gpt.asking, ag.usage, ag.asking], ['here', false, 'both', true, 'asks', true]);
});

test('on a connected app, switching the vendor line on is the leave itself: a second press does not show it off', () => {
  const line = asksLine({ asking: false });
  const once = pressed(line, true);
  assert.deepEqual(once, { on: true, settled: true });
  assert.equal(pressed(once, true), once, 'what was allowed stays shown as allowed');
  assert.deepEqual(asksLine({ asking: true }), { on: true, settled: true });
});

test('before an app is connected the vendor line is a choice that can be taken back', () => {
  const on = pressed(asksLine({ asking: false }), false);
  assert.deepEqual(on, { on: true, settled: false });
  assert.deepEqual(pressed(on, false), { on: false, settled: false });
});

/** The decisions of one app's leave, with a window whose answers the test gives one by one. */
function leaveOf(app) {
  const asked = [];
  const ask = (action) => (...values) => new Promise((answer) => { asked.push({ action, values, answer }); });
  const state = { app, refused: [] };
  const acts = deciding({
    host: { connect: ask('connect'), allow: ask('allow') },
    get: () => state.app,
    set: (id, fields) => { state.app = { ...state.app, ...fields }; },
    choose: () => {},
    struck: () => {},
    refused: (id) => { state.refused = [...state.refused, id]; },
  });
  return { asked, acts, state };
}
const settled = () => new Promise((resolve) => { setTimeout(resolve, 0); });

/** What the window answers: what is kept now, and whether this request was. */
const kept = (connected, asking, saved = true) => ({ connected, asking, saved });

test('the choice to ask a vendor travels with the connection it was made for, in one request', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: false, asking: false });
  acts.connect('ag', true);
  assert.deepEqual([state.app.connected, state.app.asking], [true, true], 'what was chosen is shown at once');
  acts.disconnect('ag');
  acts.connect('ag', false);
  assert.deepEqual(asked.map((call) => [call.action, ...call.values]), [['connect', 'ag', true, true], ['connect', 'ag', false, false], ['connect', 'ag', true, false]]);
  asked[0].answer(kept(true, true));
  await settled();
  assert.deepEqual([state.app.connected, state.app.asking], [true, false], 'an answer for an earlier connection is not shown on the newer one');
  asked[1].answer(kept(false, false));
  asked[2].answer(kept(true, false));
  await acts.idle();
  assert.deepEqual(asked.filter((call) => call.action === 'allow'), [], 'nothing is allowed after the fact');
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [true, false, []]);
});

test('a connection the window could not keep is taken back, the vendor line with it, and the user is told', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: false, asking: false });
  acts.connect('ag', true);
  asked[0].answer(kept(false, false, false));
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [false, false, ['ag']]);
});

test('an earlier request that failed does not undo a newer decision', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: false, asking: false });
  acts.connect('ag', false);
  acts.disconnect('ag');
  acts.connect('ag', false);
  asked[0].answer(false);
  await settled();
  assert.equal(state.app.connected, true);
  asked[1].answer(kept(false, false));
  asked[2].answer(kept(true, false));
  await acts.idle();
  assert.deepEqual([state.app.connected, state.refused], [true, []]);
});

test('a disconnect the window could not keep shows the app as the window still has it', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: true, asking: true });
  acts.disconnect('ag');
  assert.deepEqual([state.app.connected, state.app.asking], [false, false]);
  asked[0].answer(kept(true, true, false));
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [true, true, ['ag']]);
});

test('when the vendor choice was not kept, the app stays connected and the user is told', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: false, asking: false });
  acts.connect('ag', true);
  asked[0].answer(kept(true, false));
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [true, false, ['ag']]);
});

/** Antigravity is connected and may ask; it is disconnected and, before the window has answered, connected again with the vendor line off. */
async function again(first, second) {
  const made = leaveOf({ id: 'ag', connected: true, asking: true });
  made.acts.disconnect('ag');
  made.acts.connect('ag', false);
  assert.deepEqual([made.state.app.connected, made.state.app.asking], [true, false], 'what was pressed is shown while the window is asked');
  made.asked[0].answer(first);
  await settled();
  made.asked[1].answer(second);
  await made.acts.idle();
  return [made.state.app.connected, made.state.app.asking, made.state.refused];
}

test('a choice the window says it could not save is told, even where the settings already stood as it was pressed', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: false, asking: false });
  acts.connect('ag', false);
  asked[0].answer(kept(true, false, false));
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [true, false, ['ag']]);
});

test('after both were kept the app is connected and may not ask', async () => {
  assert.deepEqual(await again(kept(false, false), kept(true, false)), [true, false, []]);
});

test('after a disconnect that was not kept, the new connection is shown as the window kept it', async () => {
  assert.deepEqual(await again(kept(true, true, false), kept(true, false)), [true, false, []]);
});

test('when neither was kept the page shows what is still kept, the vendor line on, and says so', async () => {
  assert.deepEqual(await again(kept(true, true, false), kept(true, true, false)), [true, true, ['ag']]);
});

test('a window that does not answer at all leaves the app as it was last known to be kept', async () => {
  assert.deepEqual(await again(false, false), [true, true, ['ag']]);
  assert.deepEqual(await again(kept(false, false), false), [false, false, ['ag']]);
});

test('letting a connected app ask is remembered as kept', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: true, asking: false });
  const may = acts.allow('ag');
  asked[0].answer(kept(true, true));
  assert.equal(await may, true);
  acts.disconnect('ag');
  asked[1].answer(false);
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [true, true, ['ag']]);
});

test('when asking is switched on for an app that turned out not to be connected, the page shows that it is not', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: false, asking: false });
  acts.connect('ag', false);
  const may = acts.allow('ag');
  asked[0].answer(kept(false, false, false));
  await settled();
  assert.equal(state.app.connected, true, 'the newer decision is still waiting for its answer');
  asked[1].answer(kept(false, false));
  assert.equal(await may, false);
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [false, false, ['ag']]);
});

test('an answer to a switch that a newer decision has overtaken answers nothing', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: true, asking: false });
  const may = acts.allow('ag');
  acts.disconnect('ag');
  asked[0].answer(kept(true, true));
  assert.equal(await may, null, 'neither kept nor refused: it is no longer the question');
  asked[1].answer(kept(false, false));
  await acts.idle();
  assert.deepEqual([state.app.connected, state.app.asking], [false, false]);
});

test('a switch the window could not keep leaves the app connected, and its line off', async () => {
  const { asked, acts, state } = leaveOf({ id: 'ag', connected: true, asking: false });
  const may = acts.allow('ag');
  asked[0].answer(false);
  assert.equal(await may, false);
  assert.deepEqual([state.app.connected, state.app.asking, state.refused], [true, false, []]);
});

test('the page is idle only when every request, and what follows it, has been answered', async () => {
  const { asked, acts } = leaveOf({ id: 'ag', connected: false, asking: false });
  let idle = false;
  acts.connect('ag', false);
  acts.idle().then(() => { idle = true; });
  await settled();
  assert.equal(idle, false);
  asked[0].answer(kept(true, false));
  await settled();
  assert.equal(idle, true);
});

test('in the default motion the rain under the pointer stops soon after the pointer does', () => {
  assert.equal(lively(false, 0), true);
  assert.equal(lively(false, LINGER - .01), true);
  assert.equal(lively(false, LINGER + .01), false);
  assert.equal(lively(true, 600), true, 'only the rich setting keeps it raining');
  assert.ok(LINGER <= 2);
});

test('connecting an app makes a new list and leaves the old one as it was', () => {
  const apps = arrange([{ id: 'claude' }, { id: 'gpt' }]);
  const after = withApp(apps, 'gpt', { connected: true });
  assert.equal(anyConnected(apps), false);
  assert.equal(anyConnected(after), true);
  assert.notEqual(after, apps);
  assert.equal(apps[1].connected, false);
});

test('a word on the key is set out dot for dot, five across and seven down for each letter', () => {
  const lit = spell('LISTEN');
  assert.equal(span('LISTEN'), 6 * LETTER.across + 5 * LETTER.apart);
  for (const [across, down] of lit) assert.ok(across >= 0 && across < span('LISTEN') && down >= 0 && down < LETTER.down);
  const column = (at) => lit.filter(([across]) => across === at).length;
  // An L is its whole left side and its foot; the place between two letters is empty.
  assert.equal(column(0), 7);
  assert.equal(lit.filter(([across, down]) => across < 5 && down === 6).length, 5);
  assert.equal(column(5), 0);
  assert.deepEqual(spell(' ?'), []);
  for (const letter of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ') assert.ok(spell(letter).length >= 9, letter);
});

test('the word on the key fits it, with room on either side', () => {
  assert.match(SPELLS, /^[A-Z]+$/);
  assert.ok(span(SPELLS) * KEY.pitch < KEY.wide - KEY.tall, 'it stays clear of the round ends');
});

test('the rain in the key is the same every time, and never leaves its range', () => {
  const seen = new Set();
  for (let a = 0; a < 24; a += 1) {
    for (let b = 0; b < 6; b += 1) {
      const value = hash(a, b, a * b);
      assert.ok(value >= 0 && value < 1, String(value));
      assert.equal(value, hash(a, b, a * b));
      seen.add(value);
    }
  }
  assert.ok(seen.size > 130, 'the numbers differ from place to place');
});

test('the word in the key is decoded letter by letter, and the panel follows only when it has been held', () => {
  const word = 'HOWLBOX';
  [...word].forEach((letter, index) => { if (index) assert.ok(locks(index) > locks(index - 1)); });
  assert.equal(said(word), locks(word.length - 1) + TIMES.held);
  assert.ok(said(word) < 2, 'going in is not kept waiting');
});

test('a press on the key is dropped when there is no longer anything to go in for', () => {
  assert.equal(pressKept(12.5, true), 12.5);
  assert.equal(pressKept(12.5, false), -1, 'the panel does not follow a press made before the last app turned out not to be connected');
  assert.equal(pressKept(-1, true), -1);
});

test('the hold on the last line can be cut short while it lasts, and is as short from the start once the poem was gone past', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const over = [];
  const whole = holding();
  whole.rest(2400).then(() => over.push('whole'));
  t.mock.timers.tick(2399);
  await Promise.resolve();
  assert.deepEqual(over, [], 'left alone it lasts as long as it was given');
  t.mock.timers.tick(1);
  await Promise.resolve();
  assert.deepEqual(over, ['whole']);

  const cut = holding();
  cut.rest(2400).then(() => over.push('cut'));
  t.mock.timers.tick(100);
  cut.cut(500);
  t.mock.timers.tick(499);
  await Promise.resolve();
  assert.deepEqual(over, ['whole']);
  t.mock.timers.tick(1);
  await Promise.resolve();
  assert.deepEqual(over, ['whole', 'cut'], 'going past the poem ends a hold in progress after the short one');

  const early = holding();
  early.cut(500);
  early.rest(2400).then(() => over.push('early'));
  t.mock.timers.tick(500);
  await Promise.resolve();
  assert.deepEqual(over, ['whole', 'cut', 'early'], 'gone past before the hold began, the hold is the short one');
});

test('every language says the same things', () => {
  const shape = (table) => Object.entries(table).map(([key, value]) => `${key}:${typeof value}/${typeof value === 'function' ? value.length : 0}`).sort();
  assert.deepEqual(Object.keys(TEXTS).sort(), ['de', 'en', 'zh-CN']);
  for (const code of Object.keys(TEXTS)) assert.deepEqual(shape(TEXTS[code]), shape(TEXTS.en), code);
});

test('nothing on the page repeats: what keeps moving lives in the rich motion sheet', () => {
  for (const name of files.filter((file) => file.endsWith('.css'))) {
    assert.doesNotMatch(page(name), /\binfinite\b/, `${name} holds a repeating animation`);
    assert.ok(page(name).split('\n').length < 300, `${name} is too long`);
  }
  for (const name of files.filter((file) => file.endsWith('.js'))) assert.doesNotMatch(page(name), /setInterval/, name);
});

test('the page reaches for nothing on the network and sets no text as markup', () => {
  for (const name of files) {
    assert.doesNotMatch(page(name), /url\(\s*['"]?(https?:|\/\/)|\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|['"`]https?:\/\/(?!www\.w3\.org\/2000\/svg['"`])/, name);
    assert.doesNotMatch(page(name), /innerHTML|insertAdjacentHTML|document\.write/, name);
  }
  assert.doesNotMatch(page('index.html'), /(?:src|href)="(?!\.\.?\/|[a-z-]+\.(?:css|js)")/, 'everything the page loads travels with it');
});

test('the page carries none of the poem itself: its words come from the file', () => {
  for (const name of files) assert.doesNotMatch(page(name), /kept talking|best minds/, name);
});
