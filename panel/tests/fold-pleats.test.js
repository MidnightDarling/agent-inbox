// The lines of the panel's body as pleats: seen from the front none ever comes apart from the next, however far they are folded.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { facesUp, openness, pleated } from '../scripts/fold-pleats.js';
import { bellows, midway } from '../scripts/physics.js';

/** Lines of several heights with room above the first, between two of them and under the last. */
const body = { body: 320, lines: [[10, 32], [42, 30], [80, 30], [110, 54], [164, 120]].map(([top, height]) => ({ top, height, bare: true })) };
const FOLD = bellows({ from: 0, speed: 0 }, true).frames;
const REST = Array.from({ length: 20 }, () => 0);
const OPEN = [...bellows({ from: 1, speed: 0 }, false).frames, ...REST];

/** The numbers a line has at a frame, or null outside its turn. */
const looksAt = (turn, frame) => turn?.looks[frame - turn.from] ?? null;

/** Where the two edges of a line are seen at a frame: as the styles draw it from its numbers, or in its place where it has none. */
function edges(line, look) {
  const top = line.top + Number(look?.['--off'] ?? 0);
  return [top, top + line.height * Number(look?.['--flat'] ?? 1)];
}

/** Go through a fold frame by frame: whatever is seen of a line has to lie where the bellows puts it. `slack` is how far off it may be, in px. */
function follow(course, folding, slack, name = 'the way') {
  const { high, turns } = pleated(body, course, folding);
  const count = body.lines.length + 1;
  course.forEach((shut, frame) => {
    let top = body.lines[0].top * openness(0, count, shut);
    body.lines.forEach((line, index) => {
      const flat = openness(index, count, shut);
      const [above, below] = edges(line, looksAt(turns[index], frame));
      const off = Math.max(Math.abs(above - top), Math.abs(below - top - line.height * flat));
      if (above < high[frame] - slack) assert.ok(off <= slack, `${name}, frame ${frame}: line ${index} lies ${off.toFixed(1)} px off`);
      top += ((body.lines[index + 1]?.top ?? line.top + line.height) - line.top) * flat;
    });
  });
}

test('while the panel folds, every line that is seen lies where the bellows puts it, each right under the one above', () => {
  follow(FOLD, true, 0.03);
});

test('while it opens too, but for the few px by which a line gives once it lies flat', () => {
  follow(OPEN, false, 2.7);
});

test('turned round at any moment, either way, no line is left behind', () => {
  // An opening that is turned back first goes on for a moment: a line may lie flat by then, and has to fold all the same.
  for (let time = 0.03; time < 0.6; time += 0.03) {
    follow(bellows(midway(OPEN, time), true).frames, true, 0.03, `opening, turned back after ${time.toFixed(2)} s`);
    follow([...bellows(midway(FOLD, time), false).frames, ...REST], false, 2.7, `folding, turned back after ${time.toFixed(2)} s`);
  }
});

test('a line is given numbers only for its turn, and outside it lies in its place or out of sight', () => {
  for (const [course, folding] of [[FOLD, true], [OPEN, false]]) {
    const { high, turns } = pleated(body, course, folding);
    turns.forEach(({ from, looks, fades }, index) => {
      assert.ok(looks.length < course.length, `line ${index} has its numbers for the whole fold`);
      assert.equal(fades.length, looks.length);
      const [first, last] = [looks[0], looks[looks.length - 1]].map((look) => Number(look['--flat']));
      assert.deepEqual([first, last], folding ? [1, 0] : [0, 1]);
      const flat = folding ? looks[0] : looks[looks.length - 1];
      assert.ok(Math.abs(Number(flat['--off'])) < 0.1, `line ${index} jumps by ${flat['--off']} px`);
      // Folded away, it lies in its place again, and there the body's lower edge has to cover it.
      const away = folding ? high.slice(from + looks.length) : high.slice(0, from);
      assert.ok(away.every((height) => height <= body.lines[index].top), `line ${index} shows although it is folded away`);
    });
  }
});

test('let down, a line gives a little once it lies flat and then rests; folded away, it is done with', () => {
  const offs = ({ looks }, flat) => looks.filter((look) => Number(look['--flat']) === flat).map((look) => Math.abs(Number(look['--off'])));
  for (const turn of pleated(body, OPEN, false).turns) {
    const given = offs(turn, 1);
    assert.ok(Math.max(...given) > 1 && Math.max(...given) < 2.6, given.join(' '));
    assert.ok(given[given.length - 1] < 0.1);
  }
  for (const turn of pleated(body, FOLD, true).turns) assert.equal(offs(turn, 0).length, 1);
});

test('the body is as high as what lies in it: all of it open, nothing folded', () => {
  assert.deepEqual([0, 1].map((shut) => pleated(body, [shut], true).high[0]), [320, 0]);
  const { high } = pleated(body, FOLD, true);
  assert.ok(high.every((height, frame) => frame === 0 || height <= high[frame - 1]), 'it only gets lower');
});

test('the lowest line folds first, and the wave runs up', () => {
  const count = 8;
  const flat = Array.from({ length: count }, (_, index) => openness(index, count, 0.5));
  assert.ok(flat.every((part, index) => index === 0 || part <= flat[index - 1]), flat.join(' '));
  assert.ok(flat[0] > 0.9 && flat[count - 1] < 0.1);
  for (let index = 0; index < count; index += 1) assert.deepEqual([openness(index, count, 0), openness(index, count, 1)], [1, 0]);
});

test('let down too far, the body shows a little room under its last line and stretches none of them', () => {
  const { high, turns } = pleated(body, [-0.03], false);
  assert.ok(high[0] > 320 && high[0] < 330, `${high[0]}`);
  assert.deepEqual(turns, body.lines.map(() => null));
});

test('a line that faces up catches light, its neighbour is in the shade, and one with a ground of its own keeps it', () => {
  const lines = body.lines.map((line, index) => ({ ...line, bare: index !== 2 }));
  const { turns } = pleated({ ...body, lines }, FOLD, true);
  const most = turns.map(({ looks }) => Math.max(...looks.map((look) => Number(look['--sheet']))));
  assert.deepEqual(most.map((sheet) => sheet > 0), [true, true, false, true, true]);
  assert.ok(facesUp(1) && !facesUp(0));
  assert.ok(most[1] < most[0], 'light is laid on more thinly than shade');
  assert.ok(turns.every(({ looks }) => Number(looks[0]['--sheet']) === 0), 'flat, a line has neither');
});

test('a line fades as it turns away, and is as bright as ever once it lies flat', () => {
  const { turns } = pleated(body, OPEN, false);
  for (const { fades } of turns) {
    const dim = fades.map((look) => Number(look['--dim']));
    assert.ok(dim[0] > 0.5);
    assert.equal(dim[dim.length - 1], 0);
  }
});

test('a body without lines folds as one', () => {
  const { turns, high } = pleated({ body: 120, lines: [] }, [0, 0.5, 1], true);
  assert.deepEqual(turns, []);
  assert.deepEqual([high[0], high[2]], [120, 0]);
  assert.ok(high[1] > 0 && high[1] < 120);
});

test('every number a line is moved by is known to the styles as one, and used there', () => {
  // A number the styles do not register does not move at all in some web engines, and jumps in others.
  const styles = readFileSync(new URL('../styles/fold-move.css', import.meta.url), 'utf8');
  const [{ looks, fades }] = pleated(body, FOLD, true).turns;
  for (const name of [...Object.keys(looks[0]), ...Object.keys(fades[0]), '--worn']) {
    assert.match(styles, new RegExp(`@property ${name} \\{\\s+syntax: '<number>';`), name);
    assert.ok(styles.includes(`var(${name}`), `${name} is not used`);
  }
});
