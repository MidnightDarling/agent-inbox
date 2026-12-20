// The apps to connect: the panel's own marks in black and white, each in a small drum, standing on one thin
// wire. Pressing one chooses it, and its leave opens under the wire; connecting it there rolls its drum over
// to the lit face. That is the leave to read it, and disconnecting rolls it back.

import { el, flag, mark, replay } from '../scripts/dom.js';
import { flatMark } from '../scripts/figures.js';
import { SIGNS } from './field.js';
import { anyConnected, withApp } from './order.js';

/** How long the line takes to come, in ms, and how long the drums then stay open to show that they can be turned. */
const COME = 1700;
const SHOWN = 2600;

const face = (id, kind) => el('span', { class: `wf ${kind}` }, flatMark(id));

function key(app, index, apps, press) {
  const drum = el('span', { class: 'wd', 'aria-hidden': 'true' }, el('span', { class: 'ws-in' }, face(app.id, 'dim'), face(app.id, 'lit')));
  const button = el('button', { type: 'button', class: 'who-key', on: { click: () => press(app.id) } }, drum);
  const lead = index > 0 && apps[index - 1].tier !== app.tier;
  const sign = el('span', { class: 'who-sign', 'aria-hidden': 'true', text: SIGNS[(index * 7 + 3) % SIGNS.length] });
  const node = el('span', { class: `tip${lead ? ' lead' : ''}` }, sign, button, el('span', { class: 'tt', text: app.name }));
  node.style.setProperty('--i', index);
  return { node, button };
}

/** The function that draws the keys for a list of apps and the one that is chosen. */
function drawer(keys, text) {
  return (apps, chosen) => apps.forEach((app, index) => {
    const { button } = keys[index];
    button.classList.toggle('on', app.connected);
    button.classList.toggle('chosen', app.id === chosen);
    flag(button, 'aria-expanded', app.id === chosen);
    mark(button, 'aria-label', text.state(app.name, app.connected));
  });
}

/**
 * What the user can decide in an app's leave. Each is shown at once and then asked of the window (`host`);
 * what the window could not keep goes back to what is true.
 */
function deciding({ host, set, choose, struck }) {
  return {
    /** Connect an app, and let it ask its vendor too when `asking` was switched on. */
    async connect(id, asking) {
      choose(null);
      set(id, { connected: true });
      struck(id);
      if ((await host.connect(id, true)) === false) return set(id, { connected: false });
      if (asking) set(id, { asking: (await host.allow(id)) !== false });
      return undefined;
    },
    async disconnect(id) {
      choose(null);
      set(id, { connected: false, asking: false });
      if ((await host.connect(id, false)) === false) set(id, { connected: true });
    },
    /** Let a connected app ask its vendor. */
    async allow(id) {
      set(id, { asking: (await host.allow(id)) !== false });
    },
  };
}

/**
 * Bring the apps to the page. `host` asks the window: `connect(id, on)` and `allow(id)` answer false when it
 * could not. `changed()` is called after every change, `lit(id, key)` when an app was connected, and
 * `chose(app, x)` when an app was chosen (it stands `x` px along the wire) or, with null, when none is.
 */
export function mountWho(root, given, { text, host, changed, lit, chose, still }) {
  let [apps, chosen] = [given, null];
  const press = (id) => choose(chosen === id ? null : id);
  const keys = apps.map((app, index) => key(app, index, apps, press));
  const draw = drawer(keys, text);
  const at = (id) => apps.findIndex((app) => app.id === id);
  const set = (id, fields) => {
    apps = withApp(apps, id, fields);
    draw(apps, chosen);
    changed();
  };
  function choose(id) {
    chosen = id;
    draw(apps, chosen);
    if (id === null) return chose(null);
    const box = keys[at(id)].button.getBoundingClientRect();
    return chose(apps[at(id)], box.left + box.width / 2 - root.getBoundingClientRect().left);
  }
  const struck = (id) => {
    replay(keys[at(id)].button, 'struck');
    lit(id, keys[at(id)].button);
  };
  mark(root, 'aria-label', text.apps);
  root.append(...keys.map((entry) => entry.node));
  draw(apps, chosen);
  return {
    ...deciding({ host, set, choose, struck }),
    /** The marks come onto the page; once they are there the drums open for a moment and give a small turn. */
    arrive() {
      root.classList.add('in');
      if (still) return;
      setTimeout(() => root.classList.add('shown'), COME);
      setTimeout(() => root.classList.remove('shown'), COME + SHOWN);
    },
    any: () => anyConnected(apps),
    choose,
  };
}
