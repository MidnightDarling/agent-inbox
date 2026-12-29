// How pieces hang in the hall, what their labels say, and that the hall lies still.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { CELL } from '../wake/draw.js';
import { asked, heights, hung, moved, near, neighbour, read, settled, shown, signed, signers, wayOut } from '../hall/model.js';
import { BREATHS, LEAVE, SAYING, STAY, say } from '../hall/saying.js';
import { TEXTS } from '../hall/strings.js';
import { page } from './standin.js';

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

/** A page that can be listened to, and what listens to it now. */
function door(t) {
  const heard = new Map();
  globalThis.document = Object.assign(page(), {
    addEventListener: (sign, listener) => heard.set(sign, listener),
    removeEventListener: (sign) => heard.delete(sign),
  });
  t.after(() => { delete globalThis.document; });
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const room = document.createElement('main');
  return { room, heard, line: () => room.children.find((child) => child.classList.contains('saying')) };
}

test('one line is said at the door in three breaths, and the pieces come when it is half gone', async (t) => {
  assert.equal(SAYING.join(' '), 'who, despite everything, kept talking.');
  assert.ok(BREATHS.length === SAYING.length && BREATHS.every((at, index) => index === 0 || at > BREATHS[index - 1]));
  // The last word takes 1.4 s to come and go on, after the 0.4 s the room takes to show (saying.css).
  assert.ok(STAY >= 400 + BREATHS.at(-1) + 1400, 'the line is whole before it leaves');
  const { room, heard, line } = door(t);
  let come = false;
  const said = say(room, false).then(() => { come = true; });
  assert.deepEqual(line().children.filter((child) => child.tagName === 'span').map((word) => [word.textContent, word.style.properties.get('--at')]),
    SAYING.map((word, at) => [word, `${BREATHS[at]}ms`]));
  assert.ok(room.attributes.has('data-saying'));
  t.mock.timers.tick(STAY);
  assert.ok(line().classList.contains('gone') && room.attributes.has('data-saying') && heard.size === 0);
  t.mock.timers.tick(LEAVE / 2);
  await said;
  assert.ok(come && !room.attributes.has('data-saying'));
  t.mock.timers.tick(LEAVE / 2);
  assert.equal(line(), undefined, 'the line is taken away once it is gone');
});

test('a key, a press or the wheel lets the pieces come at once, and where nothing is to move nothing is said', async (t) => {
  const { room, heard, line } = door(t);
  const said = say(room, false);
  assert.deepEqual([...heard.keys()].sort(), ['keydown', 'pointerdown', 'wheel']);
  // A key held with Command, Control or Option is the system's and brings nothing.
  heard.get('keydown')({ type: 'keydown', key: 'q', metaKey: true, preventDefault: () => assert.fail('taken from the system') });
  assert.ok(room.attributes.has('data-saying') && heard.size === 3);
  let kept = 0;
  heard.get('keydown')({ type: 'keydown', key: 'ArrowRight', preventDefault: () => { kept += 1; } });
  assert.equal(kept, 1, 'the key does nothing else');
  t.mock.timers.tick(0);
  await said;
  assert.ok(!room.attributes.has('data-saying') && heard.size === 0);
  t.mock.timers.tick(STAY + LEAVE);
  assert.equal(line(), undefined);
  await say(room, true);
  assert.deepEqual([room.children.length, room.attributes.has('data-saying'), heard.size], [0, false, 0]);
});

test('while the line at the door is said no key walks the corridor or leaves the hall; afterwards each does its own', () => {
  for (const name of ['ArrowRight', 'ArrowLeft', 'Escape', 'z']) assert.equal(asked(name, { saying: true, reading: false }), null, name);
  assert.deepEqual(['ArrowRight', 'ArrowLeft', 'Escape', 'z', 'x'].map((name) => asked(name, { saying: false, reading: false })), ['on', 'back', 'out', 'read', null]);
  assert.deepEqual(['ArrowRight', 'ArrowLeft', 'Escape', 'z'].map((name) => asked(name, { saying: false, reading: true })), [null, null, 'out', 'read'], 'read closely, the arrows move about in the piece');
  assert.match(readFileSync(new URL('../hall/main.js', import.meta.url), 'utf8'), /asked\(name, \{ saying: room\.hasAttribute\('data-saying'\), reading: reading\(\) \}\)/, 'the page asks it with the room as it is');
});

test('the name over the hall is a key back to the panel, a letter at a time, and flickers only once the line is said', () => {
  const read = (name) => readFileSync(new URL(`../hall/${name}`, import.meta.url), 'utf8');
  assert.match(read('index.html'), /<h1 class="wm"><button type="button" class="home" id="home"><i>H<\/i><i>O<\/i><i>W<\/i><i>L<\/i><\/button><\/h1>/);
  assert.match(read('index.html'), /<title>Howl Hall<\/title>/);
  assert.match(read('main.js'), /getElementById\('home'\)\.addEventListener\('click', leave\)/);
  const flicker = read('hall.css').split('\n').filter((line) => line.includes('howl-catch'));
  assert.ok(flicker.length === 1 && flicker[0].startsWith('.room[data-on]:not([data-saying]) .home > i '), 'not while the line is said');
  assert.match(readFileSync(new URL('../styles/rail.css', import.meta.url), 'utf8'), /@keyframes howl-catch/, 'the hall has the flicker from the sheet it shares with the panel');
});

test('the cut of the Song that travels with the panel holds every character of the Chinese headings, in each of the two ways Chinese is written', () => {
  const sheet = (name) => readFileSync(new URL(`../styles/${name}`, import.meta.url), 'utf8');
  // Each cut says which characters it holds, right over the face it is given.
  const held = Object.fromEntries([...sheet('fonts.css').matchAll(/It holds: (\S+) \*\/\s*@font-face \{\s*font-family: '([^']+)';\s*src: url\(\.\.\/fonts\/([\w-]+\.otf)\)/g)].map(([, signs, family, file]) => [family, { signs, file }]));
  const tokens = sheet('tokens.css');
  const first = { 'zh-CN': /^ {2}--font-song: '([^']+)'/m.exec(tokens.split(':root:lang(zh-TW)')[0])[1], 'zh-TW': /^ {2}--font-song: '([^']+)'/m.exec(tokens.split(':root:lang(zh-TW)')[1])[1] };
  assert.deepEqual(first, { 'zh-CN': 'Noto Serif SC', 'zh-TW': 'Noto Serif TC' });
  for (const [language, family] of Object.entries(first)) {
    assert.ok(readFileSync(new URL(`../fonts/${held[family].file}`, import.meta.url)).length > 1000, `${held[family].file} is there`);
    for (const heading of [TEXTS[language].lid, TEXTS[language].open]) {
      assert.deepEqual([...heading].filter((sign) => !held[family].signs.includes(sign)), [], `${language}, ${heading}: cut the font anew (panel/README.md)`);
    }
  }
  assert.deepEqual(Object.keys(TEXTS).filter((language) => language.startsWith('zh')), Object.keys(first), 'a third way of writing Chinese needs a cut of its own');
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
