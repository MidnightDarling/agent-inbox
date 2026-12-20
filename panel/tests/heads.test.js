import assert from 'node:assert/strict';
import { test } from 'node:test';

import { COLORS, SHAPES, defaultColor, defaultShape, headOf, look } from '../scripts/model/heads.js';

// Reference values worked out with the functions of the existing panel (heads.py), for made-up ids.
const REFERENCE = [
  ['demo-bot-a', 'pebble', 'red'],
  ['demo-bot-b', 'blob', 'yellow'],
  ['demo-bot-c', 'hex', 'orange'],
  ['x', 'cloud', 'green'],
  ['', 'hex', 'blue'],
  ['A_long-made-up-id_0123456789', 'tablet', 'red'],
  ['机器人', 'hex', 'violet'],
];

test('a bot without a chosen look gets the same one the existing panel gives it', () => {
  for (const [id, shape, color] of REFERENCE) {
    assert.equal(defaultShape(id), shape, id);
    assert.equal(defaultColor(id), color, id);
  }
});

test('a chosen shape and color are kept; unknown ones fall back to the bot\'s default', () => {
  assert.deepEqual(look({ id: 'demo-bot-a', shape: 'heart', color: 'violet' }), { shape: 'heart', color: 'violet' });
  assert.deepEqual(look({ id: 'demo-bot-a', shape: 'dragon', color: 'ultraviolet' }), { shape: 'pebble', color: 'red' });
  assert.deepEqual(look({ id: 'demo-bot-a' }), { shape: 'pebble', color: 'red' });
  assert.deepEqual(look({ id: 'demo-bot-a', shape: 'toString', color: 'constructor' }), { shape: 'pebble', color: 'red' });
});

test('every shape draws inside its square, with two level eyes', () => {
  assert.equal(Object.keys(SHAPES).length, 27);
  for (const shape of Object.keys(SHAPES)) {
    const head = headOf({ id: 'any', shape, color: 'blue' });
    assert.ok(head.pieces.length >= 1, shape);
    for (const piece of head.pieces) {
      const numbers = piece.match(/-?\d*\.?\d+(?:e-?\d+)?/g).map(Number);
      assert.ok(numbers.every((value) => Number.isFinite(value) && Math.abs(value) <= 2.4), `${shape}: ${piece.slice(0, 60)}`);
    }
    const [left, right] = head.eyes;
    assert.equal(left.cx, -right.cx, shape);
    assert.equal(left.cy, right.cy, shape);
    assert.ok(left.rx > 0 && left.ry > left.rx, shape);
  }
});

test('a head takes its color from the table; black is drawn light so it does not vanish on the panel', () => {
  assert.equal(headOf({ id: 'any', shape: 'blob', color: 'red' }).fill, COLORS.red);
  assert.equal(headOf({ id: 'any', shape: 'blob', color: 'black' }).fill, '#eef1f6');
});

test('a bot that is not what it should be still gets a head instead of stopping the panel', () => {
  for (const bot of [{ id: 42 }, { name: 'no id' }, {}, { id: null, shape: 7, color: {} }]) {
    assert.deepEqual(look(bot), { shape: 'hex', color: 'blue' }, JSON.stringify(bot));
    assert.equal(headOf(bot).eyes.length, 2);
  }
});

test('a shape or color that is not text is not taken for a name, even if it would read as one', () => {
  assert.deepEqual(look({ id: 'demo-bot-a', shape: ['heart'], color: ['violet'] }), { shape: 'pebble', color: 'red' });
});
