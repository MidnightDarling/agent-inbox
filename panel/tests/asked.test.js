import { test } from 'node:test';
import assert from 'node:assert/strict';
import { asked } from '../scripts/asked.js';

// The window hands the page its options after a `#`: on Windows a `?` in the address of a file is taken for part
// of the file's name. A page opened by hand in a browser may still be given them after a `?`.

test('what the window says after the hash is what the page was asked', () => {
  const said = asked({ hash: '#hosted&mock&motion=rich', search: '' });
  assert.deepEqual([said.has('hosted'), said.has('mock'), said.get('motion'), said.has('demo')], [true, true, 'rich', false]);
});

test('a page opened by hand may be asked after a question mark', () => {
  const said = asked({ hash: '', search: '?mock&lang=de' });
  assert.deepEqual([said.has('hosted'), said.has('mock'), said.get('lang')], [false, true, 'de']);
});

test('both are heard, and the hash is heard first', () => {
  const said = asked({ hash: '#hosted&motion=rich', search: '?mock&motion=calm' });
  assert.deepEqual([said.has('hosted'), said.has('mock'), said.get('motion')], [true, true, 'rich']);
});

test('an address that says nothing asks nothing', () => {
  assert.equal([...asked({ hash: '', search: '' })].length, 0);
  assert.equal([...asked({ hash: '#', search: '?' })].length, 0);
});
