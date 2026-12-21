// The window keys: keep on top, compact, put away. On the open panel they are three small lights
// that grow into keys under the pointer. On the folded panel they stay three small lights until
// they are pressed: then each light becomes its key where it stands, and the three move apart. A
// press anywhere else, Escape, or the pointer staying off the panel makes them lights again.

import { el, flag, mark, picture, say } from './dom.js';
import { pressOrDrag } from './drag.js';
import { host } from './host.js';
import { withUi } from './store.js';

/** How long, in ms, the pointer may be off the folded panel before its keys are lights again. */
const LINGER = 1400;
/**
 * How long, in ms, the keys take to stand where they belong once the lights were pressed, and a
 * little longer: the last of them starts 60 ms after the first and slides for 520 ms (fold.css).
 * Until then they answer nothing. The key that comes to lie under the pointer puts the panel away,
 * which ends the program, and a second press that was meant for the lights must not reach it
 * while it is still on its way.
 */
const SETTLE = 700;

const stroke = 'fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"';
const SIGNS = {
  pin: `<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M5 1.8h5M5.8 1.8v4.6L3.6 9h7.8L9.2 6.4V1.8M7.5 9v4.4" ${stroke}/></svg>`,
  compact: `<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M2 5.2h11M2 9.8h11" ${stroke}/></svg>`,
  putAway: `<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M4.2 4.2l6.6 6.6M10.8 4.2l-6.6 6.6" ${stroke}/></svg>`,
};

/**
 * One key. `ready()` says whether it answers a press yet. A press of the pointer counts by when it
 * began, not by when it was let go: one that began before the keys stood is not answered, however
 * long it is held. A press from the keyboard has no beginning of its own (its click says so with a
 * `detail` of 0) and counts by `ready()` alone: what was noted of a pointer's press that was given
 * up outside the key must not be taken for it.
 */
function light(sign, act, ready) {
  let early = false;
  const press = (event) => {
    const held = early && event.detail !== 0;
    early = false;
    if (!held && ready()) act();
  };
  const key = el('button', { type: 'button', class: 'light', on: { mousedown: () => { early = !ready(); }, click: press } }, picture(SIGNS[sign]));
  const tip = el('span', { class: 'tt below' });
  return { node: el('span', { class: 'tip' }, key, tip), key, tip };
}

const gathered = (state) => (state.ui.keys ? withUi(state, { keys: false }) : state);

/** Make the keys lights again on a press anywhere but on them, on Escape, and once the pointer has stayed off `panel`. */
function gatherAgain(lights, store, panel) {
  let leaving = 0;
  document.addEventListener('click', (event) => { if (!lights.contains(event.target)) store.set(gathered); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') store.set(gathered); });
  panel.addEventListener('mouseleave', () => { leaving = setTimeout(() => store.set(gathered), LINGER); });
  panel.addEventListener('mouseenter', () => clearTimeout(leaving));
}

/** The three keys. `ready()` says whether they answer a press yet. */
function mountThree(store, ready) {
  const pin = light('pin', async () => {
    const wanted = !store.get().ui.pinned;
    store.set((state) => withUi(state, { pinned: wanted }));
    // If the window could not do it, the light goes back to what is true.
    if ((await host.pin(wanted)) === false) store.set((state) => withUi(state, { pinned: !wanted }));
  }, ready);
  const compact = light('compact', () => store.set((state) => withUi(state, { compact: !state.ui.compact, keys: false, openTone: null })), ready);
  const away = light('putAway', () => host.putAway(), ready);
  // --j is a key's place among the three: the styles let them leave and come back one after the other.
  [pin, compact, away].forEach((key, at) => key.node.style.setProperty('--j', at));
  const update = ({ ui: { pinned, compact: small } }, text) => {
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
  return { nodes: [pin.node, compact.node, away.node], update };
}

/**
 * Bring the window keys to life. `panel` is the panel they sit on and `now()` the time in ms.
 * Returns the function that redraws them for a state.
 */
export function mountKeys(lights, store, panel, now = () => performance.now()) {
  let pressed = -Infinity;
  const three = mountThree(store, () => now() - pressed >= SETTLE);
  // The folded panel's three lights are pressed as one: this lies over them, unseen, and takes the press.
  const cover = el('button', { type: 'button', class: 'gather' });
  // Held and moved, it drags the window, like the figures beside it.
  pressOrDrag(cover, () => {
    pressed = now();
    store.set((state) => withUi(state, { keys: true }));
  });
  lights.append(...three.nodes, cover);
  gatherAgain(lights, store, panel);
  return (state, text) => {
    const small = state.ui.compact;
    const spread = small && state.ui.keys;
    mark(lights, 'aria-label', text.windowKeys);
    three.update(state, text);
    // Pressed, the lights are keys without waiting for the pointer.
    lights.classList.toggle('held', spread);
    lights.classList.toggle('spread', spread);
    for (const node of three.nodes) node.inert = small && !spread;
    cover.inert = !small || spread;
    mark(cover, 'aria-label', text.windowKeys);
    mark(cover, 'title', text.windowKeys);
    flag(cover, 'aria-expanded', spread);
  };
}
