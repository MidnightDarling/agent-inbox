// Folding the panel into its compact row and opening it again, and Clawd's coming and going.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { foldAway, standOrDuck } from '../scripts/fold.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const FULL = 392;
const ROW = 240;

/** The parts that fold, on a stand-in page. The shell is as wide as the full panel, or as its row once folded. */
function parts(t) {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const made = Object.fromEntries(['shell', 'dock', 'bar', 'fold', 'name'].map((name) => [name, document.createElement('div')]));
  const glides = [];
  Object.defineProperty(made.shell, 'offsetWidth', { get: () => (made.shell.classList.contains('small') ? ROW : FULL) });
  made.shell.animate = (frames, timing) => {
    const glide = [frames.map((frame) => frame.width), timing.duration];
    glides.push(glide);
    return { cancel: () => { glide.push('called off'); } };
  };
  // What is just changing its width inside the shell, as the page would report it: [from, to, the class of what changes] in px.
  const changing = [];
  made.shell.getAnimations = () => changing.map(([from, to, kind = 'light']) => (
    { transitionProperty: 'width', effect: { target: { classList: { contains: (name) => name === kind } }, getKeyframes: () => [{ width: `${from}px` }, { width: `${to}px` }] } }
  ));
  made.shell.getAnimations.changing = changing;
  return { made, glides };
}

const classes = (node) => [...node.classes].sort().join(' ');

/** What is folded and what can be used, for a state. */
function folded(made) {
  return {
    shell: classes(made.shell), bar: classes(made.bar), body: classes(made.fold),
    inert: ['bar', 'fold', 'name'].filter((name) => made[name].inert).join(' '),
  };
}

test('compact, the app bar and the views fold away and the name makes room for the row, whatever view was showing', (t) => {
  for (const view of ['inbox', 'usage', 'setup']) {
    const { made } = parts(t);
    foldAway(made, state({ ui: { compact: true, view } }), null);
    assert.deepEqual(folded(made), { shell: 'small tells', bar: 'shut', body: 'shut', inert: 'bar fold name' }, view);
  }
});

test('open, only the setup view folds the app bar away, and the name can be used', (t) => {
  for (const [view, bar] of [['inbox', ''], ['usage', ''], ['setup', 'shut']]) {
    const { made } = parts(t);
    foldAway(made, state({ ui: { view } }), null);
    assert.deepEqual(folded(made), { shell: '', bar, body: '', inert: bar ? 'bar' : '' }, view);
  }
});

test('with no app shown the compact row has nothing to tell, and the name stays', (t) => {
  const { made } = parts(t);
  foldAway(made, state({ ui: { compact: true }, settings: { hidden: { claude: true, gpt: true, hermes: true } } }), null);
  assert.deepEqual(folded(made), { shell: 'small', bar: 'shut', body: 'shut', inert: 'bar fold' });
});

test('folded or opened, the panel glides from the width it had to the width it has, and settles once folded', (t) => {
  const { made, glides } = parts(t);
  const open = state();
  const small = state({ ui: { compact: true } });
  foldAway(made, open, null);
  foldAway(made, small, open);
  assert.deepEqual(glides, [[[`${FULL}px`, `${ROW}px`], 520]], 'folding takes its time');
  assert.ok(made.dock.classList.contains('settle'));
  foldAway(made, open, small);
  assert.deepEqual(glides[1], [[`${ROW}px`, `${FULL}px`], 450], 'opening answers at once');
  assert.ok(!made.dock.classList.contains('settle'), 'an open panel does not settle');
});

test('folded with a window key under the pointer, the panel glides to the width it will have once the keys are lights again', (t) => {
  // The three keys are 24 px each under the pointer and shrink to 7 px while the panel glides.
  const { made, glides } = parts(t);
  made.shell.getAnimations.changing.push([24, 7], [24, 7], [24, 7]);
  foldAway(made, state({ ui: { compact: true } }), state());
  assert.deepEqual(glides, [[[`${FULL}px`, `${ROW - 51}px`], 520]]);
});

test('a badge whose number is just gaining a digit does not change the width the panel glides to', (t) => {
  // A badge lies on its figure and takes no room in the row, however wide it grows.
  const { made, glides } = parts(t);
  made.shell.getAnimations.changing.push([0, 6, 'td']);
  foldAway(made, state({ ui: { compact: true } }), state());
  assert.deepEqual(glides, [[[`${FULL}px`, `${ROW}px`], 520]]);
});

test('turned again before its glide has ended, the panel calls that glide off and starts the new one from where it is', (t) => {
  // A glide that went on would hold the width: the new width would be measured as the one just reached, and nothing would glide.
  const { made, glides } = parts(t);
  const open = state();
  const small = state({ ui: { compact: true } });
  foldAway(made, small, open);
  assert.equal(glides[0].length, 2, 'the first glide runs');
  foldAway(made, open, small);
  assert.deepEqual(glides[0].at(-1), 'called off');
  assert.deepEqual(glides[1], [[`${ROW}px`, `${FULL}px`], 450]);
});

test('nothing glides or settles when the panel is first drawn, drawn again as it is, or changed in another way', (t) => {
  const { made, glides } = parts(t);
  const small = state({ ui: { compact: true } });
  foldAway(made, small, null);
  foldAway(made, small, small);
  foldAway(made, state({ ui: { compact: true, view: 'usage' } }), small);
  assert.deepEqual(glides, []);
  assert.ok(!made.dock.classList.contains('settle'));
});

test('the folded panel gives a little when its keys are spread or gathered, and at no other time', (t) => {
  const { made, glides } = parts(t);
  const dock = () => classes(made.dock);
  const small = state({ ui: { compact: true } });
  const spread = state({ ui: { compact: true, keys: true } });
  foldAway(made, small, state());
  assert.equal(dock(), 'settle');
  foldAway(made, spread, small);
  assert.equal(dock(), 'give', 'the one movement makes way for the other');
  made.dock.classList.remove('give');
  foldAway(made, spread, spread);
  assert.equal(dock(), '');
  foldAway(made, small, spread);
  assert.equal(dock(), 'give');
  foldAway(made, state(), small);
  assert.equal(dock(), '', 'the open panel neither settles nor gives');
  assert.equal(glides.length, 2, 'keys that spread do not start a glide of their own');
});

test('where nothing is to move the panel takes its new width at once', (t) => {
  const { made, glides } = parts(t);
  foldAway(made, state({ ui: { compact: true } }), state(), true);
  assert.deepEqual(glides, []);
  assert.equal(classes(made.shell), 'small tells');
});

test('Clawd leaves the panel that is folded and is back on the one that is opened, unless it was sent away for good', (t) => {
  const { made } = parts(t);
  const perch = made.name;
  const open = state();
  const small = state({ ui: { compact: true } });
  standOrDuck(perch, small, null);
  assert.equal(classes(perch), 'away', 'a panel drawn folded shows no ducking');
  standOrDuck(perch, open, small);
  assert.equal(classes(perch), 'climbs');
  standOrDuck(perch, small, open);
  assert.equal(classes(perch), 'away ducks');
  const gone = { settings: { perch: false } };
  standOrDuck(perch, state({ ...gone, ui: { compact: true } }), state(gone));
  standOrDuck(perch, state(gone), state({ ...gone, ui: { compact: true } }));
  assert.equal(classes(perch), 'away ducks', 'one that was away before and after neither climbs nor ducks again');
});

test('Clawd is away where the setting says so, and ducks or climbs only when the setting was just changed', (t) => {
  const { made } = parts(t);
  const perch = made.name;
  const on = state();
  const off = state({ settings: { perch: false } });
  standOrDuck(perch, off, null);
  assert.equal(classes(perch), 'away', 'a panel that starts without it shows no ducking');
  standOrDuck(perch, off, off);
  assert.equal(classes(perch), 'away');
  standOrDuck(perch, on, off);
  assert.equal(classes(perch), 'climbs');
  standOrDuck(perch, on, on);
  assert.equal(classes(perch), 'climbs');
  standOrDuck(perch, off, on);
  assert.equal(classes(perch), 'away ducks');
});
