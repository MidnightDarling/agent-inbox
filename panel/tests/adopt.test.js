import assert from 'node:assert/strict';
import { test } from 'node:test';

import { adopt, records, refusal, settings as settingsIn } from '../scripts/data/adopt.js';

const reply = { id: 'c:1', app: 'claude', thread: 'local_1', at: 100, unread: true, title: 'T', body: 'B', full: 'B', agent: null, bot: null, question: false, unanswered: false, channel: null, news: false };
const settings = { language: 'de', motion: 'rich', recent: '30d', startup: null, sync: false, hideRead: true, keepAsked: false, wake: false, perch: false, clear: 7, updates: false, sound: false, volume: 30, tones: { claude: 'wood' }, hidden: { claude: false, gpt: true }, revision: 4 };
const whole = { version: '1.2.3', apps: [{ id: 'claude', name: 'Claude Code' }, { id: 'gpt', name: 'GPT' }], replies: [reply],
  usage: { claude: { windows: [{ kind: 'five_hour', used: 10, span: 18000, resetsAt: null }] } }, usageAllowed: { claude: true },
  defaults: { tones: { claude: 'strings' } }, settings, pinned: false };

test('a well-formed snapshot is taken over as it is', () => {
  const state = adopt(whole);
  assert.deepEqual(state.replies, [reply]);
  assert.deepEqual(state.settings, settings);
  assert.deepEqual(state.apps, whole.apps);
  assert.equal(state.version, '1.2.3');
  assert.equal(state.ui.pinned, false);
  assert.equal(state.ui.view, 'inbox');
  assert.equal(state.usageAllowed.claude, true);
  assert.equal(state.sounds, null);
  assert.deepEqual(adopt({ ...whole, tones: ['wood', 7, 'off'] }).sounds, ['wood', 'off']);
});

test('with no app connected the panel opens on the setup view', () => {
  assert.equal(adopt({ ...whole, settings: { ...settings, hidden: { claude: true, gpt: true } } }).ui.view, 'setup');
  // With nothing connected the panel opens on setup at the page where apps are connected; otherwise setup begins with its first page.
  assert.equal(adopt({ ...whole, settings: { ...settings, hidden: { claude: true, gpt: true } } }).ui.tab, 'apps');
  assert.equal(adopt(whole).ui.tab, 'look');
});

test('what is not a snapshot gives an empty panel instead of a broken one', () => {
  for (const raw of [null, undefined, 'text', 7, [], {}]) {
    const state = adopt(raw);
    assert.deepEqual([state.apps, state.replies, state.usage], [[], [], {}]);
    assert.equal(state.settings.motion, 'calm');
    assert.equal(state.settings.volume, 55);
    assert.equal(typeof state.version, 'string');
  }
});

test('replies that are not well-formed are left out, and the rest are tidied', () => {
  const { replies } = records({ replies: [
    reply,
    null,
    { id: 7, app: 'claude', at: 1 },
    { id: 'c:2', app: 'claude', at: 'yesterday' },
    { id: 'c:3', app: 'claude', thread: 7, at: 5, unread: 'yes', title: 9, body: null, full: {}, agent: 'someone', bot: 'robot' },
    { id: 'h:1', app: 'hermes', at: 6, agent: { name: 'scout', route: 'Codex', inverse: 1 } },
  ] });
  assert.deepEqual(replies.map((item) => item.id), ['c:1', 'c:3', 'h:1']);
  assert.deepEqual(replies[1], { id: 'c:3', app: 'claude', thread: null, at: 5, unread: false, title: '', body: '', full: null, agent: null, bot: null, question: false, unanswered: false, channel: null, news: false });
  assert.deepEqual(replies[2].agent, { name: 'scout', route: 'Codex', inverse: false, face: null });
  // A reply that names no conversation, or names it with nothing, belongs to none.
  assert.equal(replies[2].thread, null);
  assert.equal(records({ replies: [{ ...reply, thread: '' }] }).replies[0].thread, null);
});

test("an agent of Hermes is given its own face, and only a face that can be trusted", () => {
  const picture = 'data:image/png;base64,iVBORw0KGgo=';
  const faces = {
    scout: { color: '#7A3EC8', picture },
    muse: { color: 'red; background: url(x)', picture: 'javascript:alert(1)' },
    sage: { color: '#2c9e6a', picture: 'data:image/svg+xml;base64,PHN2Zz4=' },
    odd: 'not a face',
  };
  const agentNamed = (face) => ({ id: `h:${face}`, app: 'hermes', at: 1, agent: { name: face, face } });
  const { replies } = records({ faces, replies: ['scout', 'muse', 'sage', 'odd', 'gone'].map(agentNamed) });
  assert.deepEqual(replies.map((item) => item.agent.face), [
    { color: '#7a3ec8', picture }, null, { color: '#2c9e6a', picture: null }, null, null,
  ]);
  // A face is looked up by name, not by anything a record could make up, such as a name that is a property of every object.
  assert.equal(records({ faces, replies: [agentNamed('constructor')] }).replies[0].agent.face, null);
});

test("a bot of Grok is given its photo by name, and keeps its drawn head where there is none to trust", () => {
  const picture = 'data:image/png;base64,iVBORw0KGgo=';
  const faces = { 'grok:a': { picture }, 'grok:b': { picture: 'javascript:alert(1)' } };
  const { replies } = records({ faces, replies: ['grok:a', 'grok:b', 'grok:gone', 'constructor', 7].map((face, at) => ({ id: `x:${at}`, app: 'grok', at: 1, bot: { id: 'b', shape: 'cloud', face } })) });
  const drawn = { id: 'b', shape: 'cloud' };
  assert.deepEqual(replies.map((item) => item.bot), [{ ...drawn, photo: picture }, drawn, drawn, drawn, drawn]);
});

test('settings that make no sense fall back one by one', () => {
  const state = adopt({ settings: { language: 5, motion: 'frantic', recent: 'toString', startup: 'maybe', sync: 1, wake: 'no', perch: 0, clear: 90, updates: 'off', sound: 'on', volume: 400, tones: { claude: 3, gpt: 'wood' }, hidden: { claude: 'no', gpt: true }, revision: 'late' } });
  assert.deepEqual(state.settings, { language: 'en', motion: 'calm', recent: '7d', startup: null, sync: true, hideRead: false, keepAsked: true, wake: true, perch: true, clear: 0, updates: true, sound: true, volume: 55, tones: { gpt: 'wood' }, hidden: { gpt: true }, revision: 0 });
});

test('whether the panel starts at login is taken over only as a plain yes or no', () => {
  for (const [given, taken] of [[true, true], [false, false], [null, null], [undefined, null], ['true', null], [1, null]]) {
    assert.equal(settingsIn({ startup: given }).startup, taken, String(given));
  }
});

test('why the window left something as it was is a name, or nothing where it did as it was asked', () => {
  assert.equal(refusal({ ...settings, refused: 'denied' }), 'denied');
  assert.equal(refusal(settings), null);
  assert.equal(refusal({ ...settings, refused: { toString: 'x' } }), null);
  assert.equal(refusal(false), 'failed', 'the window could not carry it out at all');
});
