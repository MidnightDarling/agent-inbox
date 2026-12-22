// Folding the panel into its compact row and opening it again, and Clawd's coming and going.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { foldAway, standOrDuck } from '../scripts/fold.js';
import { state } from './helpers.js';
import { page } from './standin.js';

/** The parts that fold, on a stand-in page. */
function parts(t) {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  return Object.fromEntries(['shell', 'dock', 'rail', 'tally', 'bar', 'fold', 'name'].map((name) => [name, document.createElement('div')]));
}

const classes = (node) => [...node.classes].sort().join(' ');

/** Stands in for fold-move.js: notes what it is asked and what the shell looks like in that moment. */
function mover(made) {
  const asked = [];
  const note = (what) => (_, folding, begun) => { asked.push([what, folding ? 'fold' : 'open', classes(made.shell), ...(begun ? [begun.number] : [])]); return { number: asked.length }; };
  return { asked, begin: note('begin'), carryOut: note('carry out'), rest: () => { asked.push(['rest', classes(made.shell)]); } };
}

/** Until what was put off to the end of the turn has been done. */
const drawn = () => new Promise((done) => { setTimeout(done, 0); });

/** What is folded and what can be used, for a state. */
function folded(made) {
  return {
    shell: classes(made.shell), bar: classes(made.bar), body: classes(made.fold),
    inert: ['bar', 'fold', 'name'].filter((name) => made[name].inert).join(' '),
  };
}

test('compact, the app bar and the views fold away and the name makes room for the row, whatever view was showing', (t) => {
  for (const view of ['inbox', 'usage', 'setup']) {
    const made = parts(t);
    foldAway(made, state({ ui: { compact: true, view } }), null);
    assert.deepEqual(folded(made), { shell: 'small tells', bar: 'shut', body: 'shut', inert: 'bar fold name' }, view);
  }
});

test('open, only the setup view folds the app bar away, and the name can be used', (t) => {
  for (const [view, bar] of [['inbox', ''], ['usage', ''], ['setup', 'shut']]) {
    const made = parts(t);
    foldAway(made, state({ ui: { view } }), null);
    assert.deepEqual(folded(made), { shell: '', bar, body: '', inert: bar ? 'bar' : '' }, view);
  }
});

test('with no app shown the compact row has nothing to tell, and the name stays', (t) => {
  const made = parts(t);
  foldAway(made, state({ ui: { compact: true }, settings: { hidden: { claude: true, gpt: true, hermes: true } } }), null);
  assert.deepEqual(folded(made), { shell: 'small', bar: 'shut', body: 'shut', inert: 'bar fold' });
});

test('folded or opened, the panel is looked at before it takes its new shape and moved once the page is drawn in it', async (t) => {
  const made = parts(t);
  const move = mover(made);
  const [open, small] = [state(), state({ ui: { compact: true } })];
  foldAway(made, open, null, false, move);
  foldAway(made, small, open, false, move);
  assert.deepEqual(move.asked, [['begin', 'fold', '']], 'the rest of the page is not drawn yet');
  await drawn();
  // While it moves the script moves everything: the styles are told by a class of its own (fold-move.css).
  assert.deepEqual(move.asked[1], ['carry out', 'fold', 'small tells turning', 1]);
  made.shell.classList.remove('turning');
  foldAway(made, open, small, false, move);
  await drawn();
  assert.deepEqual(move.asked.slice(2), [['begin', 'open', 'small tells'], ['carry out', 'open', 'turning', 3]]);
});

test('folded and opened again before the page is drawn, only the last of the two is carried out', async (t) => {
  const made = parts(t);
  const move = mover(made);
  const [open, small] = [state(), state({ ui: { compact: true } })];
  foldAway(made, small, open, false, move);
  foldAway(made, open, small, false, move);
  await drawn();
  assert.deepEqual(move.asked.map(([what, way]) => `${what} ${way}`), ['begin fold', 'begin open', 'carry out open']);
});

test('nothing moves when the panel is first drawn, drawn again as it is, or changed in another way', async (t) => {
  const made = parts(t);
  const move = mover(made);
  const small = state({ ui: { compact: true } });
  foldAway(made, small, null, false, move);
  foldAway(made, small, small, false, move);
  foldAway(made, state({ ui: { compact: true, pinned: false } }), small, false, move);
  await drawn();
  assert.deepEqual(move.asked, []);
  assert.equal(classes(made.shell), 'small tells');
});

test('whoever goes on to something else while the panel still turns finds it at rest, and what they pressed goes on from there', (t) => {
  const made = parts(t);
  const move = mover(made);
  const shows = { view: 'usage', app: 'gpt', keys: true, openReply: 'c1', openUsage: 'gpt', openTone: 'gpt' };
  for (const [name, value] of Object.entries(shows)) {
    const before = state({ ui: { compact: name === 'keys' } });
    foldAway(made, { ...before, ui: { ...before.ui, [name]: value } }, before, false, move);
    assert.deepEqual(move.asked.splice(0).map(([what]) => what), ['rest'], name);
  }
  // New records are no press: a reply that arrives does not cut the fold short.
  foldAway(made, { ...state(), ui: { ...state().ui } }, state(), false, move);
  assert.deepEqual(move.asked, []);
});

test('the folded panel gives a little when its keys are spread or gathered, and at no other time', (t) => {
  const made = parts(t);
  const move = mover(made);
  const go = (next, before) => { foldAway(made, next, before, false, move); return classes(made.dock); };
  const [open, small, spread] = [state(), state({ ui: { compact: true } }), state({ ui: { compact: true, keys: true } })];
  assert.equal(go(small, open), '', 'how the fold lands is part of the fold');
  assert.equal(go(spread, small), 'give');
  made.dock.classList.remove('give');
  assert.equal(go(spread, spread), '');
  assert.equal(go(small, spread), 'give');
  assert.equal(go(open, small), '', 'the open panel does not give');
});

test('where nothing is to move the panel takes its new shape at once', async (t) => {
  const made = parts(t);
  const move = mover(made);
  foldAway(made, state({ ui: { compact: true } }), state(), true, move);
  await drawn();
  assert.deepEqual(move.asked, []);
  assert.equal(classes(made.shell), 'small tells');
});

test('Clawd leaves the panel that is folded and is back on the one that is opened, unless it was sent away for good', (t) => {
  const made = parts(t);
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
  const made = parts(t);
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
