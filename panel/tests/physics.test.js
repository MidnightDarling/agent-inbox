// The springs behind the panel's motion: where things start, where they come to rest, and that they can be turned round.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { FRAME, at, bellows, last, midway, sprung, swinging, towed } from '../scripts/physics.js';

const near = (value, wanted, by, message) => assert.ok(Math.abs(value - wanted) <= by, `${message ?? 'value'}: ${value}, not ${wanted}`);
const largest = (frames) => Math.max(...frames.map(Math.abs));

test('something on a spring starts where it is and ends exactly where it belongs', () => {
  for (const [from, to] of [[0, 1], [392, 254], [-40, 0], [5, 5]]) {
    const frames = sprung({ from, to, pull: 150, drag: 22.5 });
    assert.equal(frames[0], from);
    assert.equal(last(frames), to);
    assert.ok(frames.length * FRAME < 1.5, `${from} to ${to} takes ${frames.length * FRAME} s`);
  }
});

test('a stiff drag arrives without swinging, a weak one goes too far first', () => {
  assert.ok(Math.max(...sprung({ pull: 260, drag: 33 })) <= 1.0001);
  assert.ok(Math.max(...sprung({ pull: 260, drag: 15 })) > 1.05);
});

test('what is held first does not move until it is let go', () => {
  const frames = sprung({ from: 10, to: 20, pull: 150, drag: 20, wait: 0.1 });
  assert.ok(frames.slice(0, 6).every((place) => place === 10));
  assert.ok(frames[10] > 10);
});

test('what hangs on something lags behind it, swings past it when it stops, and comes to rest at its side', () => {
  const led = [0, 20, 40, 60, 80, 100];
  const frames = towed(led, [9], { from: 9, pull: 640, drag: 19 });
  assert.ok(at(frames, 4) < at(led, 4) + 9, 'it lags');
  assert.ok(Math.max(...frames) > 115, 'it swings past');
  assert.equal(last(frames), 109);
});

test('a swing begins and ends at rest, and dies away', () => {
  const frames = swinging({ knock: 4, beats: 4, fade: 0.1, wait: 0.2 });
  assert.ok(frames.slice(0, 12).every((by) => by === 0));
  assert.ok(largest(frames.slice(12, 24)) > 2 * largest(frames.slice(30)));
  assert.equal(last(frames), 0);
});

test('the bellows lands when it is folded, and goes a little too far when it is let down', () => {
  const folded = bellows({ from: 0, speed: 0 }, true);
  assert.equal(last(folded.frames), 1);
  assert.ok(folded.frames.every((shut, frame) => frame === 0 || shut >= folded.frames[frame - 1]), 'it is drawn in all the way');
  assert.ok(folded.landing > 1, 'and still has speed when it lands');
  near(folded.frames.length * FRAME, 0.5, 0.08, 'seconds to fold');
  const opened = bellows({ from: 1, speed: 0 }, false);
  assert.equal(opened.frames[0], 1);
  assert.equal(last(opened.frames), 0);
  const least = Math.min(...opened.frames);
  assert.ok(least < -0.005 && least > -0.08, `too far by ${least}`);
});

test('turned round on its way, something goes on from where it is and at the speed it has', () => {
  const out = sprung({ from: 0, to: 100, pull: 150, drag: 20 });
  const now = midway(out, 0.105);
  assert.ok(now.from > out[6] && now.from < out[7]);
  const back = sprung({ from: 100, to: 0, ...now, pull: 150, drag: 20 });
  assert.equal(back[0], now.from);
  assert.ok(back[1] - back[0] > (now.speed * FRAME) / 2, 'it does not stop dead');
});

test('a bellows that is turned round keeps its speed for a while', () => {
  const second = (speed) => bellows({ from: 0.5, speed }, true).frames[1];
  assert.ok(second(-3) < 0.5 && second(0) > 0.5, 'let down as it was, it is still going down');
});

test('a run that has ended stands still where it ended', () => {
  const frames = sprung({ from: 0, to: 7, pull: 150, drag: 20 });
  assert.deepEqual(midway(frames, 60), { from: 7, speed: 0 });
  assert.equal(at(frames, 9999), 7);
  assert.deepEqual(midway([3], 1), { from: 3, speed: 0 });
});
