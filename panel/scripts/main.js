// Where the panel starts: get the state, bring each part to life, and redraw every part
// whenever the state changes.

import { adopt, records, settings as settingsIn } from './data/adopt.js';
import { settingsKeeper } from './data/keeping.js';
import { arrival, snapshot } from './data/mock.js';
import { firstState, pendingReads } from './data/source.js';
import { enter, mountFrame } from './frame.js';
import { host, hosted, keepFitted, ready, watchVisibility } from './host.js';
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
/** How long, in ms, the settings rest before they are saved, so a dragged level is saved once. */
const SAVE_REST = 250;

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

// The window hands over a new snapshot whenever the records change. One that arrives before
// the panel is ready for it is kept, so it is not lost.
let waiting = null;
window.agentInbox = { receive: (raw) => { waiting = raw; } };

/**
 * Keep the window's records in step with what is done on the page (replies read here, settings
 * changed), and take over the snapshots it hands over. `whole` is false while the settings
 * are still to come, because the first snapshot could not be had.
 */
function keep(store, whole) {
  let resting = 0;
  let complete = whole;
  const reads = pendingReads();
  const keeper = settingsKeeper({
    save: async (made) => {
      const kept = await host.save(made);
      return kept ? settingsIn(kept) : false;
    },
    current: () => store.get().settings,
    show: (settings) => store.set((state) => withSettings(state, settings)),
  });
  if (whole) keeper.given(store.get().settings);
  store.subscribe((state, before) => {
    if (state.replies !== before.replies) {
      const unread = new Set(before.replies.filter((reply) => reply.unread).map((reply) => reply.id));
      for (const reply of state.replies) {
        if (reply.unread || !unread.has(reply.id)) continue;
        reads.add(reply.id);
        host.read(reply.id);
      }
    }
    if (complete && state.settings !== before.settings) {
      clearTimeout(resting);
      resting = setTimeout(keeper.keep, SAVE_REST);
    }
  });
  const receive = (raw) => store.set((state) => {
    // What is being done on the page (an open reply, a setting being changed) is left alone.
    const next = complete ? { ...state, ...records(raw) } : { ...adopt(raw), ui: state.ui };
    if (!complete) keeper.given(next.settings);
    complete = true;
    return { ...next, replies: reads.over(next.replies) };
  });
  window.agentInbox = { receive };
  if (waiting) receive(waiting);
}

async function start() {
  if (hosted()) document.documentElement.dataset.host = 'window';
  const { state: first, live, whole } = await firstState({
    hosted: hosted(), mock: options.has('mock'), ready, snapshot: host.snapshot, madeUp: () => snapshot(now()),
  });
  // Starting in rich motion is for looking at made-up data; with the real records the saved setting stands.
  const store = createStore(!live && options.get('motion') === 'rich' ? withSettings(first, { motion: 'rich' }) : first);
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
  if (live) keep(store, whole);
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
