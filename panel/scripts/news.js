// The sign for a newer version: a word in dots that lights up under the header's black glass, beside the window keys.
// With nothing to tell the glass is bare. Under the pointer the dots run on to the version's number. A press lets a small
// sheet down with the two ways to go on: to the download page, or past this version. Whoever leaves the sign alone goes on
// as before.

import { LETTER } from './dots.js';
import { el, flag, mark, say, shape } from './dom.js';
import { host } from './host.js';
import { signed, strip } from './model/news.js';

/** The distance between two dots and the size of a lit one, in px. news.css draws the unlit ones on the same grid. */
const PITCH = 2;
const LIT = 0.78;

/** One lit dot, as a round path. */
const dot = ([across, down]) => `M${((across + 0.5) * PITCH - LIT).toFixed(2)} ${(down + 0.5) * PITCH}a${LIT} ${LIT} 0 1 0 ${2 * LIT} 0a${LIT} ${LIT} 0 1 0 ${-2 * LIT} 0`;

/** The glass with the strip of dots behind it. `show(version)` puts another version on the strip. */
function glass() {
  const lit = shape('path', { fill: 'currentColor' });
  const run = shape('svg', { class: 'news-run' });
  run.append(lit);
  const node = el('span', { class: 'news-glass', 'aria-hidden': 'true' }, run);
  const show = (version) => {
    const { wide, dots } = strip(version);
    const [width, height] = [wide * PITCH, LETTER.down * PITCH];
    for (const [name, value] of Object.entries({ width: 2 * width, height, viewBox: `0 0 ${2 * width} ${height}` })) run.setAttribute(name, value);
    lit.setAttribute('d', dots.map(dot).join(''));
    node.style.setProperty('--wide', `${width}px`);
    node.style.setProperty('--steps', wide / 2);
  };
  return { node, show };
}

/** The sheet under the sign. `onSkip` and `onGo` are its two ways to go on. */
function sheet(onSkip, onGo) {
  const name = el('p', { class: 'news-name' });
  const words = el('p', { class: 'news-say', role: 'status' });
  const skip = el('button', { type: 'button', class: 'tl', on: { click: onSkip } });
  const go = el('button', { type: 'button', class: 'news-go', on: { click: onGo } });
  const node = el('div', { class: 'news-sheet', role: 'group' }, name, words, el('div', { class: 'news-foot' }, skip, go));
  /** `failed` says that the download page did not open. */
  const update = (version, ours, failed, text) => {
    const title = `Howlbox ${text.isOut(version)}`;
    mark(node, 'aria-label', title);
    say(name, title);
    say(words, failed ? text.notOpened : text.stillYours(ours));
    say(skip, text.skipVersion);
    say(go, text.toDownload);
  };
  return { node, update };
}

/** Bring the sign to life in `node`. Returns the function that redraws it for a state. */
export function mountNews(node, store) {
  const pane = glass();
  const key = el('button', { type: 'button', class: 'news-key', on: { click: () => letDown(!down) } }, pane.node);
  let [down, failed, gone, shown, redraw] = [false, false, null, null, () => {}];

  function letDown(wanted) {
    [down, failed] = [wanted, false];
    flag(key, 'aria-expanded', down);
    paper.node.classList.toggle('open', down);
    paper.node.inert = !down;
    redraw();
  }

  const paper = sheet(async () => {
    const version = shown;
    gone = version;
    redraw();
    // If the window could not keep it, the sign says what is true.
    if ((await host.skip(version)) !== false || gone !== version) return;
    gone = null;
    redraw();
  }, async (event) => {
    if ((await host.download()) === false) {
      failed = true;
      redraw();
      return;
    }
    letDown(false);
    // A press from the keyboard (its click says so with a `detail` of 0) goes on from the sign, not from a key that is gone.
    if (event.detail === 0) key.focus();
  });

  node.append(key, paper.node);
  letDown(false);
  document.addEventListener('click', (event) => { if (down && !node.contains(event.target)) letDown(false); });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !down) return;
    letDown(false);
    key.focus();
  });

  const update = (state, text) => {
    redraw = () => update(store.get(), text);
    const version = signed(state, gone);
    const there = version !== null && !state.ui.compact;
    if (!there && down) {
      // Shutting it draws this again.
      letDown(false);
      return;
    }
    node.classList.toggle('none', version === null);
    node.inert = !there;
    // What was lit stays on the strip while it runs out of sight.
    if (version === null) return;
    if (version !== shown) pane.show(version);
    shown = version;
    mark(key, 'aria-label', text.newer(version));
    paper.update(version, state.version, failed, text);
  };
  return update;
}
