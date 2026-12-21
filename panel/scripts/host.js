// What the panel asks of the window it lives in. Opened in a plain browser there is no such
// window: each request then does nothing and answers null. A request the window failed to
// carry out answers false.

import { asked } from './asked.js';

function ask(action, ...values) {
  const call = window.pywebview?.api?.[action];
  if (typeof call !== 'function') return Promise.resolve(null);
  return Promise.resolve()
    .then(() => call(...values))
    .catch((error) => {
      console.error(`The window could not carry out "${action}":`, error);
      return false;
    });
}

export const host = {
  /** Keep the window above other windows, or let them cover it. */
  pin: (on) => ask('pin', on),
  /** Take the panel off the screen. */
  putAway: () => ask('put_away'),
  /** End the program. */
  quit: () => ask('quit'),
  /** Make the window as tall as the panel, in px. Answers true once the window has done it. */
  fit: (height) => ask('fit', height),
  /** Everything the panel shows, from the real records; null when the page is to use made-up data. */
  snapshot: () => ask('snapshot'),
  /** Mark one reply read in the panel's history. */
  read: (id) => ask('read', id),
  /** Open a reply's conversation in its own app. */
  open: (id) => ask('open', id),
  /** Keep what was changed in the settings; answers all of them as they are kept now. */
  save: (changes) => ask('save', changes),
  /** Go to the hall; the panel steps aside until the visitor leaves. */
  hall: () => ask('hall'),
  /** Let one app ask its vendor for its usage: the user has switched it on. */
  allow: (app) => ask('allow', app),
  /** Ask one allowed app's vendor for fresh usage figures now. */
  refresh: (app) => ask('refresh', app),
};

/** How long, in ms, the page waits for the window's requests before it goes on without them. */
const PATIENCE = 5000;

/**
 * Resolves with true once the window's requests can be made, or with false if they have not
 * become available in time. The window puts its request object on the page before the
 * requests themselves, so the object being there is not enough.
 */
export const ready = () => new Promise((resolve) => {
  if (typeof window.pywebview?.api?.fit === 'function') return resolve(true);
  const giveUp = setTimeout(() => resolve(false), PATIENCE);
  window.addEventListener('pywebviewready', () => {
    clearTimeout(giveUp);
    resolve(true);
  }, { once: true });
});

/** Whether the page was opened by the panel's own window. */
export const hosted = () => asked().has('hosted');

/** Keep the window as tall as `stage`, whatever makes the panel grow or shrink. */
export function keepFitted(stage) {
  let sent = 0;
  let busy = false;
  const push = async () => {
    if (busy) return;
    busy = true;
    try {
      // One request at a time, and always the latest height: answers can arrive out of order otherwise.
      for (;;) {
        const height = Math.ceil(stage.getBoundingClientRect().height);
        if (height === sent || !(await host.fit(height))) break;
        sent = height;
      }
    } finally {
      busy = false;
    }
  };
  new ResizeObserver(push).observe(stage);
  window.addEventListener('pywebviewready', push);
}

/**
 * Hold every animation while the page is not on screen, and call `onShown` each time it
 * comes on screen (at once, if it already is).
 */
export function watchVisibility(onShown) {
  const apply = () => {
    const away = document.visibilityState === 'hidden';
    document.documentElement.toggleAttribute('data-paused', away);
    if (!away) onShown();
  };
  document.addEventListener('visibilitychange', apply);
  apply();
}
