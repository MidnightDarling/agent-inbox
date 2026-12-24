// Where the panel starts: get the state, bring each part to life, and redraw every part
// whenever the state changes.

import { asked } from './asked.js';
import { arrival, snapshot } from './data/mock.js';
import { working } from './data/mock-way.js';
import { firstState, whatWaits } from './data/source.js';
import { inStep } from './data/step.js';
import { enter, mountFrame } from './frame.js';
import { host, hosted, keepFitted, ready, watchVisibility } from './host.js';
import { atWork, receive } from './model/inbox.js';
import { mountNav } from './nav.js';
import { mountNews } from './news.js';
import { useOwnMarks } from './own-marks.js';
import { mountRail } from './rail.js';
import { createStore, withSettings } from './store.js';
import { stringsFor } from './strings.js';
import { mountTally } from './tally.js';
import { mountInbox } from './views/inbox.js';
import { mountSetup } from './views/setup.js';
import { mountUsage } from './views/usage.js';

/** Seconds between two replies of the demonstration. */
const DEMO_PACE = 9;

const now = () => Date.now() / 1000;
const options = asked();
const inner = (name) => document.querySelector(`#view-${name} .view-in`);

/** Seconds between two things the made-up agent at work does. */
const WORK_PACE = 2;

/** Let made-up replies arrive one by one and somebody go on working, then stop. */
function demonstrate(store) {
  let index = 0;
  const timer = setInterval(() => {
    const reply = arrival(index++, now(), store.get().settings.language);
    if (reply) store.set((state) => receive(state, reply));
    else for (const one of [timer, work]) clearInterval(one);
  }, DEMO_PACE * 1000);
  // It is one and the same work that goes on, so it began when it did.
  const [began] = store.get().working.map((one) => one.at);
  let done = 0;
  const work = setInterval(() => { done += 1; store.set((state) => atWork(state, working(began, state.settings.language, done))); }, WORK_PACE * 1000);
}

// The window hands over a new snapshot whenever the records change. One that arrives before
// the panel is ready for it is kept, so it is not lost.
let waiting = null;
window.agentInbox = { receive: (raw) => { waiting = whatWaits(waiting, raw); } };

async function start() {
  if (hosted()) document.documentElement.dataset.host = 'window';
  const { state: first, live, whole } = await firstState({
    hosted: hosted(), mock: options.has('mock'), ready, snapshot: host.snapshot, madeUp: () => snapshot(now(), options.get('lang'), options.has('update')),
  });
  // Starting in rich motion is for looking at made-up data; with the real records the saved setting stands.
  const store = createStore(!live && options.get('motion') === 'rich' ? withSettings(first, { motion: 'rich' }) : first);
  const parts = [
    mountFrame(document),
    mountRail(document.querySelector('.rail'), store),
    mountNews(document.getElementById('news'), store),
    mountNav(document.getElementById('nav'), store),
    mountTally(document.getElementById('tally'), store),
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
  if (live) {
    const receive = inStep(store, host, whole);
    window.agentInbox = { receive };
    if (waiting) receive(waiting);
  }
  // Looked for once, when the panel starts. A mark of the user's own shows as soon as it is found.
  useOwnMarks(document.documentElement.style, new URL('../marks/', import.meta.url));
  keepFitted(document.getElementById('stage'), document.getElementById('shell'));
  let entered = false;
  watchVisibility(() => {
    if (!entered) enter(document);
    entered = true;
    // Countdowns and ages are not kept ticking here. They are worked out again when the panel comes on screen, and whenever the
    // window tells of something, which it does once a minute at least (SILENCE in service.py).
    draw(store.get(), store.get());
  });
  if (options.has('demo')) demonstrate(store);
}

start();
