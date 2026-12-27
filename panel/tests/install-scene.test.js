// How the installer's page ends, played through on a page made up of nothing but what the scene asks for. Nothing is drawn.

import assert from 'node:assert/strict';
import { test } from 'node:test';

const FRAME = 16;
/** Answers whatever it is asked with something that is there, as a canvas's pen or the graphics processor would. */
const mute = (more = {}) => new Proxy(more, { get: (own, name) => (name in own ? own[name] : () => mute()), set: () => true });
const pens = { webgl2: () => mute(), '2d': () => mute({ getImageData: (x, y, wide, tall) => ({ data: new Uint8ClampedArray(wide * tall * 4).fill(255) }) }) };

/** The scene once it is seen, with a page whose time the test turns on by hand and a window that notes what it is told. */
async function played(t, install = async () => ({ installed: true })) {
  const node = () => Object.assign(new EventTarget(), {
    style: {}, classList: { add() {}, remove() {} }, hidden: true, setPointerCapture() {}, focus() {}, remove() {}, append() {},
    animate: () => ({ finished: Promise.resolve() }), getContext: (kind) => pens[kind](),
  });
  const parts = {};
  const waiting = [];
  const made = {
    innerWidth: 1440, innerHeight: 900, window: Object.assign(new EventTarget(), { devicePixelRatio: 1 }),
    document: Object.assign(node(), { body: node(), createElement: node, getElementById: (id) => (parts[id] ??= node()) }),
    requestAnimationFrame: (act) => waiting.push(act),
  };
  const before = Object.fromEntries(Object.keys(made).map((name) => [name, globalThis[name]]));
  Object.assign(globalThis, made);
  t.after(() => Object.assign(globalThis, before));
  t.mock.timers.enable({ apis: ['setTimeout'] });
  // The page listens to the pointer from the moment it is loaded, so every play loads its own.
  const { play } = await import(`../install/scene.js?${t.name}`);
  const told = [];
  const leave = play({ text: { kept: 'kept' }, calm: false, api: { here() {}, install, done: (...more) => told.push(['done', ...more]) } });
  let now = performance.now();
  /** Let `s` seconds go by, a frame at a time. */
  const pass = async (s) => {
    for (const until = now + s * 1000; now < until;) {
      now += FRAME;
      waiting.splice(0).forEach((act) => act(now));
      t.mock.timers.tick(FRAME);
      await Promise.resolve();
    }
  };
  const bring = () => parts.app.dispatchEvent(Object.assign(new Event('keydown', { cancelable: true }), { key: 'Enter' }));
  return { told, leave, pass, bring, figure: parts.figure };
}

test('whoever leaves before anything was installed is gone at once', async (t) => {
  const { told, leave, pass } = await played(t);
  await pass(2);
  leave();
  await pass(.1);
  assert.equal(told.length, 1);
});

test('once the app is in, a press beside the figure or Escape cuts nothing short', async (t) => {
  const { told, leave, pass, bring, figure } = await played(t);
  await pass(2);
  bring();
  await pass(2.6);
  leave();
  await pass(.5);
  assert.deepEqual(told, [], 'the figure was still on its way');
  await pass(2);
  assert.equal(figure.hidden, false);
  leave();
  await pass(.5);
  assert.deepEqual(told, [], 'the figure had not leapt yet');
  await pass(2);
  assert.equal(told.length, 1);
});

test('an app that was refused can still be left alone', async (t) => {
  const { told, leave, pass, bring } = await played(t, async () => ({ installed: false, why: 'kept' }));
  await pass(2);
  bring();
  await pass(2);
  leave();
  await pass(.1);
  assert.equal(told.length, 1);
});
