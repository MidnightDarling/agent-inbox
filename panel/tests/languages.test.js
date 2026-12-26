// The languages over all pages: none is left out anywhere, and Traditional Chinese is written in its own characters.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { TEXTS as FIRST } from '../first/strings.js';
import { TEXTS as HALL } from '../hall/strings.js';
import { WORDS } from '../scripts/data/mock-words.js';
import { ways, working } from '../scripts/data/mock-way.js';
import { LANGUAGES, stringsFor } from '../scripts/strings.js';

const source = (name) => readFileSync(new URL(`../${name}`, import.meta.url), 'utf8');
/** What the wake screen says, by language. */
const WAKE = Object.fromEntries([...source('wake/main.js').match(/const SKIP = \{(.*)\};/)[1].matchAll(/'?([A-Za-z-]+)'?: '([^']*)'/g)].map(([, code, words]) => [code, words]));

/** Everything a table says, what its functions say included. */
const said = (table) => JSON.stringify(table, (key, value) => (typeof value === 'function' ? String(value) : value));

/** The 5401 characters in common use of Big5, the character set of Taiwan. Its rare ones are left out: some look like simplified ones. */
function common() {
  const [decoder, found] = [new TextDecoder('big5'), new Set()];
  for (let lead = 0xa4; lead <= 0xc6; lead += 1) {
    for (let trail = 0x40; trail <= 0xfe; trail += 1) for (const sign of decoder.decode(new Uint8Array([lead, trail]))) found.add(sign);
  }
  return found;
}

/** Simplified for 後, 裡, 餘, 幾, 週, 範, 準, 雲, 乾, 劃, 徵, 鬆, 穀, 醜, 鬥 and 葉, but in that set as well, as words the panel has no use for. */
const SHARED = '后里余几周范准云干划征松谷丑斗叶';
/** Rare in Big5, so not in that set, but written the same in both: 踮腳. */
const RARE = '踮';

test('every page speaks every language: one it lacks would quietly come in English', () => {
  for (const { code } of LANGUAGES) for (const [page, table] of Object.entries({ FIRST, HALL, WAKE, WORDS })) assert.ok(table[code], `${page} has no words in ${code}`);
});

test('no simplified character has slipped into Traditional Chinese', () => {
  const known = common();
  assert.ok([...'體這們讀'].every((sign) => known.has(sign)) && ![...'体这们读'].some((sign) => known.has(sign)), 'the set tells the two apart');
  const tables = { panel: stringsFor('zh-TW'), first: FIRST['zh-TW'], hall: HALL['zh-TW'], wake: WAKE['zh-TW'], replies: WORDS['zh-TW'], ways: ways('zh-TW'), work: working(0, 'zh-TW') };
  for (const [name, table] of Object.entries(tables)) {
    const signs = said(table).match(/\p{Script=Han}/gu);
    assert.deepEqual([...new Set(signs.filter((sign) => !(known.has(sign) || RARE.includes(sign)) || SHARED.includes(sign)))], [], name);
  }
});

test('Traditional Chinese is drawn in the typeface that has its forms', () => {
  const rule = /:root:lang\(zh-TW\) \{([^}]*)\}/.exec(source('styles/tokens.css'))[1];
  assert.match(rule, /--font-ui: 'Switzer', 'Inter', 'Noto Sans TC', 'Noto Sans SC', 'PingFang TC'/);
  // The hall's captions are in the typeface of the pieces, which has no Chinese: that comes from the panel's own.
  assert.match(source('styles/tokens.css'), /--font-caption: 'JetBrains Mono', var\(--font-ui\);/);
  for (const sheet of ['hall/hall.css', 'hall/close.css']) assert.match(source(sheet), /var\(--font-caption\)/, sheet);
  // The Song for the simplified headings holds none of these characters: a heading set in it would come in two typefaces.
  assert.match(rule, /--font-song: 'Noto Serif TC'/);
});
