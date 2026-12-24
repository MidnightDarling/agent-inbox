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

test('nothing repeats outside the rich motion sheet, but the ring of somebody at work', () => {
  for (const name of sheets.filter((sheet) => sheet !== RICH && sheet !== 'way.css')) {
    assert.doesNotMatch(read(`styles/${name}`), /\binfinite\b/, `${name} holds a repeating animation`);
  }
  const repeating = rules(read('styles/way.css')).filter(([, body]) => /\binfinite\b/.test(body)).map(([selector]) => selector);
  assert.deepEqual(repeating, ['html:not([data-paused]) .shell:not(.small) .view.on .grp:not(.shut) :is(.hd, .item.open .band) .turns']);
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

test('where the system asks for reduced motion nothing moves, nor does what is drawn before and after an element', () => {
  // A star names every element, and not what is drawn before and after one: that has to be said.
  const rule = /@media \(prefers-reduced-motion: reduce\)\s*\{\s*([^{]*?)\s*\{([^}]*)\}/.exec(read('styles/tokens.css'));
  assert.deepEqual(rule[1].split(/,\s*/), ['*', '*::before', '*::after']);
  assert.match(rule[2], /animation: none !important;\s*transition: none !important;/);
});

test('Clawd is not drawn while it waits for the panel to rise', () => {
  // Clawd stands behind the panel and climbs over its top edge once the panel has risen. Until
  // then the first frame of the climb holds, and the panel in front of it is still see-through:
  // that frame has to hide Clawd, or it shows through the panel for a moment.
  const css = read('styles/motion.css');
  const timing = (selector, name) => {
    const [, body] = rules(css).find(([found]) => found === selector);
    const [, lasts, waits, fills] = body.match(new RegExp(`animation:\\s*${name}\\s+([\\d.]+)s\\s+[^;]*?\\s([\\d.]+)s\\s+(\\w+);`));
    return { lasts: Number(lasts), waits: Number(waits), fills };
  };
  const rise = timing('.shell.rise', 'shell-rise');
  const climb = timing('.perch.peek', 'perch-peek');
  assert.ok(climb.waits >= rise.waits + rise.lasts, 'Clawd would climb before the panel has risen');
  assert.equal(climb.fills, 'both', 'the first frame of the climb holds while it waits');
  const frames = css.match(/@keyframes perch-peek\s*\{([\s\S]*?\})\s*\}/)[1];
  assert.match(frames.match(/from\s*\{([^}]*)\}/)[1], /visibility:\s*hidden;/, 'Clawd is drawn while it waits');
  assert.doesNotMatch(frames.match(/to\s*\{([^}]*)\}/)[1], /visibility:\s*hidden/, 'Clawd would be gone once it has climbed');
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

test('a long reply drifts along its line no faster than it can be read', () => {
  // A real reply can be a couple of hundred characters, far wider than its line. The line has a
  // fixed time to move in, so the distance it may cover has to be limited, or the speed is not.
  const READABLE = 40; // px a second
  const css = read(`styles/${RICH}`);
  const seconds = Number(css.match(/\.rx\s*\{[^}]*animation:\s*roll-x\s+([\d.]+)s/)[1]);
  const frames = css.match(/@keyframes roll-x\s*\{([\s\S]*?\})\s*\}/)[1];
  const [, rests] = frames.match(/0%,\s*([\d.]+)%\s*\{\s*transform:\s*translateX\(0\)/);
  const [, arrives, end] = frames.match(/([\d.]+)%,\s*100%\s*\{\s*transform:\s*translateX\(([^;]+)\);/);
  const limit = end.match(/^max\(-([\d.]+)px,/);
  assert.ok(limit, `the line may travel any distance: ${end}`);
  const moving = seconds * (Number(arrives) - Number(rests)) / 100;
  assert.ok(Number(limit[1]) / moving <= READABLE, `${limit[1]}px in ${moving}s`);
});

test('a reply stops drifting where its own line ends, whatever the width of the line', () => {
  // The line is as wide as the panel leaves it, so the place to stop is measured from the line
  // itself (it is the container the lengths are taken from), not written down as a number of px.
  const frames = read(`styles/${RICH}`).match(/@keyframes roll-x\s*\{([\s\S]*?\})\s*\}/)[1];
  const [, end] = frames.match(/[\d.]+%,\s*100%\s*\{\s*transform:\s*translateX\(([^;]+)\);/);
  assert.match(end, /calc\(100cqw - \d+px - 100%\)/, end);
  assert.doesNotMatch(end.replace(/max\(-[\d.]+px,/, ''), /\(\s*\d+px\s*-\s*100%/, `a fixed width is assumed: ${end}`);
  const line = rules(read('styles/inbox.css')).find(([selector]) => selector === '.roll');
  assert.match(line[1], /container-type:\s*inline-size/);
  // It stops short of the line's end by the stretch over which the line fades out.
  const fade = line[1].match(/mask-image:\s*linear-gradient\(90deg, #000 calc\(100% - (\d+)px\), transparent\)/)[1];
  assert.equal(end.match(/100cqw - (\d+)px/)[1], fade);
});
