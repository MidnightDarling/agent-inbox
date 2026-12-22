// How a piece wakes: every character comes once, words last, and the picture then rests.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { CELL, painter } from '../wake/draw.js';
import { LENGTH, WAKES, cellsOf, score } from '../wake/score.js';
import { schedule } from '../wake/frames.js';

const ART = [
  '   ░▒░   ',
  '  ░▒▓▒░  ',
  '   ░▒░   ',
  '    │    ',
  '╔═══ ═══╗',
  '║   │   ║',
  '║ still ║',
  '╚═══════╝',
];
const at = (timed, col, row) => timed.find((cell) => cell.col === col && cell.row === row)?.at;

test('every visible character is there exactly once, in its own place', () => {
  const cells = cellsOf(ART);
  assert.equal(cells.length, ART.join('').replaceAll(' ', '').length);
  for (const cell of cells) assert.equal(ART[cell.row][cell.col], cell.glyph);
});

test('a wide character moves what follows by two columns', () => {
  assert.deepEqual(cellsOf(['じa'], 'じ').map(({ col, wide }) => [col, wide]), [[0, true], [2, false]]);
});

test('a sign that only changes the one before it stays with it', () => {
  assert.deepEqual(cellsOf(['e\u0301☁\ufe0fa']).map(({ glyph, col }) => [glyph, col]), [['e\u0301', 0], ['☁\ufe0f', 1], ['a', 2]]);
});

test('a piece with frames moves for its time, however short its frames are', () => {
  for (const hold of [null, 0, 10, 400, 60000]) {
    const turns = schedule([{ hold }, { hold }]);
    const whole = turns.reduce((sum, turn) => sum + turn.ms, 0);
    assert.ok(whole <= 8000 && whole >= 2000, `${hold}: ${whole}`);
    assert.ok(turns.every((turn) => turn.ms >= 40));
  }
  assert.deepEqual([...new Set(schedule(Array(30).fill({ hold: 1000 })).map((turn) => turn.at))], [0, 1, 2, 3, 4, 5, 6]);
});

test('every way of waking shows the whole picture in time', () => {
  for (const wake of WAKES) {
    const timed = score(cellsOf(ART), wake);
    assert.equal(timed.length, cellsOf(ART).length, wake);
    assert.ok(timed.every((cell) => cell.at >= 0 && cell.at <= LENGTH), wake);
    assert.deepEqual(score(cellsOf(ART), wake), timed, `${wake} is the same every time`);
  }
});

test('words come after the picture', () => {
  for (const wake of WAKES) {
    const timed = score(cellsOf(ART), wake);
    const words = timed.filter((cell) => /[a-z]/.test(cell.glyph)).map((cell) => cell.at);
    const rest = timed.filter((cell) => !/[a-z]/.test(cell.glyph)).map((cell) => cell.at);
    assert.ok(Math.min(...words) >= Math.max(...rest), wake);
  }
});

test('letters used as shading are part of the picture, not words', () => {
  const timed = score(cellsOf(['MMMMWX0xdoc', 'WNNWWMMMMMM', 'read me']), 'bloom');
  const shade = Math.max(...timed.filter((cell) => cell.row === 1).map((cell) => cell.at));
  assert.ok(at(timed, 0, 2) >= shade);
  assert.ok(at(timed, 5, 1) < at(timed, 0, 2));
});

test('a piece of words alone is written from its first line to its last', () => {
  const timed = score(cellsOf(['they gave us', 'all their need']), 'bloom');
  assert.ok(at(timed, 0, 0) < at(timed, 0, 1));
});

test('bloom opens from the middle and grow rises from the ground', () => {
  const flower = cellsOf(ART.slice(0, 4));
  assert.ok(at(score(flower, 'bloom'), 4, 1) < at(score(flower, 'bloom'), 2, 1));
  const grown = score(flower, 'grow');
  assert.ok(at(grown, 4, 3) < at(grown, 4, 1));
  assert.ok(at(grown, 4, 1) < at(grown, 4, 0));
});

test('surround fills from the edge, so a figure left blank appears last', () => {
  const stone = cellsOf(['MMMMMMMMM', 'MMMMMMMMM', 'MMM   MMM', 'MMM   MMM', 'MMM   MMM', 'MMMMMMMMM']);
  const timed = score(stone, 'surround');
  assert.ok(at(timed, 0, 3) < at(timed, 2, 3));
});

test('surround fills at an even pace', () => {
  const field = Array.from({ length: 60 }, (_, row) => Array.from({ length: 100 }, (_, col) => (Math.hypot((col - 50) * 0.56, row - 30) < 8 ? ' ' : '▒')).join(''));
  const timed = score(cellsOf(field), 'surround');
  const early = timed.filter((cell) => cell.at < LENGTH / 2).length / timed.length;
  assert.ok(early > 0.4 && early < 0.6, `${early}`);
});

test('a number and a dash inside a sentence are written with it', () => {
  const timed = score(cellsOf(['▓▓▓', 'thorax — holds 128,000']), 'bloom');
  const said = timed.filter((cell) => cell.row === 1).map((cell) => cell.glyph).join('');
  assert.equal(said, 'thorax—holds128,000');
});

test('settle lays the faint net first and lets the heavy lines sink in', () => {
  const timed = score(cellsOf(['·┼─┼·', '┼═╪═┼', '·┼─┼·']), 'settle');
  assert.ok(Math.max(at(timed, 0, 0), at(timed, 2, 0)) < at(timed, 2, 1));
});

test('an unknown way of waking becomes the first one', () => {
  assert.deepEqual(score(cellsOf(ART), 'explode'), score(cellsOf(ART), WAKES[0]));
});

/** What a painter puts on a canvas of two signs by one: the rectangles, and the signs it leaves to the typeface. */
function painted(line) {
  const boxes = [];
  const written = [];
  const context = { clearRect() {}, fillRect: (...box) => boxes.push(box), fillText: (sign) => written.push(sign) };
  globalThis.window = { devicePixelRatio: 1 };
  try {
    painter({ style: {}, clientWidth: 200 * CELL, clientHeight: 100, getContext: () => context }, { cols: 2, rows: 1 }, '0 0 0').whole(cellsOf([line]));
  } finally {
    delete globalThis.window;
  }
  return { boxes, written };
}

test('braille is drawn dot by dot, each in its own place, and not left to the typeface', () => {
  const { boxes, written } = painted('⣿⣿');
  assert.deepEqual(written, []);
  assert.equal(boxes.length, 16);
  // Across and down, from one sign into the next, the dots are as far apart as within a sign.
  const across = [...new Set(boxes.map(([x]) => x))].sort((a, b) => a - b);
  const down = [...new Set(boxes.map(([, y]) => y))].sort((a, b) => a - b);
  assert.deepEqual([across.length, down.length], [4, 4]);
  for (const line of [across, down]) for (let n = 2; n < line.length; n += 1) assert.ok(Math.abs(line[n] - line[n - 1] - (line[1] - line[0])) <= 1, line.join());
  for (const [x, y, wide, tall] of boxes) assert.ok(x >= 0 && y >= 0 && x + wide <= 200 * CELL && y + tall <= 100);
});

test('every braille sign shows the dots it stands for', () => {
  const place = (sign) => painted(sign).boxes.map(([x, y]) => [Math.floor(x / (50 * CELL)), Math.floor(y / 25)].join()).sort();
  assert.deepEqual(['⠁', '⠂', '⠄', '⡀', '⠈', '⠐', '⠠', '⢀'].map((sign) => place(sign).join(' ')), ['0,0', '0,1', '0,2', '0,3', '1,0', '1,1', '1,2', '1,3']);
  assert.deepEqual(place('⢁'), ['0,0', '1,3']);
  assert.deepEqual(painted('⠀'), { boxes: [], written: [] });
  assert.deepEqual(painted('⟿').written, ['⟿']);
  assert.deepEqual(painted('⤀').written, ['⤀']);
});

test('the wake screen reaches for no network and stops drawing once the piece rests', () => {
  const root = new URL('../wake/', import.meta.url);
  for (const name of readdirSync(root)) {
    const source = readFileSync(new URL(name, root), 'utf8');
    assert.doesNotMatch(source, /\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|https?:\/\/|url\(\s*['"]?\/\/|setInterval|\binfinite\b/, name);
    assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|document\.write/, name);
  }
});
