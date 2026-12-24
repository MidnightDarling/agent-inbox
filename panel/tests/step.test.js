import assert from 'node:assert/strict';
import { test } from 'node:test';

import { adopt } from '../scripts/data/adopt.js';
import { applied } from '../scripts/data/keeping.js';
import { inStep } from '../scripts/data/step.js';
import { setHidden, toggleReply } from '../scripts/model/inbox.js';
import { createStore, withSettings } from '../scripts/store.js';

const raw = {
  apps: [{ id: 'claude', name: 'Claude Code' }, { id: 'ag', name: 'Antigravity' }],
  replies: [{ id: 'c:1', app: 'claude', at: 1, unread: true }],
  settings: { language: 'de', motion: 'calm', recent: '7d', startup: null, sync: true, wake: true, perch: true, sound: true, volume: 55, tones: {}, hidden: { claude: false, ag: false }, revision: 1 },
};

/** The snapshot with the settings as they were at `revision`, changed by `fields`. */
const at = (revision, fields = {}) => ({ ...raw, settings: { ...raw.settings, ...fields, revision } });

/**
 * A panel's page whose window keeps `file`, with the clock held by the test. `meanwhile` is called
 * while a save is on its way: after the window kept it, before the page has the answer.
 */
function panel(t, first, whole, file = raw.settings) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const world = { saved: [], read: [], reading: [], file, refuse: false, meanwhile: () => {} };
  const host = {
    read: (id) => world.read.push(id),
    reading: (id) => world.reading.push(id),
    save: async (made) => {
      world.saved.push(made);
      if (!world.refuse) world.file = { ...applied(world.file, made), revision: world.file.revision + 1 };
      const answer = world.refuse ? false : world.file;
      world.meanwhile();
      return answer;
    },
  };
  const store = createStore(adopt(first));
  const receive = inStep(store, host, whole);
  const rest = async () => {
    t.mock.timers.tick(250);
    await new Promise(setImmediate);
  };
  // What the page tells the window of replies goes out one after the other: this lets all of it go out.
  world.told = () => new Promise(setImmediate);
  return Object.assign(world, { store, receive, rest, host, set: (fields) => store.set((state) => withSettings(state, fields)) });
}

test('only the setting that was changed goes to the window, once it rests, and the answer is shown', async (t) => {
  const world = panel(t, raw, true, { ...raw.settings, hidden: { claude: false, ag: true } });
  world.set({ volume: 30 });
  world.set({ volume: 20 });
  assert.deepEqual(world.saved, []);
  await world.rest();
  assert.deepEqual(world.saved, [{ volume: 20 }]);
  assert.equal(world.store.get().settings.hidden.ag, true, 'another panel had disconnected it');
  await world.rest();
  assert.equal(world.saved.length, 1);
});

/** A window that has starting at login, and leaves it as it is for the reason `why`, if there is one. */
function withStartup(t, startup, why) {
  const world = panel(t, at(1, { startup }), true, at(1, { startup }).settings);
  const save = world.host.save;
  world.host.save = async (made) => {
    if (!why || !('startup' in made)) return save(made);
    const { startup: asked, ...others } = made;
    world.asked = asked;
    return { ...await save(others), refused: why };
  };
  return world;
}

test('starting at login that the window switched as it was asked shows so, and nothing is said of it', async (t) => {
  const world = withStartup(t, false);
  world.set({ startup: true });
  await world.rest();
  const { settings, ui } = world.store.get();
  assert.deepEqual([world.saved, settings.startup, ui.refused], [[{ startup: true }], true, null]);
});

test('where the window left it as it was the switch goes back, either way, and the page knows why', async (t) => {
  for (const startup of [false, true]) {
    const world = withStartup(t, startup, 'denied');
    world.set({ startup: !startup, volume: 20 });
    await world.rest();
    const { settings, ui } = world.store.get();
    assert.deepEqual([world.asked, settings.startup, settings.volume], [!startup, startup, 20], 'what else was changed is kept');
    assert.deepEqual(ui.refused, { stays: startup, why: 'denied' });
    await world.rest();
    assert.equal(world.saved.length, 1, 'and it is not asked again by itself');
    t.mock.timers.reset();
  }
});

test('a save that failed altogether is a reason too, but only where starting at login was part of it', async (t) => {
  const world = withStartup(t, false);
  world.refuse = true;
  world.set({ volume: 20 });
  await world.rest();
  assert.equal(world.store.get().ui.refused, null);
  world.set({ startup: true });
  await world.rest();
  const { settings, ui } = world.store.get();
  assert.deepEqual([settings.startup, ui.refused], [false, { stays: false, why: 'failed' }]);
});

test('once it can be done after all the reason is gone, and another setting does not take it away', async (t) => {
  const world = withStartup(t, false, 'denied');
  world.set({ startup: true });
  await world.rest();
  world.set({ volume: 20 });
  await world.rest();
  assert.deepEqual(world.store.get().ui.refused, { stays: false, why: 'denied' });
  const { refused } = world.store.get().ui;
  world.receive(at(9, { startup: false }));
  assert.equal(world.store.get().ui.refused, refused, 'nor does a snapshot that comes meanwhile');
  world.host.save = async (made) => ({ ...at(10, { startup: made.startup }).settings });
  world.set({ startup: true });
  await world.rest();
  assert.deepEqual([world.store.get().settings.startup, world.store.get().ui.refused], [true, null]);
});

test('settings that come with a later snapshot are not sent back, and can be changed from then on', async (t) => {
  const world = panel(t, {}, false);
  world.set({ volume: 10 });
  await world.rest();
  world.receive(raw);
  await world.rest();
  assert.deepEqual([world.saved, world.store.get().settings.volume], [[], 55]);
  world.set({ volume: 20 });
  await world.rest();
  assert.deepEqual(world.saved, [{ volume: 20 }]);
});

test('a reply read on the page is told to the window, and an older snapshot does not bring it back', async (t) => {
  const world = panel(t, raw, true);
  world.store.set((state) => ({ ...state, replies: state.replies.map((reply) => ({ ...reply, unread: false })) }));
  world.receive(raw);
  await world.told();
  assert.deepEqual([world.read, world.store.get().replies[0].unread], [['c:1'], false]);
});

test('what another panel changed is shown with the next snapshot, and is not sent back', async (t) => {
  const world = panel(t, raw, true);
  world.receive(at(2, { language: 'en', hidden: { claude: false, ag: true } }));
  const { settings } = world.store.get();
  assert.deepEqual([settings.language, settings.hidden.ag, settings.volume], ['en', true, 55]);
  await world.rest();
  assert.deepEqual(world.saved, []);
});

test('a snapshot made before a save does not put the old value back when it arrives after the answer', async (t) => {
  const world = panel(t, raw, true);
  world.set({ volume: 20, hidden: { claude: false, ag: true } });
  await world.rest();
  world.receive(at(1));
  const { settings } = world.store.get();
  assert.deepEqual([settings.volume, settings.hidden.ag], [20, true]);
  await world.rest();
  assert.equal(world.saved.length, 1);
  world.receive(at(3, { volume: 70 }));
  assert.equal(world.store.get().settings.volume, 70, 'a later one is taken');
});

test('a setting being changed stays as it is on the page while a snapshot brings the others, and is then sent', async (t) => {
  const world = panel(t, raw, true, at(2, { language: 'en' }).settings);
  world.set({ volume: 20 });
  world.receive(at(2, { language: 'en' }));
  assert.deepEqual([world.store.get().settings.volume, world.store.get().settings.language], [20, 'en']);
  await world.rest();
  assert.deepEqual(world.saved, [{ volume: 20 }]);
  assert.equal(world.store.get().settings.language, 'en');
});

test('a snapshot that arrives while a save is on its way waits for the answer: an older one is dropped', async (t) => {
  const world = panel(t, raw, true);
  world.meanwhile = () => {
    world.receive(at(1));
    assert.equal(world.store.get().settings.volume, 20);
  };
  world.set({ volume: 20 });
  await world.rest();
  await world.rest();
  assert.deepEqual([world.store.get().settings.volume, world.saved], [20, [{ volume: 20 }]]);
});

test('a later one is taken after the answer, and an older one behind it does not push it out', async (t) => {
  const world = panel(t, raw, true);
  world.meanwhile = () => {
    world.receive(at(3, { volume: 20, hidden: { claude: false, ag: true } }));
    world.receive(at(1));
  };
  world.set({ volume: 20 });
  await world.rest();
  await world.rest();
  const { settings } = world.store.get();
  assert.deepEqual([settings.volume, settings.hidden.ag, world.saved], [20, true, [{ volume: 20 }]]);
});

test('a save that failed goes back on the page to what a snapshot brought meanwhile', async (t) => {
  const world = panel(t, raw, true);
  world.refuse = true;
  world.meanwhile = () => world.receive(at(2, { volume: 70 }));
  world.set({ volume: 20 });
  await world.rest();
  await world.rest();
  assert.deepEqual([world.store.get().settings.volume, world.saved], [70, [{ volume: 20 }]]);
});

test('a change made while a save is on its way outlasts the snapshot that waited for the answer', async (t) => {
  const world = panel(t, raw, true);
  world.meanwhile = () => {
    world.meanwhile = () => {};
    world.set({ motion: 'rich' });
    world.receive(at(3, { volume: 20, language: 'en' }));
    world.file = at(3, { volume: 20, language: 'en' }).settings;
  };
  world.set({ volume: 20 });
  await world.rest();
  await world.rest();
  const { settings } = world.store.get();
  assert.deepEqual([settings.volume, settings.motion, settings.language], [20, 'rich', 'en']);
  assert.deepEqual(world.saved, [{ volume: 20 }, { motion: 'rich' }]);
});

test('an app another panel disconnected does not stay the chosen one', (t) => {
  const world = panel(t, raw, true);
  world.store.set((state) => ({ ...state, ui: { ...state.ui, app: 'ag' } }));
  world.receive(at(2, { hidden: { claude: false, ag: true } }));
  assert.equal(world.store.get().ui.app, 'all');
});

test('nor does one whose disconnection comes with the answer to a save', async (t) => {
  const world = panel(t, raw, true, at(2, { hidden: { claude: false, ag: true } }).settings);
  world.store.set((state) => ({ ...state, ui: { ...state.ui, app: 'ag' } }));
  world.set({ language: 'en' });
  await world.rest();
  const { settings, ui } = world.store.get();
  assert.deepEqual([settings.hidden.ag, settings.language, ui.app], [true, 'en', 'all']);
});

test('a snapshot without settings leaves the ones on the page', (t) => {
  const world = panel(t, at(0), true);
  world.receive({ ...raw, settings: undefined });
  assert.equal(world.store.get().settings.language, 'de');
});

/** A snapshot of two replies: a newer one, and an older one the window hands over only while it is unread. */
const older = (...ids) => ({ ...raw, replies: [{ id: 'c:new', app: 'claude', at: 9, unread: false }, { id: 'c:old', app: 'claude', at: 1, unread: true, body: 'said long ago' }].filter((reply) => ids.includes(reply.id)) });

test('an older reply that was opened stays on the page while it is open, though the window no longer hands it', async (t) => {
  // Beyond the newest ones a reply is handed only while unread, and opening it reads it.
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  await world.told();
  assert.deepEqual(world.read, ['c:old']);
  world.receive(older('c:new'));
  world.receive(older('c:new'));
  const { replies, ui } = world.store.get();
  assert.deepEqual(replies.map((reply) => [reply.id, reply.unread, reply.body]), [['c:new', false, ''], ['c:old', false, 'said long ago']]);
  assert.equal(ui.openReply, 'c:old');
});

test('shut, it leaves the page: the window keeps the way to its conversation no longer', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.receive(older('c:new'));
  world.store.set((state) => toggleReply(state, 'c:old'));
  assert.deepEqual(world.store.get().replies.map((reply) => reply.id), ['c:new']);
  await world.told();
  assert.deepEqual(world.read, ['c:old'], 'and nothing more is told to the window as read');
});

test('so it does when another reply is opened in its place', (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.receive(older('c:new'));
  world.store.set((state) => toggleReply(state, 'c:new'));
  assert.deepEqual(world.store.get().replies.map((reply) => reply.id), ['c:new']);
});

test('a reply the window still hands is not let go of when it is shut', (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.receive(older('c:new'));
  world.receive(older('c:new', 'c:old'));
  world.store.set((state) => toggleReply(state, 'c:old'));
  assert.deepEqual(world.store.get().replies.map((reply) => reply.id), ['c:new', 'c:old']);
});

test('the window is told which reply is open, and when none is: it keeps the way to that one', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.receive(older('c:new'));
  world.store.set((state) => toggleReply(state, 'c:new'));
  world.store.set((state) => toggleReply(state, 'c:new'));
  world.set({ volume: 30 });
  await world.told();
  assert.deepEqual(world.reading, ['c:old', 'c:new', null]);
});

test('an open reply whose app was disconnected meanwhile goes with its app', (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.receive({ ...older(), settings: at(2, { hidden: { claude: true, ag: false } }).settings });
  assert.deepEqual(world.store.get().replies, []);
});

test('with 51 and with 105 replies: an old unread one is opened, a new one arrives, it is still being read, and it is shut', async (t) => {
  for (const count of [51, 105]) {
    // One conversation; only its oldest reply is unread. The window hands the newest fifty and what is unread.
    const all = Array.from({ length: count }, (_, at) => ({ id: `c:${at}`, app: 'claude', thread: 'one', at: 1000 - at, unread: at === count - 1, body: `reply ${at}`, full: `all of reply ${at}` }));
    const handed = (replies) => ({ ...raw, replies: [...replies.slice(0, 50), ...replies.slice(50).filter((reply) => reply.unread)] });
    const oldest = `c:${count - 1}`;
    const world = panel(t, handed(all), true);
    assert.equal(world.store.get().replies.length, 51, `${count}: the newest fifty and the unread one`);
    world.store.set((state) => toggleReply(state, oldest));
    await world.told();
    assert.deepEqual(world.read, [oldest]);
    const fresh = { id: 'c:fresh', app: 'claude', thread: 'other', at: 2000, unread: true, body: 'new' };
    const later = [fresh, ...all.map((reply) => ({ ...reply, unread: false }))];
    world.receive(handed(later));
    const { replies, ui } = world.store.get();
    const open = replies.find((reply) => reply.id === oldest);
    assert.deepEqual([ui.openReply, open?.full, open?.unread], [oldest, `all of reply ${count - 1}`, false], `${count}: still open, with all it said`);
    assert.deepEqual(replies.filter((reply) => reply.unread).map((reply) => reply.id), ['c:fresh'], `${count}: only the new one is unread`);
    assert.equal(replies.length, 51, `${count}: the newest fifty and the open one`);
    world.store.set((state) => toggleReply(state, oldest));
    assert.equal(world.store.get().replies.some((reply) => reply.id === oldest), false, `${count}: shut, it has left`);
    await world.told();
    assert.deepEqual(world.reading, [oldest, null], `${count}: the window was told both`);
    t.mock.timers.reset();
  }
});

test('one press reads a whole backlog: the open reply is named to the window apart from the 49 read with it', async (t) => {
  // Conversation A has 50 old unread replies, B has newer read ones. The window hands the newest fifty and what is unread.
  const a = Array.from({ length: 50 }, (_, at) => ({ id: `a:${at}`, app: 'claude', thread: 'A', at: 1000 - at, unread: true, body: `A ${at}` }));
  const b = Array.from({ length: 50 }, (_, at) => ({ id: `b:${at}`, app: 'claude', thread: 'B', at: 5000 - at, unread: false, body: `B ${at}` }));
  const world = panel(t, { ...raw, replies: [...b, ...a] }, true);
  world.store.set((state) => toggleReply(state, 'a:0'));
  await world.told();
  assert.deepEqual(world.reading, ['a:0']);
  await world.told();
  assert.equal(world.read.length, 50, 'all of A is read with it');
  const fresh = { id: 'c:fresh', app: 'claude', thread: 'other', at: 9000, unread: true, body: 'new' };
  world.receive({ ...raw, replies: [fresh, ...b.slice(0, 49)] });
  const { replies, ui } = world.store.get();
  assert.deepEqual([ui.openReply, replies.find((reply) => reply.id === 'a:0')?.body], ['a:0', 'A 0'], 'still open, still there');
  assert.equal(replies.some((reply) => reply.id === 'a:1'), false, 'the others read with it have left');
  await world.told();
  assert.deepEqual(world.reading, ['a:0'], 'and the window was not told anything else is open');
});

test('what was read with the open reply is told to the window only once the window has taken note of the open one', async (t) => {
  // The window carries out each request on a thread of its own: sent together they could arrive in any order.
  const world = panel(t, older('c:new', 'c:old'), true);
  const heard = [];
  let noted;
  world.host.reading = (id) => { heard.push(`reading ${id}`); return new Promise((resolve) => { noted = resolve; }); };
  world.host.read = (id) => { heard.push(`read ${id}`); };
  world.store.set((state) => toggleReply(state, 'c:old'));
  await world.told();
  assert.deepEqual(heard, ['reading c:old']);
  noted(true);
  await world.told();
  assert.deepEqual(heard, ['reading c:old', 'read c:old']);
});

test('which reply is open is told in the order it happened, each telling after the one before has arrived', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  const heard = [];
  const arrive = [];
  world.host.reading = (id) => { heard.push(id); return new Promise((resolve) => { arrive.push(resolve); }); };
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.store.set((state) => toggleReply(state, 'c:new'));
  await world.told();
  assert.deepEqual(heard, ['c:old'], 'the second waits for the first');
  arrive.shift()(true);
  await world.told();
  assert.deepEqual(heard, ['c:old', 'c:new']);
});

test('a telling the window failed at does not hold up the ones after it', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  const heard = [];
  t.mock.method(console, 'error', () => {});
  world.host.reading = (id) => { heard.push(id); if (id === 'c:old') throw new Error('made up'); };
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.store.set((state) => toggleReply(state, 'c:new'));
  await world.told();
  assert.deepEqual([heard, world.read], [['c:old', 'c:new'], ['c:old']]);
});

test('an open reply whose app is disconnected is open no longer, and the window is told so', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.receive({ ...older(), settings: at(2, { hidden: { claude: true, ag: false } }).settings });
  await world.told();
  assert.deepEqual([world.store.get().ui.openReply, world.reading], [null, ['c:old', null]]);
  // Connected again, the reply comes back shut: nothing is open that the window was not told of.
  world.receive({ ...older('c:new', 'c:old'), settings: at(3).settings });
  await world.told();
  assert.deepEqual([world.store.get().ui.openReply, world.reading], [null, ['c:old', null]]);
});

test('so is one whose app is hidden on this page', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.store.set((state) => setHidden(state, 'claude', true));
  await world.told();
  assert.deepEqual([world.store.get().ui.openReply, world.reading], [null, ['c:old', null]]);
});

test('hiding another app leaves the open reply open', async (t) => {
  const world = panel(t, older('c:new', 'c:old'), true);
  world.store.set((state) => toggleReply(state, 'c:old'));
  world.store.set((state) => setHidden(state, 'ag', true));
  await world.told();
  assert.deepEqual([world.store.get().ui.openReply, world.reading], ['c:old', ['c:old']]);
});
