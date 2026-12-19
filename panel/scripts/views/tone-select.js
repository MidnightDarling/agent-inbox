// Choosing an app's sound: a glass trigger that shows the sound's shape and name, and a
// drawer of all the sounds where the chosen row is a raised card with a white check key.

import { el, flag, mark, picture, replay, say } from '../dom.js';
import { bars, offered, toneOf } from '../model/tones.js';
import { withSettings, withUi } from '../store.js';

const CHEVRON = '<svg aria-hidden="true" class="chev" width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const CHECK = '<svg width="13" height="13" viewBox="0 0 14 14"><path d="M3 7.4l2.7 2.7L11 4.6" fill="none" stroke="#0b0b0b" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
/** How long, in ms, the drawer stays open after a choice, so the card can be seen landing. */
const LINGER = 620;

function signal(tone) {
  const node = el('span', { class: 'sig', 'aria-hidden': 'true' });
  const draw = (next) => node.replaceChildren(...bars(next).map((height, at) => {
    const bar = el('span', { class: 'bar' });
    bar.style.height = `${height}px`;
    bar.style.animationDelay = `${(at * 0.022).toFixed(3)}s`;
    return bar;
  }));
  draw(tone);
  return { node, draw };
}

function option(tone, at, list, pick) {
  const name = el('span');
  const node = el('button', { type: 'button', class: 'opt', role: 'option', on: {
    click: () => pick(tone),
    mouseenter: () => {
      list.style.setProperty('--over', at);
      list.classList.toggle('hovering', !node.classList.contains('on'));
    },
  } }, name, signal(tone).node);
  node.style.setProperty('--row', at);
  return { node, name, tone };
}

/**
 * Make the sound chooser for one app. `up` opens the drawer over the trigger instead of
 * under it. Returns the node and the function that redraws it for a state.
 */
export function toneSelect(app, up, store) {
  const shape = signal('off');
  const name = el('span', { class: 'trig-name' });
  const shut = () => store.set((state) => (state.ui.openTone === app.id ? withUi(state, { openTone: null }) : state));
  let lingering = 0;
  const trigger = el('button', { type: 'button', class: 'trig', 'aria-haspopup': 'listbox', on: { click: (event) => {
    event.stopPropagation();
    clearTimeout(lingering);
    store.set((state) => withUi(state, { openTone: state.ui.openTone === app.id ? null : app.id }));
  } } }, shape.node, name, picture(CHEVRON));
  const tick = el('span', { class: 'tick' }, picture(CHECK));
  const list = el('div', { class: 'olist' }, el('span', { class: 'ohov', 'aria-hidden': 'true' }), el('span', { class: 'ocard', 'aria-hidden': 'true' }, tick));
  const pick = (tone) => {
    store.set((state) => withSettings(state, { tones: { ...state.settings.tones, [app.id]: tone } }));
    clearTimeout(lingering);
    lingering = setTimeout(shut, LINGER);
  };
  // Which sounds exist does not change while the panel runs.
  const tones = offered(store.get());
  const options = tones.map((tone, at) => option(tone, at, list, pick));
  list.append(...options.map((entry) => entry.node));
  const drawer = el('div', { class: up ? 'drawer up' : 'drawer', role: 'listbox', on: {
    click: (event) => event.stopPropagation(),
    mouseleave: () => list.classList.remove('hovering'),
  } }, list);
  let shown = null;
  const update = (state, text, enabled) => {
    const tone = toneOf(state, app.id);
    const open = state.ui.openTone === app.id;
    const label = text.toneOf(app.name, text.tones[tone]);
    if (shown !== null && shown !== tone) {
      shape.draw(tone);
      replay(shape.node, 'play');
      replay(tick, 'land');
    } else if (shown === null) shape.draw(tone);
    shown = tone;
    say(name, text.tones[tone]);
    trigger.classList.toggle('open', open);
    trigger.classList.toggle('muted', !enabled);
    flag(trigger, 'aria-expanded', open);
    mark(trigger, 'aria-label', label);
    drawer.classList.toggle('open', open);
    // Focus must not be left on a row of a list that has shut.
    if (!open && drawer.contains(document.activeElement)) trigger.focus();
    drawer.inert = !open;
    mark(drawer, 'aria-label', label);
    list.style.setProperty('--at', Math.max(0, tones.indexOf(tone)));
    options.forEach((entry) => {
      entry.node.classList.toggle('on', entry.tone === tone);
      mark(entry.node, 'aria-selected', entry.tone === tone);
      say(entry.name, text.tones[entry.tone]);
    });
  };
  return { node: el('span', { class: 'sel' }, trigger, drawer), update };
}
