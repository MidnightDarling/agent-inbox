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
  /**
   * Make the window as tall as the panel and as wide as it needs, in px; `panel` is how wide the panel itself is,
   * for a window that keeps its panel on the screen. Answers true once the window has done it.
   */
  fit: (height, width, panel) => ask('fit', height, width, panel),
  /** Everything the panel shows, from the real records; null when the page is to use made-up data. */
  snapshot: () => ask('snapshot'),
  /** Mark one reply read in the panel's history. */
  read: (id) => ask('read', id),
  /** Say which reply is open on the page, or null: the window keeps the way to its conversation while it is. */
  reading: (id) => ask('reading', id),
  /** What was done on the way to a reply that was just opened; null where there is nothing to tell. */
  steps: (id) => ask('steps', id),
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
  /** Look now for a newer version. Answers `{ update }`, as a snapshot tells it, or false where no answer could be had. */
  look: () => ask('look'),
  /** Say no more of this newer version. */
  skip: (version) => ask('skip', version),
  /** Open the download page in the browser. The window knows its address. */
  download: () => ask('download'),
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

/** How long, in ms, the panel has to rest before its window is cropped to it. */
const REST = 600;
/**
 * How long, in ms, the pointer has to be on the panel before its window is widened for it. A pointer
 * that comes onto the folded panel to drag it takes hold within this time, and must find no widening
 * on its way to the window.
 */
const DWELL = 150;
/**
 * How long, in ms, until the window is asked again for a size it would not give. It gives no new
 * width while the pointer's button is down, since that would make a window that is being dragged
 * jump, and it says so; it is asked again until the button has been let go.
 */
const AGAIN = 250;

/**
 * The size the window is to have, in px: as tall as the stage and, while `wide`, as wide as it.
 * Otherwise it is cropped at its left to what `panel` takes up, with the stage's margin around it:
 * the panel hangs from the stage's right end, and may be much shorter than the stage. `panel` in
 * the answer is how wide the panel itself is.
 */
export function windowSize(stage, panel, margin, wide) {
  const whole = Math.ceil(stage.width);
  const taken = Math.ceil(stage.right - margin - panel.left);
  return { height: Math.ceil(stage.height), width: wide ? whole : Math.min(whole, taken + 2 * margin), panel: taken };
}

/**
 * Keep the window as tall as `stage`, whatever makes the panel grow or shrink, and no wider than
 * `panel` needs once it rests. A window wider than the folded panel would lie, unseen, over
 * whatever is beside it and take its clicks. While anything changes size, and while the pointer is
 * on the panel, the window has its whole width: growing has room, and so have the explanations
 * that open beside the window keys. While the panel is held by the pointer the window keeps the
 * width it had when the pointer took hold: it is dragged by where the pointer was then, counted
 * from the window's left edge, and a window that changed its width meanwhile would jump under the
 * pointer. A widening that was already on its way to the window cannot be called back: the window
 * itself refuses it while the pointer's button is down, and is asked again afterwards.
 */
export function keepFitted(stage, panel) {
  let sent = null;
  // The window refused the last size: it may have taken that size's height all the same, and is no longer as `sent` says.
  let owed = false;
  let busy = false;
  let wide = true;
  let held = false;
  // The width the window had when the panel was taken hold of, while it is held. It is read from the page
  // in that moment and not taken from the last request answered: a widening may have reached the window
  // without its answer having reached the page yet, and the pointer's place is counted in the window as it is.
  let grip = null;
  let resting = 0;
  let dwelling = 0;
  let asking = 0;
  const wanted = () => {
    const size = windowSize(stage.getBoundingClientRect(), panel.getBoundingClientRect(), parseFloat(getComputedStyle(stage).paddingLeft) || 0, wide || held);
    return grip === null ? size : { ...size, width: grip };
  };
  const again = () => {
    clearTimeout(asking);
    asking = setTimeout(() => push(), AGAIN);
  };
  const push = async () => {
    if (busy) return;
    busy = true;
    try {
      // One request at a time, and always the latest size: answers can arrive out of order otherwise.
      for (;;) {
        const size = wanted();
        const same = !owed && sent && size.height === sent.height && size.width === sent.width && size.panel === sent.panel;
        if (same) break;
        const given = await host.fit(size.height, size.width, size.panel);
        // false: the window is not in place yet, or will not change its width just now. null: there is no window.
        owed = given === false;
        if (owed) again();
        if (!given) break;
        sent = size;
      }
    } finally {
      busy = false;
    }
  };
  const rest = () => {
    clearTimeout(resting);
    // The pointer is asked for again here: a leaving that was never heard would keep the window whole for good.
    resting = setTimeout(() => { wide = false; held = panel.matches(':hover'); push(); }, REST);
  };
  const moved = () => { wide = true; push(); rest(); };
  const observer = new ResizeObserver(moved);
  observer.observe(stage);
  observer.observe(panel);
  const letGo = () => {
    if (grip === null) return;
    grip = null;
    push();
  };
  panel.addEventListener('pointerenter', () => {
    held = true;
    clearTimeout(dwelling);
    dwelling = setTimeout(push, DWELL);
  });
  panel.addEventListener('pointerleave', () => { held = false; clearTimeout(dwelling); rest(); });
  panel.addEventListener('mousedown', () => {
    clearTimeout(dwelling);
    if (sent) grip = window.innerWidth;
    // A widening may still be on its way: this asks for the held width again once it has arrived.
    push();
  });
  // A letting go that was never heard shows the next time the pointer moves with no button down.
  panel.addEventListener('mousemove', (event) => { if (event.buttons === 0) letGo(); });
  window.addEventListener('mouseup', letGo);
  window.addEventListener('pywebviewready', moved);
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
