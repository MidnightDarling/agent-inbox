// The way an agent went: taken in with care, told in words, and drawn as a line that moves only when something was done.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { adopt } from '../scripts/data/adopt.js';
import { whatWaits } from '../scripts/data/source.js';
import { inStep } from '../scripts/data/step.js';
import { atWork, groups, tabs, toggleReply } from '../scripts/model/inbox.js';
import { doing, lineOf, linesOf, since, summed, wayOf, workingOf } from '../scripts/model/way.js';
import { createStore } from '../scripts/store.js';
import { LANGUAGES, stringsFor } from '../scripts/strings.js';
import { courseOf } from '../scripts/views/band.js';
import { headPart } from '../scripts/views/head.js';
import { replyPart } from '../scripts/views/reply.js';
import { wayPart } from '../scripts/views/way.js';
import { NOW, state } from './helpers.js';
import { stage as inboxOn } from './stage.js';
import { page } from './standin.js';

const words = stringsFor('en').way;
const step = (more) => ({ does: 'run', what: '', count: 1, more: 0, less: 0, bad: false, took: 0, ...more });
const stage = (kind, more = {}) => ({ kind, said: '', deeds: [], ...step({}), ...more });
const raw = (stages, more = {}) => ({ model: 'Opus 5.6', calls: 4, earlier: 0, took: null, began: NOW - 30, waits: false, stages, ...more });
const live = (more = {}) => ({ id: 'live:a', app: 'claude', thread: 'shop', title: 'The shop', at: NOW - 1, work: raw([stage('past', { said: 'Look', took: 8 }), stage('here', { said: 'Mend', deeds: [step({ does: 'edit', what: 'cart.ts', more: 18, less: 3 }), step({ what: 'Run the tests', took: 9 })] }), stage('ahead', { said: 'Tell' })]), ...more });

test('what makes no sense in a way is given a default, and one without stages is none', () => {
  for (const none of [null, 'x', [], {}, { stages: 'x' }, { stages: [] }, { stages: [7] }]) assert.equal(wayOf(none), null);
  const way = wayOf({ model: 5, calls: -3, took: 'long', stages: [{ kind: 'sideways', does: 'steal', what: {}, count: NaN, more: '9', bad: 'yes', deeds: [null, { does: 'read' }] }] });
  assert.deepEqual([way.model, way.calls, way.took], ['', 0, null]);
  const [one] = way.stages;
  assert.deepEqual([one.kind, one.does, one.what, one.count, one.more, one.bad, one.deeds.length], ['past', 'use', '', 0, 0, false, 1]);
});

test('only those are taken to be at work who can be placed', () => {
  assert.equal(workingOf([live()]).length, 1);
  for (const wrong of [{ id: 'c:1' }, { app: '' }, { at: 'now' }, { work: null }]) assert.deepEqual(workingOf([live(wrong)]), [], JSON.stringify(wrong));
  assert.deepEqual(workingOf('nobody'), []);
});

test('the lines name the stages, and beside them what they changed, how long they took or that they failed', () => {
  const way = wayOf(raw([stage('past', { does: 'read', count: 7, took: 12 }), stage('past', { does: 'edit', what: 'field.js', more: 64, less: 21, took: 3 }), stage('past', { what: 'Render it', bad: true, took: 4 }), stage('past', { does: 'look', took: 0.2 })], { took: 128, earlier: 28 }));
  assert.deepEqual(linesOf(way, words).map(({ kind, label, note }) => [kind, label, note]), [
    ['earlier', '28 earlier steps', ''], ['past', 'Read 7 files', '12 s'], ['past', 'Changed field.js', '+64 \u221221'], ['past', 'Render it', 'did not work'], ['past', 'Searched once', '']]);
  assert.equal(summed(way, words), 'Opus 5.6 · 4 actions · 2 min 08 s');
});

test('what is under way is told as such, with no time it would have taken', () => {
  const [one] = workingOf([live()]);
  assert.deepEqual(linesOf(one.way, words).map(({ kind, label, note, last }) => [kind, label, note, last ?? null]), [
    ['past', 'Look', '8 s', null], ['here', 'Mend', '', null], ['deed', 'Changed cart.ts', '+18 \u22123', false], ['deed', 'Run the tests', '', true], ['ahead', 'Tell', '', null]]);
  assert.equal(doing(one.way, words), 'Mend');
  assert.equal(doing(wayOf(raw([stage('here', { does: 'read', what: 'a.py' })])), words), 'Reading a.py');
});

test('every language has words for whatever an agent does, once and several times', () => {
  for (const { code } of LANGUAGES) {
    const { did, does, took } = stringsFor(code).way;
    assert.deepEqual(Object.keys(did), Object.keys(does));
    for (const say of [...Object.values(did), ...Object.values(does)]) for (const given of [[1, ''], [3, ''], [1, 'x']]) assert.match(say(...given), /\S/, code);
    assert.match(took(3725), /^1 \S+ 02 \S+$/);
  }
});

test('one at work stands in its conversation, is lit and counts as nothing unread', () => {
  const before = state({ working: workingOf([live({ thread: 'shop' })]) });
  const rows = groups(before, NOW).find((group) => group.app.id === 'claude').rows;
  assert.deepEqual(rows.slice(0, 2).map((row) => [row.kind, row.id, row.lit, row.live]), [['head', 'head:t:shop', true, true], ['reply', 'live:a', true, true]]);
  assert.deepEqual(tabs(before, () => true).map((tab) => tab.count), tabs(state(), () => true).map((tab) => tab.count));
});

test('the Build cube follows the current turn across redraws, including a return to Auto', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const part = headPart({ now: () => NOW, text: () => stringsFor('en') });
  const apps = [{ id: 'grok', name: 'Grok' }, { id: 'build', name: 'Grok Build', within: 'grok' }];
  const previous = { id: 'b:old', app: 'build', at: NOW - 60, thread: 'shop', title: 'Shop', body: 'Done', unread: true };
  const ways = { 'b:old': wayOf({ model: 'Gemini 3', badge: 'gemini' }) };
  const update = (model, badge) => {
    const working = workingOf([live({ app: 'build', work: raw([stage('here')], { model, badge }) })]);
    const before = state({ apps, working, replies: [previous], ways, ui: { openReply: previous.id } });
    part.update(groups(before, NOW)[0].rows[0]);
    assert.ok(part.node.querySelector('.m-build'));
    return part.node.querySelector('.model-badge');
  };
  const first = update('Opus 4.7', 'claude');
  assert.equal(first.getAttribute('data-model'), 'claude');
  assert.equal(update('Opus 4.7', 'claude'), first);
  assert.equal(update('GPT-5.5', 'gpt').getAttribute('data-model'), 'gpt');
  assert.equal(part.node.querySelector('.gslot').getAttribute('title'), 'GPT-5.5');
  for (const family of ['gemini', 'grok', 'kimi', 'glm', 'deepseek', 'muse', 'composer']) {
    assert.equal(update(family, family).getAttribute('data-model'), family);
  }
  assert.equal(update('Auto'), null);
  assert.equal(update('Default'), null);
  assert.equal(update('Opus 4.7'), null, 'the composer setting alone never chooses a badge');
  assert.equal(update('Unknown', 'constructor'), null);
  assert.equal(part.node.querySelector('.gslot').getAttribute('title'), null);
  part.update(groups(state({ apps, working: [], replies: [previous], ways }), NOW)[0].rows[0]);
  assert.equal(part.node.querySelector('.model-badge').getAttribute('data-model'), 'gemini');
});

test('Bot and Build have distinct paints local to each path, even when straight', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const paint = (app) => {
    const display = wayPart(() => stringsFor('en'), app);
    const item = document.createElement('div');
    item.className = 'item v-' + app;
    item.append(display.band);
    display.update(wayOf(raw([stage('past'), stage('here')])), 30, true);
    const line = display.band.querySelector('path[stroke]');
    const id = line.getAttribute('stroke').slice(5, -1);
    const tint = display.band.querySelectorAll('linearGradient').find((n) => n.getAttribute('id') === id);
    assert.equal(tint.getAttribute('gradientUnits'), 'userSpaceOnUse');
    const colors = [...tint.children].map((s) => s.getAttribute('stop-color'));
    assert.ok(colors.includes(app === 'build' ? '#ffb329' : '#f2489c'));
    if (app === 'grok') assert.equal(colors.at(-1), '#ac14ff');
    return id;
  };
  assert.equal(new Set([paint('grok'), paint('build'), paint('build')]).size, 3);
});

test('a bot of Grok at work has the head its replies have, and none where it has not spoken yet', () => {
  const bot = { id: 'b1', shape: 'round', color: '#a0f', photo: null };
  const said = { id: 'x1', app: 'grok', thread: 'b1', at: NOW - 60, unread: false, title: 'Helper', body: 'before', full: null, agent: null, bot };
  const [one] = workingOf([live({ app: 'grok', thread: 'b1', work: raw([stage('here', { does: 'work' })]) })]);
  assert.equal(lineOf(one, [{ ...said, thread: 'b2', bot: { ...bot, id: 'b2' } }, said]).bot, bot);
  assert.equal(lineOf(one, []).bot, null);
  assert.equal(doing(one.way, words), 'Working');
});

/** The apps from top to bottom, where GPT has been at work for three hours and these replies are there besides. */
const order = (...replies) => groups(state({ replies, working: workingOf([live({ id: 'live:g', app: 'gpt', thread: 'g', work: raw([stage('here')], { began: NOW - 3 * 3600 }) })]) }), NOW).map((group) => group.app.id);
const spoke = (app, ago, unread = false) => ({ id: `${app}-${ago}`, app, thread: `${app}-${ago}`, at: NOW - ago, unread, title: '', body: '', full: null, agent: null });

test('an app at work does not sink below those that have nothing new, however long it has been at it', () => {
  assert.deepEqual(order(spoke('claude', 60), spoke('hermes', 600)), ['gpt', 'claude', 'hermes']);
});

test('a reply that is new stands above an app that has been at work since before it, and gives way once it was read', () => {
  assert.deepEqual(order(spoke('claude', 60, true), spoke('hermes', 600)), ['claude', 'gpt', 'hermes']);
  assert.deepEqual(order(spoke('claude', 600), spoke('hermes', 60, true)), ['hermes', 'gpt', 'claude']);
  assert.deepEqual(order(spoke('claude', 60), spoke('hermes', 600, true)), ['hermes', 'gpt', 'claude'], 'also where another app has spoken since and was read');
  assert.deepEqual(order(spoke('claude', 60), spoke('hermes', 4 * 3600, true)), ['gpt', 'claude', 'hermes'], 'one from before it began does not');
});

test('of the apps at work the one that has been at it the longest stands first, and no step of theirs changes that', () => {
  const at = (last, ...replies) => groups(state({ replies: [spoke('hermes', 60), ...replies], working: workingOf([
    live({ id: 'live:g', app: 'gpt', thread: 'g', at: NOW - last, work: raw([stage('here')], { began: NOW - 86400 * 9 }) }),
    live({ id: 'live:c', app: 'claude', thread: 'c', at: NOW - 30, work: raw([stage('here')], { began: NOW - 300 }) }),
  ]) }), NOW).map((group) => group.app.id);
  assert.deepEqual([at(100), at(1)], [['gpt', 'claude', 'hermes'], ['gpt', 'claude', 'hermes']]);
  assert.deepEqual(at(1, spoke('claude', 20, true)), ['claude', 'gpt', 'hermes'], 'but not above one that has something new');
  assert.deepEqual(at(1, spoke('claude', 86400 * 2, true)), ['gpt', 'claude', 'hermes'], 'what was left unread for more than a day is not new');
});

test('its last reply keeps the line the conversation has while it goes on working', () => {
  const said = { id: 'c9', app: 'claude', thread: 'shop', at: NOW - 60, unread: true, title: 'The shop', body: 'before', full: null, agent: null };
  const rows = groups(state({ replies: [said], working: workingOf([live()]) }), NOW).flatMap((group) => group.rows);
  assert.deepEqual(rows.map((row) => row.id), ['head:t:shop', 'live:a', 'c9']);
});

/** Three conversations of Claude that spoke at these times, and those at work, in the view of every app. */
function shownWith(spoke, atWorkNow, more = {}) {
  const replies = Object.entries(spoke).map(([thread, [ago, unread = false]]) => ({ id: thread, app: 'claude', thread, at: NOW - ago, unread, title: thread, body: thread, full: null, agent: null }));
  const working = workingOf(Object.entries(atWorkNow).map(([thread, [began, at]]) => live({ id: `live:${thread}`, thread, at: NOW - at, work: raw([stage('here')], { began: NOW - began }) })));
  return groups(state({ replies, working, ...more }), NOW).flatMap((group) => group.rows).filter((one) => one.kind === 'reply').map((one) => one.id);
}

test('those at work take no place from what was said', () => {
  const spoke = { a: [900], b: [800], c: [100, true] };
  assert.deepEqual(shownWith(spoke, {}), ['c', 'b']);
  assert.deepEqual(shownWith(spoke, { a: [50, 1], b: [40, 2] }), ['live:b', 'live:a', 'c']);
});

test('a reply that is being read stays, whoever begins to work', () => {
  const ui = { view: 'inbox', app: 'all', openReply: 'o' };
  assert.ok(shownWith({ o: [3000], x: [100], y: [90] }, { a: [50, 1], b: [40, 2] }, { ui }).includes('o'));
});

test('with only its app on screen a conversation keeps its newest three replies while it goes on working', () => {
  const replies = [1, 2, 3, 4].map((nth) => ({ id: `r${nth}`, app: 'claude', thread: 'shop', at: NOW - 100 * nth, unread: false, title: 'The shop', body: 'said', full: null, agent: null }));
  const shown = (working) => groups(state({ replies, working, ui: { view: 'inbox', app: 'claude', openReply: null } }), NOW).flatMap((group) => group.rows).filter((one) => one.kind === 'reply').map((one) => one.id);
  assert.deepEqual([shown([]), shown(workingOf([live()]))], [['r1', 'r2', 'r3'], ['live:a', 'r1', 'r2', 'r3']]);
});

test('one at work stays on top however long a step takes and whoever answers meanwhile', () => {
  assert.deepEqual(shownWith({ x: [100], y: [90] }, { a: [400, 300] }), ['live:a', 'y', 'x']);
});

test('those at work do not change places as each moves on', () => {
  assert.deepEqual(shownWith({}, { a: [50, 1], b: [40, 9] }), shownWith({}, { a: [50, 9], b: [40, 1] }));
});

test('an app does not jump to the top with every step it takes', () => {
  const said = { id: 'g9', app: 'gpt', at: NOW - 5, unread: true, title: 'T', body: 'B', full: null, agent: null };
  const order = groups(state({ replies: [said], working: workingOf([live({ at: NOW })]) }), NOW).map((group) => group.app.id);
  assert.deepEqual(order, ['gpt', 'claude']);
});

test('once it is done its line goes, and an open one does not hold the list in place', () => {
  const open = toggleReply(state({ working: workingOf([live()]) }), 'live:a');
  assert.equal(open.ui.openReply, 'live:a');
  assert.equal(atWork(open, workingOf([live({ at: NOW })])).ui.openReply, 'live:a');
  assert.equal(atWork(open, []).ui.openReply, null);
  assert.equal(atWork(toggleReply(open, 'c1'), []).ui.openReply, 'c1', 'another that is open stays so');
});

test('lights are counted from what was done since, and never across two ways', () => {
  const at = (calls, began = 1) => ({ calls, began });
  assert.deepEqual([since(at(9), at(7)), since(at(9), null), since(at(9, 2), at(7, 1)), since(at(3), at(7))], [2, 0, 0, 0]);
});

test('the line bends out only where something is being done, ends at the ring, and is over with the last stage', () => {
  const going = courseOf([{ kind: 'past', y: 50 }, { kind: 'here', y: 80 }, { kind: 'deed', y: 105 }, { kind: 'deed', y: 150 }, { kind: 'ahead', y: 180 }]);
  assert.equal(going.ring.y, 150);
  assert.ok(going.ring.x > going.points[0].x);
  assert.ok(going.points.every((point, at) => !at || point.y > going.points[at - 1].y), 'it never turns back');
  assert.ok(Math.max(...going.points.slice(1).map((point, at) => Math.abs(point.x - going.points[at].x))) < 1.2, 'and has no corner');
  const straight = courseOf([{ kind: 'past', y: 50 }, { kind: 'here', y: 80 }]);
  assert.deepEqual([straight.ring.x, straight.bent], [straight.points[0].x, false]);
  const over = courseOf([{ kind: 'past', y: 50 }, { kind: 'past', y: 80 }]);
  assert.equal(over.ring, null);
  assert.ok(over.points.at(-1).y > 80);
});

/** A row for one at work on the stand-in page. `calm` says that the system asks for reduced motion. */
function row(t, calm = false) {
  Object.assign(globalThis, { document: page(), matchMedia: () => ({ matches: calm }) });
  t.after(() => { delete globalThis.document; delete globalThis.matchMedia; });
  const store = createStore(state({ working: workingOf([live()]) }));
  const line = () => groups(store.get(), NOW).flatMap((group) => group.rows).find((one) => one.id === 'live:a');
  const part = replyPart(line(), { store, now: () => NOW, text: () => stringsFor('en'), strip: '' });
  const box = (name, held) => { const node = document.createElement('div'); node.className = name; node.append(held); return node; };
  const group = box('grp', part.node);
  const view = box('view on', group);
  const shell = box('shell', view);
  document.body.append(shell);
  const draw = () => { if (line()) part.update(line()); };
  store.subscribe(draw);
  draw();
  const go = (calls) => store.set((before) => atWork(before, workingOf([live({ work: { ...live().work, calls } })])));
  return { store, part, go, group, view, shell, lights: () => part.node.querySelectorAll('.band-light') };
}

for (const app of ['gpt', 'ag', 'hermes']) test(`${app} bends at the first action, distinguishes finished tools and shows the whole turn on request`, (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const display = wayPart(() => stringsFor('en'), app);
  const open = (tools, began = NOW) => {
    const [one] = workingOf([live({ app, work: raw([stage('here', { does: 'work', deeds: tools.slice(-3) })], { tools, began }) })]);
    display.update(one.way, 30, true);
    return doing(one.way, words);
  };
  const tools = ['a', 'b', 'c', 'd'].map((name) => step({ does: 'read', what: name + '.py', running: false, took: 2 }));
  assert.equal(open(tools.slice(0, 1)), 'Read a.py');
  assert.equal(Number(display.band.querySelector('.ring').getAttribute('cx')), 38);
  assert.equal(display.node.querySelector('.deed .way-note').textContent, '2 s');
  assert.equal(open([...tools, step({ does: 'read', what: 'e.py', running: true })]), 'Reading e.py');
  const labels = (selector) => [...display.node.querySelectorAll(selector)].map((el) => el.textContent);
  assert.deepEqual(labels('.deed .way-name'), ['Read c.py', 'Read d.py', 'Reading e.py']);
  const button = display.node.querySelector('.way-more');
  button.click();
  assert.equal(button.getAttribute('aria-expanded'), 'true');
  assert.deepEqual(labels('.way-tools .way-name'), ['Read a.py', 'Read b.py', 'Read c.py', 'Read d.py', 'Reading e.py']);
  open(tools, NOW + 1);
  assert.equal(button.getAttribute('aria-expanded'), 'false');
  assert.equal(display.node.querySelector('.way-tools').hidden, true);
});

test('Hermes distinguishes a shared batch duration from a single tool duration in every language', () => {
  for (const { code } of LANGUAGES) {
    const text = stringsFor(code).way;
    const deeds = [true, false].map((batch) => step({ does: 'read', what: 'cart.py', took: 6, running: false, batch }));
    const shown = linesOf(wayOf(raw([stage('here', { said: 'Check', deeds })])), text);
    assert.deepEqual(shown.slice(1).map((d) => d.note), [text.batch + ' · ' + text.took(6), text.took(6)]);
  }
});

test('only future steps below the ring extend the line and skipped steps are named', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const display = wayPart(() => stringsFor('en'), 'ag');
  const steps = [stage('ahead'), stage('past', { said: 'Deploy', skipped: true }), stage('here', { said: 'Check', deeds: [step({})] })];
  display.update(wayOf(raw(steps)), 30, true);
  assert.equal(display.band.querySelectorAll('.coming').length, 0);
  assert.equal(display.node.querySelector('.past .way-note').textContent, 'Skipped');
  display.update(wayOf(raw([...steps, stage('ahead')])), 30, true);
  const path = display.band.querySelector('.coming').getAttribute('d');
  assert.ok(Number(path.split('V').at(-1)) > Number(display.band.querySelector('.ring').getAttribute('cy')));
});

test('a named background command still shows that it is running beside a later action', () => {
  for (const { code } of LANGUAGES) {
    const text = stringsFor(code).way;
    const show = (running, bad) => linesOf(wayOf(raw([stage('here', { said: 'Test', deeds: [
      step({ what: 'Build', running, bad, took: 8 }), step({ does: 'read', running: false }),
    ] })])), text)[1].note;
    assert.equal(show(true, false), text.now);
    assert.equal(show(false, true), text.failed);
    assert.equal(show(false, false), text.took(8));
  }
});

test('background cancellation and stop notices stay distinct from failures and completed commands', () => {
  for (const { code } of LANGUAGES) {
    const text = stringsFor(code).way;
    const actions = ['canceled', 'stopped'].map((termination) => step({ what: 'Build', running: false, took: 8, termination }));
    const notes = linesOf(wayOf(raw([stage('here', { said: 'Check', deeds: actions })])), text).slice(1).map((line) => line.note);
    assert.deepEqual(notes, [text.canceled, text.stopped].map((status) => `${status} · ${text.took(8)}`));
    assert.equal(new Set([...notes, text.failed, text.now]).size, 4);
    assert.equal(linesOf(wayOf(raw([stage('past', actions[0])])), text)[0].note, notes[0]);
  }
});

test('a failed background command keeps both its exit code and elapsed time', () => {
  for (const { code } of LANGUAGES) {
    const text = stringsFor(code).way;
    const failed = step({ what: 'Test', bad: true, running: false, took: 5, exitCode: 17 });
    const way = wayOf(raw([stage('past', failed), stage('here', { said: 'Check', deeds: [failed] })]));
    for (const row of linesOf(way, text).filter(({ kind }) => kind !== 'here')) {
      assert.match(row.note, /17/);
      assert.ok(row.note.includes(text.took(5)));
    }
  }
});

test('the row says what is being done, and shut it sends out no light', (t) => {
  const { part, go, lights } = row(t);
  assert.equal(part.node.querySelector('.rx').textContent, 'Mend');
  go(9);
  assert.equal(lights().length, 0);
});

test('open, each thing done is one light, a few at most at once, and nothing done is none', async (t) => {
  const { store, go, lights } = row(t);
  store.set((before) => toggleReply(before, 'live:a'));
  assert.equal(lights().length, 1, 'it is seen to be alive');
  go(4);
  assert.equal(lights().length, 1);
  go(6);
  assert.equal(lights().length, 3);
  go(60);
  assert.equal(lights().length, 6);
  for (const light of lights()) for (const stroke of light.children) for (const run of stroke.played) run.finish();
  await new Promise(setImmediate);
  assert.equal(lights().length, 0, 'a light that has arrived is gone');
});

test('no light sets out where nobody sees it, and what was done meanwhile sends none afterwards', (t) => {
  const { store, go, lights, group, view, shell } = row(t);
  store.set((before) => toggleReply(before, 'live:a'));
  const before = lights().length;
  let calls = 3;
  const page = document.documentElement;
  const away = { hidden: [() => page.setAttribute('data-paused', ''), () => page.removeAttribute('data-paused')], folded: [() => shell.classList.add('small'), () => shell.classList.remove('small')],
    'another view': [() => view.classList.remove('on'), () => view.classList.add('on')], 'another app': [() => group.classList.add('shut'), () => group.classList.remove('shut')] };
  for (const [name, [leave, come]] of Object.entries(away)) {
    leave();
    for (let step = 0; step < 50; step += 1) go(calls += 1);
    assert.equal(lights().length, before, name);
    come();
    go(calls);
    assert.equal(lights().length, before, `${name}, and back`);
  }
  go(calls += 1);
  assert.equal(lights().length, before + 1, 'seen again, the next thing done is a light again');
});

test('where neither a model nor a step is known no line is kept free for them, and the ring stands beside its words', (t) => {
  const { store, part } = row(t);
  store.set((before) => toggleReply(before, 'live:a'));
  const ring = () => Number(part.node.querySelector('.ring').getAttribute('cy'));
  const only = (more) => store.set((before) => atWork(before, workingOf([live({ work: raw([stage('here', { does: 'work' })], more) })])));
  only({ model: 'M', calls: 0 });
  const [held, before] = [part.node.querySelector('.way-by').hidden, ring()];
  only({ model: '', calls: 0 });
  assert.deepEqual([held, part.node.querySelector('.way-by').hidden, before - ring()], [false, true, 24]);
});

test('the ring turns while somebody is at work, and stands still, lit, while they wait for the user', (t) => {
  const { store, part } = row(t);
  const ring = () => [part.node.querySelectorAll('.turns').length, part.node.querySelectorAll('.ring.asks').length];
  assert.deepEqual(ring(), [1, 0]);
  store.set((before) => atWork(before, workingOf([live({ work: { ...live().work, waits: true } })])));
  assert.deepEqual(ring(), [0, 1]);
});

test('beside the title a small ring turns for somebody at work, until the row is opened or the user is asked', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const part = headPart({ now: () => NOW, text: () => stringsFor('en') });
  const turns = (more) => { part.update({ app: 'claude', title: 'T', at: NOW, lit: true, ...more }); return part.node.querySelectorAll('.busy').length; };
  assert.deepEqual([turns({}), turns({ live: true }), turns({ live: true }), turns({ live: true, watched: true }), turns({ live: true, question: true }), turns({ live: true }), turns({})], [0, 1, 1, 0, 0, 1, 0]);
  const heads = (state) => groups(state, NOW).flatMap((group) => group.rows).filter((one) => one.kind === 'head' && one.live).map((one) => one.watched);
  const working = state({ working: workingOf([live()]) });
  assert.deepEqual([heads(working), heads(toggleReply(working, 'live:a'))], [[false], [true]]);
});

test('the ring turns by the clock: begun late, begun again or laid out anew, it is where it would have been', (t) => {
  let now = 1000;
  t.mock.method(performance, 'now', () => now);
  const { store, part } = row(t);
  const ring = () => part.node.querySelector('.turns');
  const turned = () => ring().style.properties.get('--turned');
  assert.equal(turned(), '-1000ms');
  assert.equal(ring().tagName, 'svg', 'a shape that turns inside a picture is drawn anew for every frame');
  // The line is laid out while the row is shut, and the light only sets out once it is open, or shown again.
  now = 5000;
  for (const begins of ring().listeners.get('animationstart')) begins();
  assert.equal(turned(), '-1400ms');
  // A second later its line is laid out anew: a second further on, and at no other place.
  now = 6000;
  const before = ring();
  store.set((state) => atWork(state, workingOf([live({ work: raw([stage('here', { said: 'Mend' })]) })])));
  assert.notEqual(ring(), before);
  assert.equal(turned(), `-${(1400 + 1000) % 1800}ms`);
});

test('the light only goes round where it is seen, and in one place', (t) => {
  const { store, part } = row(t);
  const head = headPart({ now: () => NOW, text: () => stringsFor('en') });
  const box = (name, ...held) => { const node = document.createElement('div'); node.className = name; node.append(...held); return node; };
  const group = box('grp', head.node, part.node);
  const view = box('view on', group);
  const shell = box('shell', view);
  const root = box('', shell);
  const sheet = readFileSync(new URL('../styles/way.css', import.meta.url), 'utf8');
  const [, shown, selector] = /\n(html:not\(\[data-paused\]\)) ([^{}]+?) \{\s*animation: ring-turns/.exec(sheet) ?? [];
  assert.ok(shown, 'a panel that is not on screen plays none');
  const turning = (watched) => { head.update({ app: 'claude', title: 'T', at: NOW, lit: true, live: true, watched }); return [...root.querySelectorAll(selector)].map((ring) => (head.node.contains(ring) ? 'title' : 'line')); };
  assert.deepEqual(turning(false), ['title']);
  store.set((state) => toggleReply(state, 'live:a'));
  assert.deepEqual(turning(true), ['line']);
  for (const [node, name, on] of [[shell, 'small', true], [view, 'on', false], [group, 'shut', true]]) {
    node.classList.toggle(name, on);
    assert.deepEqual([turning(true), turning(false)], [[], []], name);
    node.classList.toggle(name, !on);
  }
  assert.deepEqual(turning(true), ['line']);
});

test('no light repeats, and where the system asks for reduced motion there is none', (t) => {
  const moving = row(t);
  moving.store.set((before) => toggleReply(before, 'live:a'));
  for (const light of moving.lights()) for (const stroke of light.children) for (const { timing } of stroke.played) assert.equal(timing.iterations, undefined);
  const calm = row(t, true);
  calm.store.set((before) => toggleReply(before, 'live:a'));
  assert.equal(calm.lights().length, 0);
});

test('the title line says when a conversation spoke last, that it waits, or that it is at work', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const said = (more) => {
    const part = headPart({ now: () => NOW, text: () => stringsFor('en') });
    part.update({ app: 'claude', title: 'T', at: NOW - 240, lit: true, ...more });
    return part.node.querySelector('.when').textContent;
  };
  assert.deepEqual([said({}), said({ question: true }), said({ live: true })], ['4 min', 'waits for you', 'right now']);
});

test('a question calls for the user until it was read or answered, and no longer', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const part = headPart({ now: () => NOW, text: () => stringsFor('en') });
  const calls = (more) => { part.update({ app: 'gpt', title: 'T', at: NOW - 240, ...more }); return part.node.classList.contains('waits'); };
  assert.deepEqual([calls({ question: true, lit: true }), calls({ question: true, lit: false }), calls({ question: false, lit: true })], [true, false, false]);
});

test('told anything, the page says anew how long ago a conversation spoke', (t) => {
  let now = NOW;
  const inbox = inboxOn(t, state(), { now: () => now });
  const receive = inStep(inbox.store, {}, true);
  const said = () => inbox.root.querySelector('.when').textContent;
  const before = said();
  now += 7200;
  receive({ working: [] });
  assert.deepEqual([before, said()], ['now', '2 h']);
});

test('the way to a reply is asked for when it is opened, and shown only as long as it is the open one', async () => {
  const first = { apps: [{ id: 'claude' }], replies: [{ id: 'c:1', app: 'claude', at: 1 }, { id: 'c:2', app: 'claude', at: 2 }], settings: { hidden: { claude: false } } };
  const store = createStore(adopt(first));
  const asked = [];
  const answers = {};
  const host = { read: () => {}, reading: () => {}, save: async () => true, steps: (id) => { asked.push(id); return new Promise((tell) => { answers[id] = tell; }); } };
  const receive = inStep(store, host, true);
  const settle = () => new Promise(setImmediate);
  store.set((before) => toggleReply(before, 'c:1'));
  store.set((before) => toggleReply(before, 'c:2'));
  assert.deepEqual(asked, ['c:1', 'c:2']);
  answers['c:1'](raw([stage('past')]));
  await settle();
  assert.deepEqual(store.get().ways, {}, 'it came too late');
  answers['c:2'](raw([stage('past')]));
  await settle();
  assert.deepEqual(Object.keys(store.get().ways), ['c:2']);
  receive({ working: [live()] });
  assert.deepEqual([store.get().working.length, store.get().replies.length], [1, 2], 'a word of the work alone leaves the rest');
  store.set((before) => toggleReply(before, 'live:a'));
  assert.equal(asked.length, 2, 'one at work is told of without asking');
  receive({ ...first, working: [] });
  assert.deepEqual([store.get().working, store.get().ui.openReply], [[], null]);
});

test('one that asked the user something says that it waits', () => {
  const [one] = workingOf([live({ work: { ...live().work, waits: true } })]);
  assert.equal(doing(one.way, words), 'Has a question for you');
  const head = groups(state({ working: [one] }), NOW).flatMap((group) => group.rows)[0];
  assert.equal(head.question, true);
});

test('whoever hears the page read out is told that a row waits or is at work', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const part = headPart({ now: () => NOW, text: () => stringsFor('en') });
  const told = (more) => { part.update({ app: 'claude', title: 'T', at: NOW, lit: true, ...more }); return part.says().split(' ').map((id) => [...part.node.querySelectorAll('.title, .when')].find((node) => node.getAttribute('id') === id).textContent); };
  assert.deepEqual([told({}), told({ question: true }), told({ live: true })], [['T'], ['T', 'waits for you'], ['T', 'right now']]);
});

test('a word of the work that comes before the page is ready does not push out the snapshot that waits', () => {
  const whole = { replies: [1], working: [], settings: {} };
  assert.deepEqual(whatWaits(whole, { working: [2] }), { ...whole, working: [2] });
  assert.equal(whatWaits({ working: [2] }, whole), whole);
  assert.deepEqual(whatWaits(null, { working: [2] }), { working: [2] });
});

test('a way that is no longer told of leaves no line behind when its reply is opened again', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const store = createStore(state({ ways: { c1: wayOf(raw([stage('past')])) }, ui: { view: 'inbox', app: 'all', openReply: 'c1' } }));
  const line = () => groups(store.get(), NOW).flatMap((group) => group.rows).find((one) => one.id === 'c1');
  const part = replyPart(line(), { store, now: () => NOW, text: () => stringsFor('en'), strip: '' });
  const bands = () => part.node.querySelectorAll('.band').length;
  part.update(line());
  assert.equal(bands(), 1);
  store.set((before) => ({ ...toggleReply(before, 'c1'), ways: {} }));
  part.update(line());
  assert.equal(bands(), 1, 'a drawer that shuts keeps what it holds until it is shut');
  store.set((before) => toggleReply(before, 'c1'));
  part.update(line());
  assert.equal(bands(), 0);
});

test('the way comes in between the words and the way out, and the words, just coming into sight, are left alone', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const store = createStore(state({ ui: { view: 'inbox', app: 'all', openReply: 'c1' } }));
  const line = () => groups(store.get(), NOW).flatMap((group) => group.rows).find((one) => one.id === 'c1');
  const part = replyPart(line(), { store, now: () => NOW, text: () => stringsFor('en'), strip: '' });
  const inside = () => part.node.querySelector('.dr-in').children;
  part.update(line());
  const [words, out] = inside();
  store.set((before) => ({ ...before, ways: { c1: wayOf(raw([stage('past')])) } }));
  part.update(line());
  assert.deepEqual([inside().length, inside()[0] === words, inside()[1].className, inside()[2] === out], [3, true, 'way', true]);
  store.set((before) => ({ ...before, ways: {} }));
  part.update(line());
  assert.deepEqual([inside().length, inside()[0] === words, inside()[1] === out], [2, true, true]);
});

test('lines on their way to a new place never make the list wider than the panel', () => {
  // While they glide their group does not cut them off, and a long title would then stretch it to its own length.
  const css = readFileSync(new URL('../styles/inbox.css', import.meta.url), 'utf8');
  assert.match(css.match(/\.grp\.loose > \.grp-in \{([^}]*)\}/)[1], /min-width: 0;/);
});

test('one of Hermes\'s agents at work is shown with its own name, and with its face where one of its replies has it', () => {
  const face = { color: '#ff8800', picture: null };
  const given = (name) => ({ id: `live:${name}/s`, app: 'hermes', thread: `${name}/s`, title: 'T', at: NOW, agent: { name, face: name }, work: raw([stage('here')]) });
  const working = workingOf([given('scout'), given('sage')]);
  const said = { id: 'h:1', app: 'hermes', thread: 'scout/other', at: NOW - 60, unread: false, title: 'O', body: 'B', full: null, agent: { name: 'scout', route: '', inverse: false, face } };
  const [group] = groups(state({ apps: [{ id: 'hermes', name: 'Hermes' }], replies: [said], working }), NOW);
  const heads = group.rows.filter((row) => row.kind === 'head' && row.live);
  assert.deepEqual(heads.map(({ agent }) => [agent.name, agent.face]), [['scout', face], ['sage', null]]);
  assert.equal(workingOf([{ ...given('scout'), agent: 'scout' }])[0].agent, null);
});

test('where only the model and the time are known, they are told without steps', () => {
  const way = wayOf({ model: 'Muse Wonder', calls: 0, took: 304, stages: [] });
  assert.equal(summed(way, words), 'Muse Wonder \u00b7 5 min 04 s');
  assert.deepEqual(linesOf(way, words), []);
  assert.deepEqual([wayOf({ model: '', stages: [] }), wayOf({ model: 'Muse Wonder' })?.model], [null, 'Muse Wonder']);
});

test('Build shows individual operations in the panel language and does not guess unknown actions', () => {
  const words = stringsFor('zh-CN').way;
  const way = wayOf({ stages:[{kind:'here', deeds:[
    {does:'action', what:'Read',running:false}, {does:'action', what:'Terminal', running:true},
  ]}] });
  assert.equal(doing(way,words),'正在运行终端命令');
  assert.equal(linesOf(way,words)[1].label,'读了文件');
  assert.equal(doing(wayOf({stages:[{kind:'here',deeds:[{does:'action',what:'__proto__',running:true}]}]}),words),'正在用工具');
});

test('a live list bends to the full depth on its first call, independent of the sender', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  for (const app of ['build', 'muse']) {
    const display = wayPart(() => stringsFor('en'), app);
    const tools = [step({ does: 'action', what: 'Read', running: true })];
    display.update(wayOf(raw([stage('here', { does: 'work', deeds: tools })], { tools })), 30, true);
    assert.equal(Number(display.band.querySelector('.ring').getAttribute('cx')), 38);
    assert.equal(display.node.querySelector('.deed .way-name').textContent, 'Reading a file');
  }
});
