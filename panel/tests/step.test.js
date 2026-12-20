import assert from 'node:assert/strict';
import { test } from 'node:test';

import { adopt } from '../scripts/data/adopt.js';
import { applied } from '../scripts/data/keeping.js';
import { inStep } from '../scripts/data/step.js';
import { createStore, withSettings } from '../scripts/store.js';

const raw = {
  apps: [{ id: 'claude', name: 'Claude Code' }, { id: 'ag', name: 'Antigravity' }],
  replies: [{ id: 'c:1', app: 'claude', at: 1, unread: true }],
  settings: { language: 'de', motion: 'calm', startup: null, sync: true, wake: true, sound: true, volume: 55, tones: {}, hidden: { claude: false, ag: false } },
};

/** A panel's page whose window keeps `file`, with the clock held by the test. */
function panel(t, first, whole, file = raw.settings) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const world = { saved: [], read: [], file };
  const host = {
    read: (id) => world.read.push(id),
    save: async (made) => {
      world.saved.push(made);
      world.file = applied(world.file, made);
      return world.file;
    },
  };
  const store = createStore(adopt(first));
  const receive = inStep(store, host, whole);
  const rest = async () => {
    t.mock.timers.tick(250);
    await new Promise(setImmediate);
  };
  return Object.assign(world, { store, receive, rest, set: (fields) => store.set((state) => withSettings(state, fields)) });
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

test('a reply read on the page is told to the window, and an older snapshot does not bring it back', (t) => {
  const world = panel(t, raw, true);
  world.store.set((state) => ({ ...state, replies: state.replies.map((reply) => ({ ...reply, unread: false })) }));
  world.receive(raw);
  assert.deepEqual([world.read, world.store.get().replies[0].unread], [['c:1'], false]);
});
