// Where the panel starts: make the state, bring each part to life, and redraw every part
// whenever the state changes.

import { arrival, snapshot } from './data/mock.js';
import { enter, mountFrame } from './frame.js';
import { hosted, keepFitted, watchVisibility } from './host.js';
import { receive } from './model/inbox.js';
import { mountNav } from './nav.js';
import { mountRail } from './rail.js';
import { createStore, withSettings } from './store.js';
import { stringsFor } from './strings.js';
import { mountInbox } from './views/inbox.js';
import { mountSetup } from './views/setup.js';
import { mountUsage } from './views/usage.js';

/** Seconds between two replies of the demonstration. */
const DEMO_PACE = 9;

const now = () => Date.now() / 1000;
const options = new URLSearchParams(location.search);
const inner = (name) => document.querySelector(`#view-${name} .view-in`);

/** Let made-up replies arrive one by one, then stop. */
function demonstrate(store) {
  let index = 0;
  const timer = setInterval(() => {
    const reply = arrival(index++, now());
    if (reply) store.set((state) => receive(state, reply));
    else clearInterval(timer);
  }, DEMO_PACE * 1000);
}

function start() {
  if (hosted()) document.documentElement.dataset.host = 'window';
  // The panel is not connected to the real records yet: it starts from made-up data.
  const first = snapshot(now());
  const store = createStore(options.get('motion') === 'rich' ? withSettings(first, { motion: 'rich' }) : first);
  const parts = [
    mountFrame(document),
    mountRail(document.querySelector('.rail'), store),
    mountNav(document.getElementById('nav'), store),
    mountInbox(inner('inbox'), store, now),
    mountUsage(inner('usage'), store, now),
    mountSetup(inner('setup'), store),
  ];
  const draw = (state, before) => {
    const text = stringsFor(state.settings.language);
    for (const update of parts) update(state, text, before);
  };
  store.subscribe(draw);
  draw(store.get(), null);
  keepFitted(document.getElementById('stage'));
  let entered = false;
  watchVisibility(() => {
    if (!entered) enter(document);
    entered = true;
    // Countdowns and ages are not kept ticking; they are worked out again each time the panel is looked at.
    draw(store.get(), store.get());
  });
  if (options.has('demo')) demonstrate(store);
}

start();
