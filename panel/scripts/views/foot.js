// The foot of the setup view: which version this is, whether a newer one is out, and the way out of the program.

import { newer } from '../data/adopt.js';
import { el, say } from '../dom.js';
import { host } from '../host.js';

/**
 * Beside the version stands one key. Where a newer version is known it leads to the download page, also when the user skipped
 * that version or does not want to be told: whoever looks for it finds it here. Otherwise it looks for one now. What came of a
 * press stands on the key until the setup view is left.
 */
export function foot(store) {
  let came = 'lookNow';
  let redraw = () => {};
  const tell = (what) => {
    came = what;
    redraw();
  };
  const press = async () => {
    if (came === 'looking') return;
    if (store.get().update) {
      tell((await host.download()) === false ? 'notOpened' : 'lookNow');
      return;
    }
    tell('looking');
    const answer = await host.look();
    tell(answer === false ? 'noAnswer' : 'newestHere');
    if (answer) store.set((state) => ({ ...state, update: newer(answer.update) }));
  };
  const version = el('span', { class: 'num ver' });
  const key = el('button', { type: 'button', class: 'tl', on: { click: press } });
  // The key's words change under the press. A reader of the screen hears that from here: what changes within a key may
  // never be read out.
  const heard = el('span', { class: 'heard', role: 'status' });
  const quit = el('button', { type: 'button', class: 'tl', on: { click: () => host.quit() } });
  const node = el('div', { class: 'sfoot' }, el('div', {}, version, key, heard), quit);
  const update = (state, text) => {
    redraw = () => update(store.get(), text);
    if (state.ui.view !== 'setup' && came !== 'looking') came = 'lookNow';
    const known = state.update && came !== 'notOpened';
    const words = known ? text.isOut(state.update.version) : text[came];
    say(version, `v${state.version}`);
    say(key, words);
    say(heard, came === 'lookNow' ? '' : words);
    key.classList.toggle('out', Boolean(known));
    say(quit, text.quit);
  };
  return { node, update };
}
