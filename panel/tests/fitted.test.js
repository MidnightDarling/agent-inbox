// The window follows the panel: as tall as the stage, and cropped to the folded panel once it rests.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { host, keepFitted, windowSize } from '../scripts/host.js';

const MARGIN = 40;
/** The stage is always the full panel with its margin; the panel hangs from its right end. */
const stageBox = (height) => ({ width: 472, height, right: 472 });
const panelBox = (width) => ({ left: 472 - MARGIN - width });

test('at rest the window is cropped at its left to the panel and the margin around it', () => {
  assert.deepEqual(windowSize(stageBox(124), panelBox(240), MARGIN, false), { height: 124, width: 320 });
  assert.deepEqual(windowSize(stageBox(124), panelBox(240.4), MARGIN, false), { height: 124, width: 321 });
});

test('while it is kept wide, and for the full panel, the window has the whole width', () => {
  assert.deepEqual(windowSize(stageBox(124), panelBox(240), MARGIN, true), { height: 124, width: 472 });
  assert.deepEqual(windowSize(stageBox(700.2), panelBox(392), MARGIN, false), { height: 701, width: 472 });
});

/** A page with a stage and a panel of a given width, and a window that notes every size it is asked for. */
function world(t) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const made = { width: 392, height: 700, asked: [], heard: {}, observed: [], over: false };
  const part = (box, listen) => ({ getBoundingClientRect: box, addEventListener: listen, matches: () => made.over });
  made.stage = part(() => stageBox(made.height));
  made.panel = part(() => panelBox(made.width), (name, listener) => { made.heard[name] = listener; });
  globalThis.ResizeObserver = class { constructor(listener) { made.resized = listener; } observe(node) { made.observed.push(node); } };
  globalThis.getComputedStyle = () => ({ paddingLeft: `${MARGIN}px` });
  globalThis.window = { addEventListener: (name, listener) => { made.heard[`window ${name}`] = listener; } };
  t.mock.method(host, 'fit', async (height, width) => { made.asked.push([height, width]); return true; });
  t.after(() => { delete globalThis.ResizeObserver; delete globalThis.getComputedStyle; delete globalThis.window; });
  made.settle = async () => { for (let turn = 0; turn < 5; turn++) await Promise.resolve(); };
  made.rest = async () => { t.mock.timers.tick(600); await made.settle(); };
  return made;
}

test('a panel that folds keeps the whole window while it moves, and the window is cropped once it rests', async (t) => {
  const page = world(t);
  keepFitted(page.stage, page.panel);
  assert.deepEqual(page.observed, [page.stage, page.panel]);
  Object.assign(page, { width: 240, height: 124 });
  page.resized();
  await page.settle();
  assert.deepEqual(page.asked, [[124, 472]]);
  t.mock.timers.tick(599);
  await page.settle();
  assert.deepEqual(page.asked, [[124, 472]], 'not before it has rested');
  await page.rest();
  assert.deepEqual(page.asked.at(-1), [124, 320]);
});

test('a row that grows gets the whole window first, and is cropped to its new width afterwards', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  page.width = 275;
  page.resized();
  await page.settle();
  await page.rest();
  assert.deepEqual(page.asked, [[124, 472], [124, 320], [124, 472], [124, 355]]);
});

test('with the pointer on the panel the window stays whole, so the explanations beside the keys have room', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  page.over = true;
  page.heard.pointerenter();
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 472]);
  await page.rest();
  assert.deepEqual(page.asked.at(-1), [124, 472], 'however long the pointer stays');
  page.over = false;
  page.heard.pointerleave();
  await page.rest();
  assert.deepEqual(page.asked.at(-1), [124, 320]);
});

test('a pointer whose leaving was never heard does not keep the window whole for good', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.over = true;
  page.heard.pointerenter();
  await page.settle();
  page.over = false;
  page.width = 275;
  page.resized();
  await page.rest();
  assert.deepEqual(page.asked.at(-1), [124, 355]);
});

test('a panel taken hold of keeps its window\'s width until it is let go: the window is dragged by where the pointer took hold', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  assert.deepEqual(page.asked.at(-1), [124, 320]);
  // The pointer comes onto the cropped panel and takes hold before the window has been asked to widen.
  page.heard.mousedown();
  page.over = true;
  page.heard.pointerenter();
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 320], 'held: the width stays');
  page.heard['window mouseup']();
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 472], 'let go: the window widens for the pointer that is on it');
});

test('a letting go that was never heard is noticed when the pointer next moves with no button down', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  page.heard.mousedown();
  page.over = true;
  page.heard.pointerenter();
  page.heard.mousemove({ buttons: 1 });
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 320]);
  page.heard.mousemove({ buttons: 0 });
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 472]);
});

test('the full panel asks for nothing new when it rests', async (t) => {
  const page = world(t);
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  assert.deepEqual(page.asked, [[700, 472]]);
});
