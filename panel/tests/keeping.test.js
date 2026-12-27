import assert from 'node:assert/strict';
import { test } from 'node:test';

import { applied, changes, settingsKeeper } from '../scripts/data/keeping.js';

const given = { language: 'de', motion: 'calm', recent: '7d', startup: null, sync: true, hideRead: false, keepAsked: true, wake: true, perch: true, updates: true, sound: true, volume: 55,
  tones: { claude: 'strings', ag: 'water' }, hidden: { claude: false, ag: false } };

/** A page showing `given`, and a window that keeps `file`, which another panel may change meanwhile. */
function page(file = given) {
  const world = { shown: given, file, sent: [], refuse: false, meanwhile: () => {} };
  const keeper = settingsKeeper({
    save: async (made) => {
      world.sent.push(made);
      world.meanwhile();
      if (world.refuse) return false;
      world.file = applied(world.file, made);
      return world.file;
    },
    current: () => world.shown,
    show: (settings) => { world.shown = settings; },
  });
  keeper.given(given);
  return Object.assign(world, { keep: keeper.keep, change: (fields) => { world.shown = { ...world.shown, ...fields }; } });
}

test('only what differs is named', () => {
  assert.deepEqual(changes(given, given), {});
  assert.deepEqual(changes(given, { ...given, volume: 20, hidden: { claude: false, ag: true } }), { volume: 20, hidden: { ag: true } });
  assert.deepEqual(changes(given, { ...given, tones: { claude: 'wood', ag: 'water' } }), { tones: { claude: 'wood' } });
});

test('the figure on top sent away is named as a change and sent to be kept', async () => {
  assert.deepEqual(changes(given, { ...given, perch: false }), { perch: false });
  assert.deepEqual(changes(given, { ...given, updates: false }), { updates: false });
  assert.deepEqual(changes(given, { ...given, recent: 'all' }), { recent: 'all' });
  assert.deepEqual(changes(given, { ...given, hideRead: true }), { hideRead: true });
  assert.deepEqual(changes(given, { ...given, keepAsked: false }), { keepAsked: false });
  assert.deepEqual(changes(given, { ...given, clear: 8 }), { clear: 8 }, 'how far the panel is seen through');
  const world = page();
  world.change({ perch: false });
  await world.keep();
  assert.deepEqual(world.sent, [{ perch: false }]);
  assert.equal(world.file.perch, false);
});

test('a sound the page no longer names is taken back, and so are all of them when the sounds are reset', () => {
  assert.deepEqual(changes(given, { ...given, tones: {} }), { tones: { claude: null, ag: null } });
  assert.deepEqual(applied(given, { tones: { claude: null } }).tones, { ag: 'water' });
});

test('changes put onto the settings they were made from give the settings they were made to', () => {
  const after = { ...given, language: 'en', tones: { ag: 'wood' }, hidden: { claude: true, ag: false, gpt: false } };
  const before = structuredClone(given);
  assert.deepEqual(applied(given, changes(given, after)), after);
  assert.deepEqual(given, before, 'nothing is changed in place');
});

test('an old page does not send back an app that another panel disconnected, and then shows it disconnected', async () => {
  const world = page({ ...given, hidden: { claude: false, ag: true }, language: 'en' });
  world.change({ volume: 20 });
  await world.keep();
  assert.deepEqual(world.sent, [{ volume: 20 }]);
  assert.deepEqual([world.shown.hidden.ag, world.shown.language, world.shown.volume], [true, 'en', 20]);
  await world.keep();
  assert.equal(world.sent.length, 1, 'what the window answered is not sent back to it');
});

test('what could not be kept is taken back on the page, and is not sent again by the way', async () => {
  const world = page();
  world.refuse = true;
  world.change({ hidden: { claude: false, ag: true } });
  await world.keep();
  assert.equal(world.shown.hidden.ag, false, 'an app that could not be disconnected is shown connected');
  world.refuse = false;
  world.change({ volume: 20 });
  await world.keep();
  assert.deepEqual(world.sent[1], { volume: 20 });
  world.change({ hidden: { claude: false, ag: true } });
  await world.keep();
  assert.deepEqual(world.sent[2], { hidden: { ag: true } }, 'pressed again, it is sent again');
});

test('a change made while the last one is being kept stays on the page and is sent after it', async () => {
  const world = page();
  let later = null;
  world.meanwhile = () => {
    world.meanwhile = () => {};
    world.change({ volume: 30 });
    later = world.keep();
    assert.equal(world.sent.length, 1, 'one request at a time');
  };
  world.change({ volume: 20 });
  await world.keep();
  await later;
  assert.deepEqual(world.sent, [{ volume: 20 }, { volume: 30 }]);
  assert.equal(world.shown.volume, 30);
  assert.equal(world.file.volume, 30);
});

test('nothing is sent before the window has given the settings', async () => {
  const sent = [];
  const keeper = settingsKeeper({ save: async (made) => sent.push(made), current: () => given, show: () => {} });
  await keeper.keep();
  assert.deepEqual(sent, []);
});

test('after each save the keeper says what was sent and whether it was kept, once the page shows what is true', async () => {
  const world = { shown: given, file: given, refuse: true, came: [] };
  const keeper = settingsKeeper({
    save: async (made) => (world.refuse ? false : (world.file = applied(world.file, made))),
    current: () => world.shown,
    show: (settings) => { world.shown = settings; },
    after: (made, kept) => world.came.push([made, kept, world.shown.volume]),
  });
  keeper.given(given);
  world.shown = { ...given, volume: 20 };
  await keeper.keep();
  assert.deepEqual(world.came, [[{ volume: 20 }, false, 55]], 'not kept, and by then the page has taken it back');
  world.refuse = false;
  world.shown = { ...given, volume: 30 };
  await keeper.keep();
  assert.deepEqual(world.came.slice(1), [[{ volume: 30 }, true, 30]]);
  await keeper.keep();
  assert.equal(world.came.length, 2, 'where nothing was changed nothing is said');
});
