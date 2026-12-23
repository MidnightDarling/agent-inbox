// A window's name can be long ("Andere Anbieter, diese Woche"). Node has no layout, so what lets a
// usage card take such a name in without cutting a figure off is held by reading its style sheets.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (name) => readFileSync(new URL(`../styles/${name}`, import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const css = read('usage.css') + read('usage-detail.css');

/** What the sheets declare for exactly this selector, by property; a later rule wins over an earlier one. */
function rule(selector) {
  const bodies = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter(([, name]) => name.split(',').some((part) => part.trim() === selector)).map(([, , body]) => body);
  assert.ok(bodies.length, `there is no rule for ${selector}`);
  return new Map(bodies.join(';').split(';').filter((line) => line.includes(':')).map((line) => {
    const at = line.indexOf(':');
    return [line.slice(0, at).trim(), line.slice(at + 1).trim()];
  }));
}

test('nothing that holds a window name keeps it on one line or fixes its own height', () => {
  for (const selector of ['.wa', '.ulab', '.uchip', '.wb', '.hero .wb', '.wk', '.wr', '.wn', '.rs', '.rs em']) {
    const declared = rule(selector);
    assert.notEqual(declared.get('white-space'), 'nowrap', `${selector} does not let a long name wrap`);
    assert.equal(declared.has('height'), false, `${selector} cannot grow with a name on two lines`);
  }
});

test('a long name knows how much room it has, and a word without spaces breaks too', () => {
  assert.equal(rule('.wk').get('container-type'), 'inline-size');
  assert.equal(rule('.wk').get('min-width'), '0');
  assert.equal(rule('.wr').get('display'), 'contents', 'all rows share the columns');
  assert.match(rule('.wn').get('max-width') ?? '', /100cqi/);
  for (const selector of ['.ulab', '.uchip', '.wn', '.rs em']) assert.equal(rule(selector).get('overflow-wrap'), 'anywhere', selector);
});

test('beside a long name the bars give way, and the figures and times do not', () => {
  assert.equal(rule('.wk').get('grid-template-columns'), 'max-content minmax(var(--bar-min), 107px) max-content');
  assert.match(rule('.pl').get('width') ?? '', /100%/, 'the bar takes the width its column leaves it');
  assert.equal(rule('.upct').get('flex'), 'none');
  assert.equal(rule('.rs b').get('flex'), 'none');
});
