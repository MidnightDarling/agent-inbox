// The header is the control rail. The second word of the name is a drum that rolls between
// the views; the window controls are three small lights that grow into keys under the pointer.

import { el, flag, mark, picture, replay, say } from './dom.js';
import { hintDrum } from './drum-hint.js';
import { host } from './host.js';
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

const stroke = 'fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"';
const SIGNS = {
  pin: `<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M5 1.8h5M5.8 1.8v4.6L3.6 9h7.8L9.2 6.4V1.8M7.5 9v4.4" ${stroke}/></svg>`,
  compact: `<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M2 5.2h11M2 9.8h11" ${stroke}/></svg>`,
  putAway: `<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M4.2 4.2l6.6 6.6M10.8 4.2l-6.6 6.6" ${stroke}/></svg>`,
};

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

function light(sign, act) {
  const key = el('button', { type: 'button', class: 'light', on: { click: act } }, picture(SIGNS[sign]));
  const tip = el('span', { class: 'tt below' });
  return { node: el('span', { class: 'tip' }, key, tip), key, tip };
}

function mountLights(lights, store) {
  const pin = light('pin', async () => {
    const wanted = !store.get().ui.pinned;
    store.set((state) => withUi(state, { pinned: wanted }));
    // If the window could not do it, the light goes back to what is true.
    if ((await host.pin(wanted)) === false) store.set((state) => withUi(state, { pinned: !wanted }));
  });
  const compact = light('compact', () => store.set((state) => withUi(state, { compact: !state.ui.compact, openTone: null })));
  const away = light('putAway', () => host.putAway());
  lights.append(pin.node, compact.node, away.node);
  return (state, text) => {
    const { pinned, compact: small } = state.ui;
    mark(lights, 'aria-label', text.windowKeys);
    pin.key.classList.toggle('on', pinned);
    mark(pin.key, 'aria-label', text.pin);
    flag(pin.key, 'aria-pressed', pinned);
    say(pin.tip, pinned ? text.pinOnTip : text.pinOffTip);
    compact.key.classList.toggle('on', small);
    mark(compact.key, 'aria-label', text.compact);
    flag(compact.key, 'aria-pressed', small);
    say(compact.tip, small ? text.expandTip : text.compactTip);
    mark(away.key, 'aria-label', text.putAway);
    say(away.tip, text.putAwayTip);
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
  hintOnArrival(header.closest('.shell'), header.querySelector('.drum'));
  const parts = [mountDrum(header.querySelector('.drum'), store), mountCursor(header.querySelector('.caret'), store),
    mountLights(header.querySelector('.lights'), store)];
  return (state, text) => parts.forEach((update) => update(state, text));
}
