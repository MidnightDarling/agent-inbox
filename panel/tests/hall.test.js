// How pieces hang in the hall, what their labels say, and that the hall lies still.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { CELL } from '../wake/draw.js';
import { heights, hung, moved, near, neighbour, read, settled, shown, signed, signers, wayOut } from '../hall/model.js';
import { TEXTS } from '../hall/strings.js';

const piece = (cols, rows, author = 'Claude') => ({ cols, rows, author });

test('every piece hangs at the same size of character, so a small one is small', () => {
  const line = hung([piece(106, 93), piece(61, 8)], 700);
  assert.ok(line * 93 <= 700 && line * 93 > 690);
  assert.equal(hung([piece(61, 8)], 700), 9, 'a lone small piece is not blown up');
  assert.equal(hung([], 700), 9);
});

test('the pieces make room for the label that needs most of it', () => {
  const pieces = [piece(106, 93), piece(40, 60)];
  assert.equal(hung(pieces, 700, [75, 75]), 550 / 93);
  assert.equal(hung(pieces, 700, [100, 75]), 500 / 93, 'a deep label under the tallest piece');
  assert.equal(hung(pieces, 700, [75, 200]), 300 / 60, 'a deeper one still under a smaller piece');
  assert.equal(hung([piece(61, 8)], 700, [75]), 9, 'a small piece with room to spare stays as it was');
});

test('a piece made smaller is measured again, until its label no longer grows', () => {
  const pieces = [piece(90, 100)];
  const asked = [];
  // Narrower than six px a line, the names under this piece no longer fit on one line; narrower than 5.5, nor on two.
  const depths = (line) => { asked.push(line); return [line >= 6 ? 75 : line >= 5.5 ? 97 : 113]; };
  const line = settled(pieces, 730, 75, depths);
  assert.equal(line, (730 - 2 * 113) / 100);
  assert.deepEqual(asked, [5.8, 5.36, 5.04], 'the last measure was taken at the size that is kept');
  assert.ok(line * 100 + 2 * depths(line)[0] <= 730, 'the piece and its label fit');
});

test('labels that never come to rest are not measured for ever, and the pieces never grow again', () => {
  let asked = 0;
  const line = settled([piece(90, 100)], 730, 75, () => { asked += 1; return [asked % 2 ? 200 : 75]; });
  assert.ok(asked <= 8);
  assert.equal(line, (730 - 2 * 200) / 100);
});

test('a piece too tall for the corridor is seen from its top, so that its label keeps its place', () => {
  assert.equal(shown(93, 6, 730, 75), 558, 'a piece that fits is shown whole');
  assert.equal(shown(240, 3, 730, 75), 580, 'a taller one gives up what the two labels need');
  assert.equal(shown(240, 3, 730, 97), 536);
  assert.ok(shown(240, 3, 730, 97) + 2 * 97 <= 730, 'the label ends inside the corridor');
  assert.equal(shown(240, 3, 120, 97), 3, 'and in no room at all, one line of it is left');
});

test('one vast piece does not shrink the others out of sight', () => {
  assert.ok(hung([piece(240, 160), piece(61, 8)], 700) >= 4);
});

test('up close a piece fills its place and stays inside it', () => {
  for (const [cols, rows] of [[106, 93], [240, 20], [7, 3]]) {
    const line = near(piece(cols, rows), { width: 900, height: 760 });
    assert.ok(line * rows <= 760.01 && line * cols * CELL <= 900.01 && line <= 18);
  }
});

test('read closely, a piece of any size keeps characters large enough to read', () => {
  const screen = { width: 1710, height: 1073 };
  assert.equal(read(piece(162, 99), screen), 17, 'a large piece is larger than the screen, and is moved about in');
  assert.equal(read(piece(400, 600), screen), 17, 'however large it is');
  assert.equal(read(piece(40, 20), screen), 18, 'a small one that fits is a little larger still, and no larger');
});

test('Esc leads out of a close reading first, then back to the corridor, then out of the hall', () => {
  assert.deepEqual([wayOut(3, true), wayOut(3, false), wayOut(-1, false)], ['reading', 'piece', 'hall']);
});

test('a drag moves the piece with the pointer, and a press that hardly moves is no drag', () => {
  const from = { x: 500, y: 400, left: 120, top: 80 };
  assert.deepEqual(moved(from, { x: 440, y: 430 }), { left: 180, top: 50, dragged: true });
  assert.equal(moved(from, { x: 502, y: 399 }).dragged, false);
});

test('walking stops at both ends', () => {
  assert.deepEqual([neighbour(0, -1, 3), neighbour(0, 1, 3), neighbour(2, 1, 3), neighbour(-1, 1, 3), neighbour(-1, -1, 3)], [0, 1, 2, 0, 0]);
});

test('the ruler draws the skyline of the corridor', () => {
  const marks = heights([piece(1, 100), piece(1, 50), piece(1, 1)]);
  assert.equal(marks[0], 1);
  assert.equal(marks[1], 0.5);
  assert.ok(marks[2] >= 0.1, 'the smallest can still be seen');
});

test('authors are counted once, and unsigned pieces not at all', () => {
  assert.equal(signers([piece(1, 1, 'Gemini'), piece(1, 1, 'Gemini'), piece(1, 1, ''), piece(1, 1, 'DeepSeek')]), 2);
});

test('a piece is signed by its author, and beside them by whoever it was made with', () => {
  const text = TEXTS.en;
  assert.equal(signed({ author: 'Claude', with: 'Ada' }, text), '\u2068Claude\u2069 with \u2068Ada\u2069');
  assert.equal(signed({ author: 'Claude', with: '' }, text), 'Claude');
  assert.equal(signed({ author: 'Claude' }, text), 'Claude', 'a piece from before the hall knew of a second name');
  assert.equal(signed({ author: '', with: '' }, text), 'Unsigned');
  assert.equal(signed({ author: '', with: 'Ada' }, text), '\u2068Unsigned\u2069 with \u2068Ada\u2069');
});

test('a name that turns the writing round does not turn the other name with it', () => {
  const plain = '\u2068Claude\u2069 with \u2068Ada\u2069';
  assert.equal(signed({ author: 'Claude\u202e', with: 'Ada' }, TEXTS.en), plain);
  assert.equal(signed({ author: 'Claude\u2069\u202e', with: 'Ada' }, TEXTS.en), plain, 'nor by first closing what sets it apart');
  assert.equal(signed({ author: 'Claude', with: '\u2067Ada\u202b' }, TEXTS.en), plain);
});

test('a name written from right to left keeps every letter', () => {
  const name = '\u0643\u0644\u0648\u062f';
  assert.equal(signed({ author: name, with: 'Ada' }, TEXTS.en), `\u2068${name}\u2069 with \u2068Ada\u2069`);
});

test('both names are named in each language, the author first', () => {
  for (const [language, text] of Object.entries(TEXTS)) {
    assert.match(text.pair('Claude', 'Ada'), /^Claude .*Ada$/, language);
  }
});

test('the hall says everything in each language', () => {
  const keys = Object.keys(TEXTS.en).sort();
  for (const [language, text] of Object.entries(TEXTS)) assert.deepEqual(Object.keys(text).sort(), keys, language);
});

test('nothing in the hall repeats by itself, and it reaches for no network', () => {
  const root = new URL('../hall/', import.meta.url);
  for (const name of readdirSync(root)) {
    const source = readFileSync(new URL(name, root), 'utf8');
    assert.doesNotMatch(source, /\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|https?:\/\/|url\(\s*['"]?\/\/|setInterval|requestAnimationFrame|\binfinite\b/, name);
    assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|document\.write/, name);
  }
});
