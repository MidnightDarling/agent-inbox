import assert from 'node:assert/strict';
import { test } from 'node:test';

import { firstState, pendingReads } from '../scripts/data/source.js';

const real = { apps: [{ id: 'claude', name: 'Claude Code' }], replies: [], settings: { hidden: { claude: false } } };
const made = { made: 'up' };
const ask = (overrides) => firstState({ hosted: true, mock: false, ready: async () => true, snapshot: async () => real, madeUp: () => made, ...overrides });

test('in a plain browser, or when asked for it, the panel shows made-up data', async () => {
  assert.deepEqual(await ask({ hosted: false }), { state: made, live: false, whole: true });
  assert.deepEqual(await ask({ mock: true }), { state: made, live: false, whole: true });
});

test('inside its window the panel shows what the window hands over', async () => {
  const first = await ask({});
  assert.equal(first.live, true);
  assert.equal(first.whole, true);
  assert.deepEqual(first.state.apps, real.apps);
});

test('inside its window a snapshot that fails never turns into made-up data', async () => {
  for (const snapshot of [async () => null, async () => false, async () => undefined, async () => { throw new Error('locked'); }]) {
    const first = await ask({ snapshot });
    assert.equal(first.live, true);
    assert.equal(first.whole, false, 'the first snapshot that does arrive is taken over whole');
    assert.deepEqual([first.state.apps, first.state.replies], [[], []]);
  }
});

test('a window whose requests never become available gives an empty panel, not an invisible one', async () => {
  const first = await ask({ ready: async () => false });
  assert.deepEqual([first.live, first.whole, first.state.apps], [true, false, []]);
});

test('a reply read on the page stays read until the window says so too', () => {
  const pending = pendingReads();
  pending.add('a');
  const stale = [{ id: 'a', unread: true }, { id: 'b', unread: true }];
  assert.deepEqual(pending.over(stale), [{ id: 'a', unread: false }, { id: 'b', unread: true }]);
  assert.deepEqual(pending.over([{ id: 'a', unread: false }]), [{ id: 'a', unread: false }]);
  assert.deepEqual(pending.over(stale), stale, 'once confirmed, the window is believed again');
});
