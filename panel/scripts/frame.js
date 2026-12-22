// The parts of the panel that belong to no single view: which view is showing, what is
// folded away, the motion setting, and Clawd on the top edge, where the user wants it there.

import { mark, replay } from './dom.js';
import { showDrum } from './drum-hint.js';
import { foldAway, standOrDuck } from './fold.js';
import { host } from './host.js';
import { arrivals } from './model/inbox.js';
import { VIEWS } from './rail.js';

/** How long, in ms, the usage view keeps the class that plays its entrance. */
const ENTRANCE = 2400;

const arrivedFrom = (app, state, before) => {
  const fresh = arrivals(state, before);
  return state.replies.some((reply) => reply.app === app && fresh.has(reply.id));
};

/** Returns the function that redraws the frame for a state, given the state before it. */
export function mountFrame(page) {
  const root = page.documentElement;
  const perch = page.querySelector('.perch');
  const folding = { shell: page.getElementById('shell'), dock: page.querySelector('.dock'), name: page.querySelector('.name') };
  folding.bar = page.getElementById('nav-wrap');
  folding.fold = page.getElementById('fold');
  folding.rail = page.querySelector('.rail');
  folding.tally = page.getElementById('tally');
  const views = VIEWS.map((name) => page.getElementById(`view-${name}`));
  let leaving = 0;
  // Where the system asks for reduced motion the panel takes its new width at once.
  const still = page.defaultView.matchMedia('(prefers-reduced-motion: reduce)');
  // The figure on the box is the way into the hall.
  perch.addEventListener('click', () => host.hall());
  return (state, text, before) => {
    const current = VIEWS.indexOf(state.ui.view);
    root.lang = state.settings.language;
    root.dataset.motion = state.settings.motion;
    mark(perch, 'aria-label', text.hall);
    mark(perch, 'title', text.hall);
    views.forEach((view, index) => {
      view.classList.toggle('on', index === current);
      view.inert = index !== current;
      // A view that is not showing waits on the side it will come in from.
      view.style.setProperty('--side', index < current ? -1 : 1);
    });
    foldAway(folding, state, before, still.matches);
    standOrDuck(perch, state, before);
    if (!before) return;
    if (state.ui.view === 'usage' && before.ui.view !== 'usage') {
      const usage = views[VIEWS.indexOf('usage')];
      replay(usage, 'enter');
      clearTimeout(leaving);
      leaving = setTimeout(() => usage.classList.remove('enter'), ENTRANCE);
    }
    if (!state.settings.hidden.claude && arrivedFrom('claude', state, before)) replay(perch, 'hop');
  };
}

/** Play the panel's entrance. Call it when the page first comes on screen. */
export function enter(page) {
  page.getElementById('shell').classList.add('rise');
  // The drum comes on screen open, so the other words are seen once, and is one line again a few
  // seconds later. Where motion is to be reduced it neither opens nor rolls: it is simply there.
  const drum = page.querySelector('.drum');
  if (showDrum(drum, false)) {
    // The class is taken off once the drum has settled, so that nothing later can set it rolling again.
    drum.classList.add('settle');
    drum.addEventListener('animationend', (event) => {
      if (event.animationName === 'drum-settle') drum.classList.remove('settle');
    });
  }
  page.querySelector('.perch').classList.add('peek');
}
