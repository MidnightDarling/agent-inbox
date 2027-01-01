import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ALL, PEEK, SAID, arrivals, drumSlot, groups as groupsAt, leaveFor, receive, setHidden, tabs, tally, toggleReply } from '../scripts/model/inbox.js';
import { NOW, state } from './helpers.js';

/** The groups as they stand at the moment the made-up state is from. */
const groups = (from) => groupsAt(from, NOW);
/** The replies among a group's rows, without the title lines of their conversations. */
const replies = (group) => group.rows.filter((row) => row.kind === 'reply');

test('with every app on screen each app shows only its newest replies', () => {
  const [claude, gpt] = groups(state());
  assert.deepEqual(replies(claude).map((row) => row.id), ['c1', 'c2']);
  assert.equal(replies(claude).length, PEEK);
  assert.deepEqual(replies(gpt).map((row) => row.id), ['g1']);
});

test('the app that spoke last comes first, whichever app is chosen; the app bar keeps its order', () => {
  const said = { id: 'h1', app: 'hermes', at: NOW, unread: true, title: 'new', body: '', full: null, agent: null };
  const order = (from) => groups(from).map((group) => group.app.id);
  const before = state();
  assert.deepEqual(order(before), ['claude', 'gpt']);
  const after = receive(before, said);
  assert.deepEqual(order(after), ['hermes', 'claude', 'gpt']);
  assert.deepEqual(order({ ...after, ui: { ...after.ui, app: 'gpt' } }), ['hermes', 'claude', 'gpt']);
  assert.deepEqual(tabs(after, () => true).map((tab) => tab.id), [ALL, 'claude', 'gpt', 'hermes']);
  assert.deepEqual(before.apps.map((app) => app.id), ['claude', 'gpt', 'hermes'], 'the earlier state is untouched');
});

const aged = (id, days, more = {}) => ({ id, app: 'claude', at: NOW - days * 86400, unread: false, title: id, body: '', full: null, agent: null, ...more });
const shownIn = (from) => groups(from).flatMap((group) => replies(group).map((row) => row.id));

test('a chosen app goes back as far as the range picked, and all of it is all there is', () => {
  const said = [aged('now', 0.1), aged('two', 2), aged('six', 6), aged('twenty', 20), aged('hundred', 100)];
  const back = (recent) => shownIn(state({ replies: said, settings: { recent }, ui: { app: 'claude' } }));
  assert.deepEqual(back('1d'), ['now']);
  assert.deepEqual(back('3d'), ['now', 'two']);
  assert.deepEqual(back('7d'), ['now', 'two', 'six']);
  assert.deepEqual(back('30d'), ['now', 'two', 'six', 'twenty']);
  assert.deepEqual(back('all'), ['now', 'two', 'six', 'twenty', 'hundred']);
});

test('with every app on screen only the last day is shown, whatever the range', () => {
  const said = [aged('hour', 1 / 24), aged('day', 1), aged('older', 1.01), aged('g', 1.5, { app: 'gpt' })];
  for (const recent of ['1d', 'all']) assert.deepEqual(shownIn(state({ replies: said, settings: { recent } })), ['hour', 'day'], recent);
});

test('what is unread or open is never too old, and does not make the list of every app longer', () => {
  const said = [aged('old', 9), aged('missed', 40, { unread: true }), aged('missed too', 50, { unread: true }), aged('and this', 60, { unread: true })];
  assert.deepEqual(shownIn(state({ replies: said, ui: { app: 'claude' } })), ['missed', 'missed too', 'and this']);
  assert.deepEqual(shownIn(state({ replies: said, ui: { app: 'claude', openReply: 'old' } })), ['old', 'missed', 'missed too', 'and this']);
  assert.deepEqual(shownIn(state({ replies: said })), ['missed', 'missed too']);
});

test('an app that is folded away holds only its few lines, however far back the chosen one goes', () => {
  const said = [1, 2, 3, 4].flatMap((n) => [aged(`c${n}`, n / 100), aged(`g${n}`, n / 100, { app: 'gpt' })]);
  const [claude, gpt] = groups(state({ replies: said, settings: { recent: 'all' }, ui: { app: 'claude' } }));
  assert.deepEqual([replies(claude).length, replies(gpt).length], [4, PEEK]);
});

test('older replies that a longer range brings in have not just arrived', () => {
  const before = state();
  const more = [aged('d20', 20), { ...aged('new', 0), id: 'new' }, aged('h', 3, { app: 'hermes' })];
  assert.deepEqual([...arrivals({ ...before, replies: [...before.replies, ...more] }, before)], ['new', 'h']);
  assert.deepEqual([...arrivals(before, before)], []);
});

test('while a reply is open the apps stay where they are, and take their places once it is shut', () => {
  const order = (from, standing) => groupsAt(from, NOW, standing).map((group) => group.app.id);
  const reading = toggleReply(state(), 'c1');
  const more = receive(receive(reading, aged('g9', 0, { app: 'gpt', at: NOW + 5 })), aged('h9', 0, { app: 'hermes', at: NOW + 9 }));
  assert.deepEqual(order(more, ['claude', 'gpt']), ['claude', 'gpt', 'hermes'], 'one that was not there comes below');
  assert.deepEqual(order(toggleReply(more, 'c1'), ['claude', 'gpt', 'hermes']), ['hermes', 'gpt', 'claude']);
});

test('apps that spoke at the same moment stand in their fixed order', () => {
  const same = state();
  assert.deepEqual(groups({ ...same, replies: [...same.replies].reverse().map((reply) => ({ ...reply, at: NOW })) }).map((group) => group.app.id), ['claude', 'gpt']);
});

test('an app with no replies gets no group', () => {
  assert.deepEqual(groups(state()).map((group) => group.app.id), ['claude', 'gpt']);
});

test('a chosen app shows all its replies and the other groups are folded away', () => {
  const [claude, gpt] = groups(state({ ui: { app: 'claude' } }));
  assert.deepEqual(replies(claude).map((row) => row.id), ['c1', 'c2', 'c3']);
  assert.equal(claude.shown, true);
  assert.equal(gpt.shown, false);
});

test('a row is lit while it is unread or open', () => {
  const rows = replies(groups(state({ ui: { openReply: 'c2' } }))[0]);
  assert.deepEqual(rows.map((row) => [row.id, row.lit, row.open]), [['c1', true, false], ['c2', true, true]]);
});

test('opening a reply reads it; shutting it leaves it read', () => {
  const before = state();
  const opened = toggleReply(before, 'c1');
  assert.equal(opened.ui.openReply, 'c1');
  assert.equal(opened.replies.find((reply) => reply.id === 'c1').unread, false);
  assert.equal(before.replies.find((reply) => reply.id === 'c1').unread, true, 'the earlier state is untouched');
  const shut = toggleReply(opened, 'c1');
  assert.equal(shut.ui.openReply, null);
  assert.equal(shut.replies.find((reply) => reply.id === 'c1').unread, false);
});

test('leaving for a conversation reads the reply and shuts its row', () => {
  const left = leaveFor(state({ ui: { openReply: 'g1' } }), 'g1');
  assert.equal(left.ui.openReply, null);
  assert.equal(left.replies.find((reply) => reply.id === 'g1').unread, false);
});

test('a reply that arrives goes first, and replaces an earlier copy of itself', () => {
  const fresh = { id: 'g1', app: 'gpt', at: NOW, unread: true, title: 'again', body: '', full: null, agent: null };
  const next = receive(state(), fresh);
  assert.equal(next.replies.length, 4);
  assert.equal(next.replies[0].title, 'again');
});

test('the app bar counts unread replies per app and in all', () => {
  const all = tabs(state(), () => true);
  assert.deepEqual(all.map((tab) => [tab.id, tab.count]), [[ALL, 3], ['claude', 2], ['gpt', 1], ['hermes', 0]]);
});

test('in the usage view the app bar shows no counts and dims apps without usage', () => {
  const all = tabs(state({ ui: { view: 'usage' } }), (id) => id === 'claude');
  assert.deepEqual(all.map((tab) => [tab.id, tab.count, tab.off]), [[ALL, 0, false], ['claude', 0, false], ['gpt', 0, true], ['hermes', 0, true]]);
});

test('the compact row counts the unread replies of every shown app, whatever view was folded', () => {
  const counted = [['claude', 2], ['gpt', 1], ['hermes', 0]];
  for (const view of ['inbox', 'usage', 'setup']) {
    assert.deepEqual(tally(state({ ui: { view, compact: true } })).map((entry) => [entry.id, entry.count]), counted, view);
  }
  assert.equal(tally(state())[0].name, 'Claude Code');
});

test('a hidden app has no place in the compact row', () => {
  assert.deepEqual(tally(setHidden(state(), 'gpt', true)).map((entry) => entry.id), ['claude', 'hermes']);
});

test('a hidden app leaves the list and the app bar, is not counted, and cannot stay chosen', () => {
  const hidden = setHidden(state({ ui: { app: 'gpt' } }), 'gpt', true);
  assert.equal(hidden.ui.app, ALL);
  assert.deepEqual(groups(hidden).map((group) => group.app.id), ['claude']);
  assert.deepEqual(tabs(hidden, () => true).map((tab) => [tab.id, tab.count]), [[ALL, 2], ['claude', 2], ['hermes', 0]]);
});

test('the drum shows the current word with its neighbours above and below', () => {
  assert.deepEqual([0, 1, 2].map((index) => drumSlot(index, 0)), [0, 1, -1]);
  assert.deepEqual([0, 1, 2].map((index) => drumSlot(index, 1)), [-1, 0, 1]);
  assert.deepEqual([0, 1, 2].map((index) => drumSlot(index, 2)), [1, -1, 0]);
});

// Three conversations of one app: `a` has four replies, of which the two oldest are unread; `b`
// and `c` have one each. They were written in turns, so by time alone they lie mixed together.
const said = (id, thread, age, unread = false) => ({ id, app: 'claude', thread, at: NOW - age, unread, title: thread, body: id, full: null, agent: null });
const talks = (ui = {}) => state({ replies: [
  said('a4', 'a', 10), said('b1', 'b', 20), said('a3', 'a', 30), said('c1', 'c', 40), said('a2', 'a', 50, true), said('a1', 'a', 60, true),
], ui });
// A conversation's title line is written [conversation]; under it stand its replies.
const lines = (rows) => rows.map((row) => (row.kind === 'head' ? `[${row.thread ?? row.newest}]` : row.id));

test('the replies of one conversation stay together, under its title', () => {
  const [claude] = groups(talks({ app: 'claude' }));
  // Conversations by their newest reply; inside one, newest first, the newest one included.
  assert.deepEqual(lines(claude.rows), ['[a]', 'a4', 'a3', 'a2', 'a1', '[b]', 'b1', '[c]', 'c1']);
});

test('a title line names its conversation after the newest reply and is lit while a line under it is', () => {
  const rows = groups(talks({ app: 'claude' }))[0].rows.filter((row) => row.kind === 'head');
  assert.deepEqual(rows.map((row) => [row.id, row.title, row.newest, row.lit]), [['head:t:a', 'a', 'a4', true], ['head:t:b', 'b', 'b1', false], ['head:t:c', 'c', 'c1', false]]);
  const opened = groups(talks({ app: 'claude', openReply: 'b1' }))[0].rows.find((row) => row.id === 'head:t:b');
  assert.equal(opened.lit, true);
  // A reply that names no conversation gets a title line of its own, which cannot be taken for a conversation's.
  assert.deepEqual(groups(state())[0].rows.filter((row) => row.kind === 'head').map((row) => row.id), ['head:r:c1', 'head:r:c2']);
});

test('a conversation shows only its newest few replies once they are read', () => {
  const [claude] = groups(state({ replies: [said('r5', 'r', 10), said('r4', 'r', 20), said('r3', 'r', 30), said('r2', 'r', 40), said('r1', 'r', 50)], ui: { app: 'claude' } }));
  assert.deepEqual(lines(claude.rows), ['[r]', 'r5', 'r4', 'r3']);
  assert.equal(replies(claude).length, SAID);
});

test('every unread reply of a conversation on screen has a line, so the count in the app bar can be found', () => {
  const many = state({ replies: [1, 2, 3, 4, 5].map((n) => said(`m${6 - n}`, 'm', n * 10, true)) });
  for (const ui of [{ app: 'claude' }, {}]) {
    const [claude] = groups({ ...many, ui: { ...many.ui, ...ui } });
    assert.deepEqual(lines(claude.rows), ['[m]', 'm5', 'm4', 'm3', 'm2', 'm1']);
  }
  assert.equal(tabs(many, () => true).find((tab) => tab.id === 'claude').count, 5);
});

test('a line that is opened stays on screen, though it is read now', () => {
  // With every app on screen an older line is there only because it is unread, and opening it reads it.
  const [claude] = groups(toggleReply(talks(), 'a2'));
  assert.deepEqual(lines(claude.rows), ['[a]', 'a4', 'a2', '[b]', 'b1']);
  assert.equal(claude.rows.find((row) => row.id === 'a2').open, true);
});

test('with every app on screen a conversation shows its newest reply and what is still unread', () => {
  const [claude] = groups(talks());
  // The newest conversations only; a3 was read and is not the newest, so it gives way to the unread ones.
  assert.deepEqual(lines(claude.rows), ['[a]', 'a4', 'a2', 'a1', '[b]', 'b1']);
  assert.equal(new Set(claude.rows.map((row) => row.thread)).size, PEEK);
});

test('a reply that belongs to no conversation is a conversation of its own', () => {
  const [claude] = groups(state({ ui: { app: 'claude' } }));
  assert.deepEqual(lines(claude.rows), ['[c1]', 'c1', '[c2]', 'c2', '[c3]', 'c3']);
});

test('opening a reply also reads what the conversation said before it, and nothing else', () => {
  const opened = toggleReply(talks(), 'a2');
  const unread = opened.replies.filter((reply) => reply.unread).map((reply) => reply.id);
  assert.deepEqual(unread, []);
  const other = toggleReply(state({ replies: [said('a2', 'a', 50, true), said('a1', 'a', 60, true), said('b0', 'b', 70, true), said('a5', 'a', 5, true)] }), 'a2');
  assert.deepEqual(other.replies.filter((reply) => reply.unread).map((reply) => reply.id), ['b0', 'a5']);
  const left = leaveFor(talks(), 'a2');
  assert.deepEqual(left.replies.filter((reply) => reply.unread).map((reply) => reply.id), []);
});

test('what is read with a reply stays inside its own conversation', () => {
  const unreadAfter = (replies, id) => toggleReply(state({ replies }), id).replies.filter((reply) => reply.unread).map((reply) => reply.id);
  // Another app may name a conversation the same way.
  assert.deepEqual(unreadAfter([said('a2', 'a', 50, true), { ...said('g0', 'a', 60, true), app: 'gpt' }], 'a2'), ['g0']);
  // Replies that name no conversation have nothing in common.
  assert.deepEqual(unreadAfter(state().replies, 'c1'), ['c3', 'g1']);
  assert.deepEqual(unreadAfter([{ ...said('n2', null, 50, true) }, { ...said('n1', null, 60, true) }], 'n2'), ['n1']);
  // Two replies of the same moment: neither came before the other.
  assert.deepEqual(unreadAfter([said('t2', 't', 50, true), said('t1', 't', 50, true)], 't1'), ['t2']);
});

test('a title line stays the same line when its conversation is answered again, and follows the new reply', () => {
  const before = talks({ app: 'claude' });
  const scout = { name: 'scout', route: 'Codex', inverse: false };
  const after = receive(before, { ...said('b2', 'b', 0, true), title: 'renamed', agent: scout, question: true });
  const head = (state) => groups(state)[0].rows.find((row) => row.kind === 'head' && row.thread === 'b');
  // The same id, so the line on the page is kept and its figure can answer the reply.
  assert.equal(head(after).id, head(before).id);
  assert.deepEqual([head(before).newest, head(before).title, head(before).agent, head(before).lit], ['b1', 'b', null, false]);
  assert.deepEqual([head(after).newest, head(after).title, head(after).agent, head(after).question, head(after).lit], ['b2', 'renamed', scout, true, true]);
  // The conversation that was answered last now comes first.
  assert.deepEqual(lines(groups(after)[0].rows).slice(0, 3), ['[b]', 'b2', 'b1']);
});

/** The state with what was read hidden. */
const tidy = (overrides = {}) => state({ ...overrides, settings: { ...overrides.settings, hideRead: true } });

test('with what was read hidden only the unread replies have a line, also in a chosen app and however far it goes back', () => {
  assert.deepEqual(shownIn(tidy()), ['c1', 'c3', 'g1']);
  assert.deepEqual(shownIn(tidy({ settings: { recent: 'all' }, ui: { app: 'claude' } })), ['c1', 'c3', 'g1']);
  assert.deepEqual(shownIn(state({ ui: { app: 'claude' } })), ['c1', 'c2', 'c3', 'g1'], 'and all of them have one while it is off');
});

test('a read conversation that is hidden takes no place from an unread one', () => {
  const said = [aged('read', 0.01), aged('read too', 0.02), aged('missed', 0.03, { unread: true })];
  assert.deepEqual(shownIn(state({ replies: said })), ['read', 'read too']);
  assert.deepEqual(shownIn(tidy({ replies: said })), ['missed']);
});

test('of a conversation with both, the read replies are hidden and its title line stays', () => {
  const said = [aged('new', 0.01, { thread: 't', unread: true }), aged('old', 0.02, { thread: 't' })];
  const [group] = groups(tidy({ replies: said, ui: { app: 'claude' } }));
  assert.deepEqual(group.rows.map((row) => [row.kind, row.title]), [['head', 'new'], ['reply', 'new']]);
});

test('a reply that is being read is hidden once it is shut, not while it is open', () => {
  const opened = toggleReply(tidy(), 'c1');
  assert.deepEqual(shownIn(opened), ['c1', 'c3', 'g1']);
  assert.deepEqual(shownIn(toggleReply(opened, 'c1')), ['g1', 'c3'], 'the app then stands where its newest unread reply puts it');
  assert.deepEqual(shownIn(leaveFor(tidy(), 'c1')), ['g1', 'c3'], 'and as soon as its conversation was opened');
});

test('who is at work keeps a line while what was read is hidden, without the read replies under it', () => {
  const way = { model: '', calls: 1, earlier: 0, took: null, began: NOW - 5, waits: false, stages: [] };
  const working = [{ id: 'live:t', app: 'claude', thread: 't', title: 'busy', at: NOW, agent: null, way }];
  const said = [aged('old', 0.02, { thread: 't' })];
  assert.deepEqual(shownIn(tidy({ replies: said, working })), ['live:t']);
  assert.deepEqual(shownIn(tidy({ replies: said, working, ui: { app: 'claude' } })), ['live:t']);
});

test('a question that was read and not answered stays while what was read is hidden, however old, and goes once it is answered', () => {
  const asked = (unanswered, more = {}) => [aged('asked', 2, { app: 'gpt', thread: 't', question: true, unanswered, ...more }), aged('said before', 2.1, { app: 'gpt', thread: 't' })];
  assert.deepEqual(shownIn(tidy({ replies: asked(true) })), ['asked']);
  assert.deepEqual(shownIn(tidy({ replies: asked(true), settings: { recent: '1d' }, ui: { app: 'gpt' } })), ['asked']);
  assert.deepEqual(shownIn(tidy({ replies: asked(false) })), []);
  assert.deepEqual(shownIn(tidy({ replies: asked(true), settings: { keepAsked: false } })), [], 'unless the user wants it to go once it was read');
  assert.deepEqual(shownIn(tidy({ replies: asked(true, { unread: true }), settings: { keepAsked: false } })), ['asked'], 'unread, it stands there in any case');
  const read = toggleReply(toggleReply(tidy({ replies: asked(true, { unread: true }) }), 'asked'), 'asked');
  assert.deepEqual([shownIn(read), read.replies[0].unread], [['asked'], false]);
  assert.deepEqual(shownIn(state({ replies: asked(true) })), [], 'with nothing hidden it is as old as any other');
});

test('what is hidden is only not shown: the replies stay, and are there again once it is switched off', () => {
  const read = tidy({ replies: [aged('one', 0.1), aged('two', 0.2)] });
  assert.deepEqual(groups(read), []);
  assert.deepEqual(shownIn({ ...read, settings: { ...read.settings, hideRead: false } }), ['one', 'two']);
});

test('Grok Bot and Grok Build share a tab but retain their own conversations and switches', () => {
  const apps = [{ id: 'grok', name: 'Grok', family: 'Grok' }, { id: 'build', name: 'Grok Build', within: 'grok' }];
  const from = state({ apps, replies: [
    aged('x:abc:1', 0, { app: 'grok', thread: 'abc', unread: true }),
    aged('b:abc:1', 0, { app: 'build', thread: 'build:abc', unread: true }),
  ] });
  assert.deepEqual(tabs(from, () => false).map((t) => [t.id, t.count]), [['all', 2], ['grok', 2]]);
  assert.equal(groups(from)[0].rows.filter(r => r.kind === 'head').length, 2);
  assert.deepEqual(shownIn(setHidden(from, 'grok', true)), ['b:abc:1']);
  assert.deepEqual(shownIn(setHidden(from, 'build', true)), ['x:abc:1']);
});
