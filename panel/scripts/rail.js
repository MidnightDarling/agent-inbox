// The header is the control rail. The second word of the name is a drum that rolls between
// the views; the window keys beside it are in keys.js.

import { el, mark, replay } from './dom.js';
import { hintDrum } from './drum-hint.js';
import { mountKeys } from './keys.js';
import { drumSlot } from './model/inbox.js';
import { withUi } from './store.js';

/** The views in the order they sit on the drum. */
export const VIEWS = ['inbox', 'usage', 'setup'];
const WORDS = { inbox: 'INBOX', usage: 'USAGE', setup: 'SETUP' };
const LINES = { '-1': 'above', 0: 'here', 1: 'below' };
/** A wheel has to rest this long, in ms, before it rolls the drum again. */
const WHEEL_REST = 260;
/** Wheel movement smaller than this, in px, is taken for a tremble. */
const WHEEL_MIN = 4;

/** Show the view `steps` places further round the drum. */
const turn = (store, steps) => store.set((state) => {
  const next = VIEWS[(VIEWS.indexOf(state.ui.view) + steps + VIEWS.length) % VIEWS.length];
  return withUi(state, { view: next, openTone: null });
});

function mountDrum(drum, store) {
  const pane = drum.querySelector('.dstrip');
  const words = VIEWS.map((view, index) => {
    // The showing word leads on to the next view; a neighbour brings its own.
    const pick = () => {
      const current = VIEWS.indexOf(store.get().ui.view);
      turn(store, index === current ? 1 : index - current);
    };
    return el('button', { type: 'button', class: 'dw', text: WORDS[view], on: { click: pick } });
  });
  pane.append(...words);
  let last = -WHEEL_REST;
  drum.addEventListener('wheel', (event) => {
    event.preventDefault();
    // One flick of a trackpad sends a long tail of movement: only the first of it turns the drum.
    const rested = event.timeStamp - last >= WHEEL_REST;
    last = event.timeStamp;
    if (rested && Math.abs(event.deltaY) >= WHEEL_MIN) turn(store, event.deltaY > 0 ? 1 : -1);
  }, { passive: false });
  drum.addEventListener('keydown', (event) => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    turn(store, event.key === 'ArrowDown' ? 1 : -1);
  });
  return (state, text) => {
    const current = VIEWS.indexOf(state.ui.view);
    mark(drum, 'aria-label', text.switchView);
    words.forEach((word, index) => {
      const line = drumSlot(index, current, VIEWS.length);
      const before = word.dataset.line === undefined ? line : Number(word.dataset.line);
      word.dataset.line = line;
      for (const name of Object.values(LINES)) word.classList.toggle(name, name === LINES[line]);
      // A word that would cross the whole window goes round the back instead.
      if (Math.abs(line - before) > 1) replay(word, 'round');
      mark(word, 'aria-current', line === 0);
    });
  };
}

/**
 * The cursor after the name is cut into one mark per view: the lit one says which view is showing, and a press on
 * one goes to its view. The words on the drum say the same to a screen reader and the keyboard, so the marks leave
 * those to them.
 */
function mountCursor(cursor, store) {
  const go = (view) => store.set((state) => (state.ui.view === view ? state : withUi(state, { view, openTone: null })));
  const segments = VIEWS.map((view) => el('button', { type: 'button', tabindex: '-1', title: WORDS[view], on: { click: () => go(view) } }, el('i')));
  cursor.append(...segments);
  return (state) => segments.forEach((segment, index) => segment.classList.toggle('on', index === VIEWS.indexOf(state.ui.view)));
}

/** When the pointer comes onto the panel the drum hints that it can be turned. */
function hintOnArrival(panel, drum) {
  panel.addEventListener('mouseenter', () => hintDrum(drum));
}

/** Bring the header to life. Returns the function that redraws it for a state. */
export function mountRail(header, store) {
  const panel = header.closest('.shell');
  hintOnArrival(panel, header.querySelector('.drum'));
  const parts = [mountDrum(header.querySelector('.drum'), store), mountCursor(header.querySelector('.caret'), store),
    mountKeys(header.querySelector('.lights'), store, panel)];
  return (state, text) => parts.forEach((update) => update(state, text));
}
