import assert from 'node:assert/strict';
import { afterEach, beforeEach, mock, test } from 'node:test';

import { HINT, HINT_REST, hintDrum, showDrum } from '../scripts/drum-hint.js';

/** A drum that only remembers its classes. */
function drum(...classes) {
  const held = new Set(classes);
  return {
    held,
    classList: {
      add: (...names) => names.forEach((name) => held.add(name)),
      remove: (...names) => names.forEach((name) => held.delete(name)),
      toggle: (name, on) => (on ? held.add(name) : held.delete(name)),
    },
  };
}

// The module remembers when the drum was last open, so each test starts well after the one before.
let now = 0;
let reduce = false;

beforeEach(() => {
  now += 10 * HINT_REST;
  reduce = false;
  globalThis.matchMedia = () => ({ matches: reduce });
  mock.timers.enable({ apis: ['setTimeout'] });
});

afterEach(() => {
  // Let a drum that is still open close, so no timer of one test is left for the next.
  mock.timers.tick(HINT);
  mock.timers.reset();
  delete globalThis.matchMedia;
});

test('the drum opens, and is one line again a few seconds later', () => {
  const subject = drum();
  assert.equal(showDrum(subject, false, now), true);
  assert.deepEqual([...subject.held], ['shown']);
  mock.timers.tick(HINT - 1);
  assert.deepEqual([...subject.held], ['shown']);
  mock.timers.tick(1);
  assert.deepEqual([...subject.held], []);
});

test('the pointer arriving gives the drum a turn, and it goes back to one line', () => {
  const subject = drum();
  assert.equal(hintDrum(subject, now), true);
  assert.deepEqual([...subject.held].sort(), ['hint', 'shown']);
  mock.timers.tick(HINT);
  assert.deepEqual([...subject.held], []);
});

test('after the drum was open, on arrival or when the panel appeared, it keeps quiet for a while', () => {
  const subject = drum();
  showDrum(subject, false, now);
  mock.timers.tick(HINT);
  assert.equal(hintDrum(subject, now + HINT_REST - 1), false);
  assert.deepEqual([...subject.held], []);
  assert.equal(hintDrum(subject, now + HINT_REST), true);
  assert.equal(hintDrum(subject, now + HINT_REST + 500), false);
});

test('a turn lets go of the roll into place, so that roll cannot start over when the turn ends', () => {
  const subject = drum('settle');
  hintDrum(subject, now);
  assert.equal(subject.held.has('settle'), false);
  mock.timers.tick(HINT);
  assert.deepEqual([...subject.held], []);
});

test('where motion is to be reduced the drum neither opens nor turns', () => {
  reduce = true;
  const subject = drum();
  assert.equal(showDrum(subject, false, now), false);
  assert.equal(hintDrum(subject, now), false);
  assert.deepEqual([...subject.held], []);
});
