// The rule that an idle panel does not move, and the limits on the page file, held by tests.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';

const root = new URL('../', import.meta.url);
const read = (path) => readFileSync(new URL(path, root), 'utf8');
const sheets = readdirSync(new URL('styles/', root)).filter((name) => name.endsWith('.css'));
const RICH = 'motion-rich.css';

/** The rules of a style sheet outside @keyframes and other at-rules: [selector, declarations]. */
function rules(css) {
  const plain = css.replace(/\/\*[\s\S]*?\*\//g, '').replace(/@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}/g, '');
  return [...plain.matchAll(/([^{}@]+)\{([^{}]*)\}/g)].map(([, selector, body]) => [selector.trim(), body]);
}

test('nothing repeats outside the rich motion sheet', () => {
  for (const name of sheets.filter((sheet) => sheet !== RICH)) {
    assert.doesNotMatch(read(`styles/${name}`), /\binfinite\b/, `${name} holds a repeating animation`);
  }
});

test('every animation in the rich motion sheet is scoped to the rich setting', () => {
  const animated = rules(read(`styles/${RICH}`)).filter(([, body]) => /\banimation(-name)?\s*:/.test(body));
  assert.ok(animated.length > 10, 'the sheet was read');
  for (const [selector] of animated) {
    for (const part of selector.split(',')) {
      assert.match(part.trim(), /^\[data-motion='rich'\] /, `"${part.trim()}" would run with the default setting`);
    }
  }
});

test('no script starts a timer that repeats, except the demonstration', () => {
  const scripts = readdirSync(new URL('scripts/', root), { recursive: true }).filter((name) => name.endsWith('.js'));
  const repeating = scripts.filter((name) => /setInterval|requestAnimationFrame/.test(read(`scripts/${name}`)));
  assert.deepEqual(repeating, ['main.js']);
});

test('the page links every style sheet and stays a short skeleton', () => {
  const page = read('index.html');
  for (const name of sheets) assert.ok(page.includes(`href="styles/${name}"`), `${name} is not linked`);
  assert.ok(page.split('\n').length < 200);
  assert.doesNotMatch(page, /https?:\/\//, 'the page must not load anything from the network');
});

test('no style sheet or script reaches for the network', () => {
  // An address that starts with two slashes borrows the page's scheme, and from a file can reach a network share.
  for (const name of sheets) assert.doesNotMatch(read(`styles/${name}`), /url\(\s*['"]?(https?:|\/\/)/, name);
  const scripts = readdirSync(new URL('scripts/', root), { recursive: true }).filter((name) => name.endsWith('.js'));
  // The one address allowed is the name of the SVG vocabulary, which is never fetched.
  for (const name of scripts) assert.doesNotMatch(read(`scripts/${name}`), /\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|['"`]https?:\/\/(?!www\.w3\.org\/2000\/svg['"`])|['"`]\/\/\w/, name);
});
