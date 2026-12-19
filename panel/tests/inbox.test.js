import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ALL, PEEK, drumSlot, groups, leaveFor, receive, setHidden, tabs, toggleReply } from '../scripts/model/inbox.js';
import { NOW, state } from './helpers.js';

test('with every app on screen each app shows only its newest replies', () => {
  const [claude, gpt] = groups(state());
  assert.deepEqual(claude.rows.map((row) => row.id), ['c1', 'c2']);
  assert.equal(claude.rows.length, PEEK);
  assert.deepEqual(gpt.rows.map((row) => row.id), ['g1']);
});

test('an app with no replies gets no group', () => {
  assert.deepEqual(groups(state()).map((group) => group.app.id), ['claude', 'gpt']);
});

test('a chosen app shows all its replies and the other groups are folded away', () => {
  const [claude, gpt] = groups(state({ ui: { app: 'claude' } }));
  assert.deepEqual(claude.rows.map((row) => row.id), ['c1', 'c2', 'c3']);
  assert.equal(claude.shown, true);
  assert.equal(gpt.shown, false);
});

test('a row is lit while it is unread or open', () => {
  const rows = groups(state({ ui: { openReply: 'c2' } }))[0].rows;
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
  const fresh = { id: 'g1', app: 'gpt', at: NOW, unread: true, title: 'again', body: '', full: null, steps: [], agent: null };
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
