// What the panel asks of the window it lives in. Opened in a plain browser there is no such
// window: each request then does nothing and answers null. A request the window failed to
// carry out answers false.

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
};

/** Whether the page was opened by the panel's own window. */
export const hosted = () => new URLSearchParams(location.search).has('hosted');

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
