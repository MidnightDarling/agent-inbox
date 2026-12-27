// The list as it changes, looked at frame by frame on a stage: what is in the way glides, what is not does not stir, nothing
// that stays on screen is ever gone, and the list's lower edge goes straight to where it will be.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { receive, toggleReply } from '../scripts/model/inbox.js';
import { withUi } from '../scripts/store.js';
import { stringsFor } from '../scripts/strings.js';
import { NOW, state } from './helpers.js';
import { MOST, TOP, stage, talks } from './stage.js';

/** Claude, GPT and Hermes from top to bottom, with two conversations each. */
const three = () => ['claude', 'gpt', 'hermes'].flatMap((app, at) => talks(app, 2, { ago: at }));
const groupOf = (line) => line.parent.parent.parent;
const choose = (inbox, app) => inbox.store.set((before) => withUi(before, { app }));
const said = (app, more = {}) => ({ id: `${app}-new`, app, thread: `${app}-new`, at: NOW, unread: true, title: 'new', body: 'just now', full: null, agent: null, ...more });
const between = (value, one, other, slack = 1) => value >= Math.min(one, other) - slack && value <= Math.max(one, other) + slack;

/** Everything a test wants to know of a change: `change` it, let `ms` go by, and note the list's height and each line's place at every frame. */
async function watch(inbox, change, ms = 700) {
  const lines = new Map(inbox.lines().map((line) => [line, [inbox.top(line)]]));
  const high = [inbox.high()];
  change();
  await inbox.run(ms, () => {
    high.push(inbox.high());
    for (const [line, tops] of lines) if (line.isConnected) tops.push(inbox.top(line));
  });
  return { high, lines };
}
const steps = (run) => run.slice(1).map((value, at) => Math.abs(value - run[at]));

test('a reply arrives: what is in its way glides aside, and what is not does not stir', async (t) => {
  const inbox = stage(t, state({ replies: three() }));
  const { lines, high } = await watch(inbox, () => inbox.store.set((before) => receive(before, said('gpt'))));
  const [claude, , hermes] = [0, 4, 8].map((at) => [...lines.values()][at]);
  // GPT had two conversations and has two again, so below it all is as before.
  assert.deepEqual([...new Set(hermes)], [hermes[0]]);
  assert.ok(steps(high).every((step) => step === 0));
  assert.equal(claude[claude.length - 1] - claude[0], 125);
  assert.ok(Math.max(...steps(claude)) < 20, `Claude moves in steps of ${Math.max(...steps(claude))} px`);
  // The line that parts it from the app that is above it now is one px high.
  assert.ok(Math.abs(claude[1] - claude[0]) <= 1, 'it sets out from where it was');
});

test('with only its app on screen the new lines are uncovered: the others and the lower edge go down together', async (t) => {
  const inbox = stage(t, state({ replies: talks('gpt', 3), ui: { app: 'gpt' } }));
  const { lines, high } = await watch(inbox, () => inbox.store.set((before) => receive(before, said('gpt'))));
  const lowest = [...lines.values()].pop();
  assert.equal(high[high.length - 1] - high[0], 62);
  high.slice(1).forEach((height, at) => { if (at < lowest.length - 1) assert.ok(Math.abs(TOP + height - lowest[at + 1] - 30) < 0.1, `frame ${at}: the edge is not where the last line ends`); });
});

test('another app is chosen: however long the lists are, the lower edge goes straight to where it will be', async (t) => {
  const week = [...talks('claude', 14, { said: 2 }), ...talks('gpt', 12, { said: 2 }), ...talks('hermes', 2)];
  const inbox = stage(t, state({ replies: week }));
  for (const app of ['claude', 'gpt', 'hermes', 'claude', 'all', 'gpt', 'all', 'hermes', 'gpt']) {
    const { high } = await watch(inbox, () => choose(inbox, app), 900);
    const [first, last] = [high[0], high[high.length - 1]];
    assert.ok(high.every((height) => between(height, first, last)), `to ${app}: from ${first} to ${last} by way of ${Math.min(...high)} and ${Math.max(...high)}`);
    assert.ok(high.every((height, at) => at === 0 || (height - high[at - 1]) * (last - first) >= -0.01), `to ${app} it turns back on its way`);
    // A list goes on far below the edge: what is not seen of it must not hurry the edge along.
    assert.ok(Math.max(...steps(high)) <= Math.abs(last - first) * 0.25 + 1, `to ${app} it goes ${Math.max(...steps(high)).toFixed(0)} of ${Math.abs(last - first)} px in one frame`);
  }
  assert.ok(inbox.high() <= MOST);
});

test('where groups open and shut the lower edge goes at the pace the styles give them, else at that of the lines', async (t) => {
  const styles = readFileSync(new URL('../styles/tokens.css', import.meta.url), 'utf8');
  const [, seconds, curve] = /\.fold-y \{[^}]*transition: grid-template-rows ([\d.]+)s var\(--(\w+)\)/.exec(styles);
  const easing = new RegExp(`--${curve}: (cubic-bezier\\([^)]*\\));`).exec(styles)[1];
  const inbox = stage(t, state({ replies: [...talks('claude', 2), ...talks('gpt', 6, { ago: 9 })], ui: { app: 'gpt' } }));
  const edge = () => inbox.scroll.played[inbox.scroll.played.length - 1].timing;
  choose(inbox, 'claude');
  assert.deepEqual([edge().duration, edge().easing], [Number(seconds) * 1000, easing]);
  await inbox.run(600);
  inbox.store.set((before) => receive(before, said('claude')));
  assert.equal(edge().easing, 'linear', 'worked out frame by frame, like the way of a line');
  // So it is where a reply opens and others are dropped with that.
  const unread = stage(t, state({ replies: talks('claude', 1, { said: 4, unread: 4 }) }));
  unread.store.set((before) => toggleReply(before, 'claude-0-0'));
  assert.equal(unread.scroll.played[unread.scroll.played.length - 1].timing.easing, easing);
});

test('lines that stay on screen when their app is chosen are there all the time', async (t) => {
  const inbox = stage(t, state({ replies: three() }));
  const gpt = groupOf(inbox.lines()[4]);
  const seen = [];
  choose(inbox, 'gpt');
  await inbox.run(600, () => seen.push(inbox.shown(gpt)));
  assert.ok(seen.every((opacity) => opacity === 1), 'that the app above was put away is no news of this one');
});

test('an app that has just spoken comes into focus at the top, once there is room', async (t) => {
  const inbox = stage(t, state({ replies: three() }));
  const gpt = groupOf(inbox.lines()[4]);
  const seen = [];
  inbox.store.set((before) => receive(before, said('gpt')));
  await inbox.run(700, () => seen.push(inbox.shown(gpt)));
  assert.deepEqual([seen[0], seen[6], seen[seen.length - 1]], [0, 0, 1]);
});

test('an app that is overtaken by the next before it is in sight comes into focus in its new place, and flies over nobody', async (t) => {
  const inbox = stage(t, state({ replies: three() }));
  const hermes = groupOf(inbox.lines()[8]);
  inbox.store.set((before) => receive(before, said('hermes', { at: NOW - 1 })));
  await inbox.run(60);
  inbox.store.set((before) => receive(before, said('gpt')));
  const seen = [];
  await inbox.run(700, () => seen.push(inbox.shown(hermes)));
  assert.deepEqual([seen[0], seen[6], seen[seen.length - 1]], [0, 0, 1]);
});

test('what is dropped fades where it stood, however far the list is scrolled, and only what was in sight', async (t) => {
  const inbox = stage(t, state({ replies: [...talks('claude', 40), ...talks('gpt', 40)], ui: { app: 'claude' }, settings: { recent: 'all' } }));
  inbox.scroll.scrollTop = 310;
  const words = (line) => line.querySelectorAll('.rl, .rx').map((part) => part.textContent).join('');
  const was = new Map(inbox.lines().map((line) => [words(line), inbox.top(line)]));
  choose(inbox, 'gpt');
  const left = inbox.ghosts();
  assert.ok(left.length > 15 && left.length < 30, `${left.length} copies of ${was.size} lines, of which about ${Math.round(MOST / 31)} are in sight`);
  for (const line of left) {
    assert.equal(line.style.position, 'absolute');
    // The list has shrunk under the pointer's wheel by now: on screen the line is where it was.
    assert.equal(TOP - inbox.scroll.scrollTop + parseFloat(line.style.top), was.get(words(line)), words(line));
  }
  await inbox.run(300);
  assert.equal(inbox.ghosts().length, 0);
});

test('an app that is put away with fewer lines than it had fades as a whole where it stood, and one that keeps them is folded up', async (t) => {
  const inbox = stage(t, state({ replies: [...talks('claude', 6), ...talks('gpt', 3, { ago: 9 })], ui: { app: 'claude' } }));
  const claude = groupOf(inbox.lines()[0]);
  const stood = inbox.lines().map((line) => inbox.top(line));
  choose(inbox, 'gpt');
  assert.deepEqual(inbox.ghosts().map((line) => TOP + parseFloat(line.style.top)), stood);
  assert.equal(inbox.shown(claude), 0, 'what is left of it is not seen a second time');
  await inbox.run(100);
  choose(inbox, 'claude');
  await inbox.run(60);
  assert.ok(inbox.shown(claude) > 0, 'chosen again at once it is coming back');
  await inbox.run(600);
  assert.equal(inbox.shown(claude), 1);
  choose(inbox, 'all');
  await inbox.run(600);
  const [before, lines] = [inbox.ghosts().length, inbox.lines().length];
  choose(inbox, 'gpt');
  assert.deepEqual([before, inbox.ghosts().length, lines], [0, 0, 8]);
});

test('opening the newest of several unread replies drops the ones before it: what stood under them glides up uncut', async (t) => {
  const inbox = stage(t, state({ replies: [...talks('claude', 1, { said: 4, unread: 4 }), ...talks('claude', 2).slice(1), ...talks('gpt', 2, { ago: 9 })] }));
  const group = groupOf(inbox.lines()[0]);
  const change = () => inbox.store.set((before) => toggleReply(before, 'claude-0-0'));
  const loose = [];
  const { high, lines } = await watch(inbox, () => { change(); loose.push(group.classList.contains('loose')); });
  assert.ok(Math.max(...steps(high)) < 40, `the edge jumps by ${Math.max(...steps(high))} px`);
  assert.equal(high[high.length - 1] - high[0], 126 - 3 * 30, 'one drawer more and three lines less');
  for (const tops of lines.values()) assert.ok(Math.max(0, ...steps(tops)) < 40);
  // While its lines glide the group lets them stand out below its end; at rest it ends where its last line does.
  assert.deepEqual([...loose, group.classList.contains('loose')], [true, false]);
});

test('a glide that is overtaken by the next change goes on from where it is, and never two run at once', async (t) => {
  const inbox = stage(t, state({ replies: talks('gpt', 3), ui: { app: 'gpt' } }));
  inbox.store.set((before) => receive(before, said('gpt', { at: NOW - 1 })));
  await inbox.run(100);
  const { lines, high } = await watch(inbox, () => inbox.store.set((before) => receive(before, said('gpt', { id: 'gpt-newer', thread: 'gpt-newer' }))));
  for (const tops of lines.values()) assert.ok(Math.abs(tops[1] - tops[0]) < 0.1, `a line jumps by ${tops[1] - tops[0]} px`);
  assert.ok(Math.abs(high[1] - high[0]) < 0.1);
  assert.ok(Math.max(...steps(high)) < 15, `the edge jumps by ${Math.max(...steps(high))} px`);
  for (const node of [inbox.scroll, ...inbox.lines()]) assert.ok(node.played.filter((one) => one.playState === 'running' && one.frames[0].height !== undefined).length <= 1);
});

test('a list that is long below the edge moves no more than what is seen of it', (t) => {
  const inbox = stage(t, state({ replies: talks('gpt', 300), ui: { app: 'gpt' }, settings: { recent: 'all' } }));
  inbox.store.set((before) => receive(before, said('gpt')));
  const moving = inbox.lines().filter((line) => line.played.some((one) => one.playState === 'running' && one.frames[0].transform)).length;
  assert.ok(moving > 15 && moving < 30, `${moving} of ${inbox.lines().length} lines glide`);
});

test('what comes into sight from below the edge glides in with the lines above it', async (t) => {
  const inbox = stage(t, state({ replies: [...talks('gpt', 1, { said: 6, unread: 6 }), ...talks('gpt', 40).slice(1)], ui: { app: 'gpt' }, settings: { recent: 'all' } }));
  // The replies were read somewhere else: of six lines three stay.
  const { lines } = await watch(inbox, () => inbox.store.set((before) => ({ ...before, replies: before.replies.map((reply) => ({ ...reply, unread: false })) })));
  const near = [...lines.values()].filter((tops) => tops.length > 2 && tops[tops.length - 1] < TOP + MOST);
  assert.ok(near.filter((tops) => tops[0] >= TOP + MOST).length >= 2, 'some of them stood below it');
  for (const tops of near) assert.ok(Math.max(...steps(tops)) < 15, `a line jumps by ${Math.max(...steps(tops))} px`);
});

test('the lower end of the list fades out only while more of it lies below, also once all is at rest', async (t) => {
  const inbox = stage(t, state({ replies: [...talks('claude', 30), ...talks('gpt', 2, { ago: 9 })], settings: { recent: 'all' } }));
  const more = () => inbox.scroll.classList.contains('more');
  await watch(inbox, () => choose(inbox, 'claude'));
  assert.equal(more(), true);
  await watch(inbox, () => choose(inbox, 'gpt'));
  assert.equal(more(), false);
});

test('a list that nobody sees is put in order without any of this', (t) => {
  for (const ui of [{ compact: true }, { view: 'usage' }]) {
    const inbox = stage(t, state({ replies: three(), ui }));
    inbox.store.set((before) => receive(before, said('gpt')));
    assert.ok([inbox.scroll, ...inbox.scroll.querySelectorAll('.grp, .hd, .item')].every((node) => node.played.length === 0), JSON.stringify(ui));
  }
});

test('where motion is to be reduced the list is simply put in order', (t) => {
  const inbox = stage(t, state({ replies: [...talks('claude', 2), ...talks('gpt', 2)] }), { calm: true });
  inbox.store.set((before) => receive(before, said('gpt')));
  choose(inbox, 'gpt');
  assert.equal(inbox.ghosts().length, 0);
  assert.ok([inbox.scroll, ...inbox.scroll.querySelectorAll('.grp, .hd, .item')].every((node) => node.played.length === 0));
});

test('with what was read hidden the list says that nothing is unread once the last reply is shut, in every tab', async (t) => {
  const inbox = stage(t, state({ replies: talks('claude', 2, { unread: 1 }).slice(0, 1), settings: { hideRead: true } }));
  const quiet = inbox.root.querySelector('.quiet');
  assert.equal(quiet.hidden, true);
  await watch(inbox, () => inbox.store.set((before) => toggleReply(before, 'claude-0-0')));
  assert.equal(quiet.hidden, true, 'it is being read');
  await watch(inbox, () => inbox.store.set((before) => toggleReply(before, 'claude-0-0')));
  assert.deepEqual([quiet.hidden, quiet.textContent, inbox.lines().length], [false, stringsFor('en').quiet.unread, 0]);
  choose(inbox, 'claude');
  assert.equal(quiet.textContent, stringsFor('en').quiet.unread);
});
