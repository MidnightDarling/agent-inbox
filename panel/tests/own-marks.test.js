// A mark the user supplies takes the place of ours, and ours are never kept where the user's are.

import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { test } from 'node:test';

import { FILES, property, useOwnMarks } from '../scripts/own-marks.js';

const root = new URL('../', import.meta.url);
const sheet = readFileSync(new URL('styles/marks.css', root), 'utf8');

/** A stand-in for an element's style that notes what is set on it. */
function style() {
  const set = {};
  return { set, setProperty: (name, value) => { set[name] = value; } };
}

test('a mark the user supplied is put in place of ours, and only that one', async () => {
  const noted = style();
  const folder = new URL('file:///somewhere/panel/marks/');
  await useOwnMarks(noted, folder, async (address) => address.endsWith('/marks/claude.png'));
  assert.deepEqual(noted.set, { '--own-claude': 'url("file:///somewhere/panel/marks/claude.png")' });
});

test('with no mark of the user\'s own, nothing is changed', async () => {
  const noted = style();
  await useOwnMarks(noted, new URL('file:///somewhere/panel/marks/'), async () => false);
  assert.deepEqual(noted.set, {});
});

test('every mark is looked for under the name ours has', async () => {
  const asked = [];
  await useOwnMarks(style(), new URL('file:///somewhere/panel/marks/'), async (address) => { asked.push(address.split('/').pop()); return false; });
  assert.deepEqual(asked.sort(), Object.values(FILES).sort());
});

test('the style sheet takes the user\'s mark where there is one and ours otherwise', () => {
  for (const [id, file] of Object.entries(FILES)) {
    const rule = new RegExp(`\\.m-${id}\\s*\\{[^}]*--mask:\\s*var\\(${property(id)},\\s*url\\(\\.\\./app-marks/${file}\\)\\)`);
    assert.match(sheet, rule, `${id} has no rule that falls back to our mark`);
    assert.ok(existsSync(new URL(`app-marks/${file}`, root)), `${file} is not among our marks`);
  }
});

test('no style sheet names a picture in the user\'s folder', () => {
  assert.doesNotMatch(sheet, /url\(\.\.\/marks\//);
});
