// The window follows the panel: as tall as the stage, and cropped to the folded panel once it rests.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { host, keepFitted, windowSize } from '../scripts/host.js';

const MARGIN = 40;
/** The stage is always the full panel with its margin; the panel hangs from its right end. */
const stageBox = (height) => ({ width: 472, height, right: 472 });
const panelBox = (width) => ({ left: 472 - MARGIN - width });

test('at rest the window is cropped at its left to the panel and the margin around it', () => {
  assert.deepEqual(windowSize(stageBox(124), panelBox(240), MARGIN, false), { height: 124, width: 320, panel: 240 });
  assert.deepEqual(windowSize(stageBox(124), panelBox(240.4), MARGIN, false), { height: 124, width: 321, panel: 241 });
});

test('while it is kept wide, and for the full panel, the window has the whole width', () => {
  assert.deepEqual(windowSize(stageBox(124), panelBox(240), MARGIN, true), { height: 124, width: 472, panel: 240 });
  assert.deepEqual(windowSize(stageBox(700.2), panelBox(392), MARGIN, false), { height: 701, width: 472, panel: 392 });
});

/** A page with a stage and a panel of a given width, and a window that notes every size it is asked for. */
function world(t) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const made = { width: 392, height: 700, asked: [], panels: [], heard: {}, observed: [], over: false };
  const part = (box, listen) => ({ getBoundingClientRect: box, addEventListener: listen, matches: () => made.over });
  made.stage = part(() => stageBox(made.height));
  made.panel = part(() => panelBox(made.width), (name, listener) => { made.heard[name] = listener; });
  globalThis.ResizeObserver = class { constructor(listener) { made.resized = listener; } observe(node) { made.observed.push(node); } };
  globalThis.getComputedStyle = () => ({ paddingLeft: `${MARGIN}px` });
  globalThis.window = { innerWidth: 472, addEventListener: (name, listener) => { made.heard[`window ${name}`] = listener; } };
  t.mock.method(host, 'fit', async (height, width, panel) => {
    made.asked.push([height, width]);
    made.panels.push(panel);
    // `answers` holds what the window says to the next requests, where it is not simply yes.
    if (made.answers?.length) return made.answers.shift();
    const wait = made.slow;
    made.slow = null;
    // A slow request may reach the window before its answer reaches the page: `early` says so.
    if (!wait || made.early) globalThis.window.innerWidth = width;
    if (wait) await wait;
    globalThis.window.innerWidth = width;
    return true;
  });
  t.after(() => { delete globalThis.ResizeObserver; delete globalThis.getComputedStyle; delete globalThis.window; });
  made.settle = async () => { for (let turn = 0; turn < 5; turn++) await Promise.resolve(); };
  made.rest = async () => { t.mock.timers.tick(600); await made.settle(); };
  made.dwell = async () => { t.mock.timers.tick(150); await made.settle(); };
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

test('with the pointer on the panel the window is whole after a moment, so the explanations beside the keys have room', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  page.over = true;
  page.heard.pointerenter();
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 320], 'not at once: the pointer may have come to take hold');
  await page.dwell();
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
  await page.dwell();
  page.over = false;
  page.width = 275;
  page.resized();
  await page.rest();
  assert.deepEqual(page.asked.at(-1), [124, 355]);
});

test('a pointer that comes onto the folded panel and takes hold at once finds no widening on its way', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  const before = page.asked.length;
  page.over = true;
  page.heard.pointerenter();
  page.heard.mousedown();
  await page.dwell();
  await page.rest();
  assert.equal(page.asked.length, before, 'held: nothing is asked of the window');
  page.heard['window mouseup']();
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 472], 'let go: the window widens for the pointer that is on it');
});

test('a widening that was already on its way when the panel was taken hold of is undone as soon as it has arrived', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  // The window takes its time over the next request, as a real one does.
  let arrive = null;
  page.slow = new Promise((done) => { arrive = done; });
  page.over = true;
  page.heard.pointerenter();
  await page.dwell();
  assert.deepEqual(page.asked.at(-1), [124, 472], 'on its way');
  page.heard.mousedown();
  arrive();
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 320], 'back to the width it had when the pointer took hold');
});

test('a widening that had reached the window, though not yet the page, when the pointer took hold is kept while it holds', async (t) => {
  // The pointer's place is counted in the window as it is: cropping it back would make it jump just the same.
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  let arrive = null;
  page.slow = new Promise((done) => { arrive = done; });
  page.early = true;
  page.over = true;
  page.heard.pointerenter();
  await page.dwell();
  const asked = page.asked.length;
  page.heard.mousedown();
  arrive();
  await page.settle();
  await page.rest();
  assert.equal(page.asked.length, asked, 'the window is left as wide as it was when the pointer took hold');
  assert.deepEqual(page.asked.at(-1), [124, 472]);
});

test('a letting go that was never heard is noticed when the pointer next moves with no button down', async (t) => {
  const page = world(t);
  Object.assign(page, { width: 240, height: 124 });
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  page.over = true;
  page.heard.pointerenter();
  page.heard.mousedown();
  page.heard.mousemove({ buttons: 1 });
  await page.dwell();
  assert.deepEqual(page.asked.at(-1), [124, 320]);
  page.heard.mousemove({ buttons: 0 });
  await page.settle();
  assert.deepEqual(page.asked.at(-1), [124, 472]);
});

test('the window is told how wide the panel itself is, also when nothing else about its size changes', async (t) => {
  // A window that keeps its panel on the screen has to know the panel's width while the window is still whole.
  const page = world(t);
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.settle();
  page.width = 300;
  page.resized();
  await page.settle();
  assert.deepEqual(page.asked, [[700, 472], [700, 472]]);
  assert.deepEqual(page.panels, [392, 300]);
});

test('a window that will not change its width just now is asked again until it does', async (t) => {
  // It refuses while the pointer's button is down, and that may be a button the page knows nothing of.
  const page = world(t);
  page.answers = [false, false];
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.settle();
  assert.equal(page.asked.length, 1);
  t.mock.timers.tick(249);
  await page.settle();
  assert.equal(page.asked.length, 1, 'not before a moment has passed');
  t.mock.timers.tick(1);
  await page.settle();
  assert.equal(page.asked.length, 2, 'asked again, refused again');
  t.mock.timers.tick(250);
  await page.settle();
  assert.deepEqual(page.asked, [[700, 472], [700, 472], [700, 472]]);
  t.mock.timers.tick(2000);
  await page.settle();
  assert.equal(page.asked.length, 3, 'once it has given the size, it is left alone');
});

test('a window that refused a size is asked again even for the size it was last known to have', async (t) => {
  // Refusing a width it still gives the height: the page can no longer take the window to be as it last answered.
  const page = world(t);
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.settle();
  page.answers = [false];
  page.height = 500;
  page.resized();
  await page.settle();
  page.height = 700;
  page.resized();
  await page.settle();
  assert.deepEqual(page.asked, [[700, 472], [500, 472], [700, 472]]);
  t.mock.timers.tick(2000);
  await page.settle();
  assert.equal(page.asked.length, 3, 'given, it is left alone');
});

test('a page with no window to ask does not keep asking', async (t) => {
  const page = world(t);
  page.answers = [null];
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.settle();
  t.mock.timers.tick(5000);
  await page.settle();
  assert.equal(page.asked.length, 2, 'once when it changed size, once when it came to rest');
});

test('the full panel asks for nothing new when it rests', async (t) => {
  const page = world(t);
  keepFitted(page.stage, page.panel);
  page.resized();
  await page.rest();
  assert.deepEqual(page.asked, [[700, 472]]);
});
