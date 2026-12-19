// The parts of the panel that belong to no single view: which view is showing, what is
// folded away, the motion setting, and Clawd on the top edge.

import { replay } from './dom.js';
import { VIEWS } from './rail.js';

/** How long, in ms, the usage view keeps the class that plays its entrance. */
const ENTRANCE = 2400;

const arrivedFrom = (app, state, before) => {
  const known = new Set(before.replies.map((reply) => reply.id));
  return state.replies.some((reply) => reply.app === app && !known.has(reply.id));
};

/** Returns the function that redraws the frame for a state, given the state before it. */
export function mountFrame(page) {
  const root = page.documentElement;
  const perch = page.querySelector('.perch');
  const bar = page.getElementById('nav-wrap');
  const fold = page.getElementById('fold');
  const views = VIEWS.map((name) => page.getElementById(`view-${name}`));
  let leaving = 0;
  return (state, text, before) => {
    const current = VIEWS.indexOf(state.ui.view);
    root.lang = state.settings.language;
    root.dataset.motion = state.settings.motion;
    views.forEach((view, index) => {
      view.classList.toggle('on', index === current);
      view.inert = index !== current;
      // A view that is not showing waits on the side it will come in from.
      view.style.setProperty('--side', index < current ? -1 : 1);
    });
    bar.classList.toggle('shut', state.ui.view === 'setup');
    bar.inert = state.ui.view === 'setup';
    fold.classList.toggle('shut', state.ui.compact);
    fold.inert = state.ui.compact;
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
  page.querySelector('.perch').classList.add('peek');
}
