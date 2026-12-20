// The apps to connect: their names, one under the other, said the way the poem's lines were. Pressing a name
// opens its leave; connecting there lights the name in its app's own colour. That is the leave to read it,
// and disconnecting dims it again.

import { el, flag, mark, replay, say } from '../scripts/dom.js';
import { SIGNS, noise } from './field.js';
import { anyConnected, withApp } from './order.js';

/** When the first name is said after the page has opened, the time between two names, and how long one takes, in ms. */
const FIRST = 700;
const BETWEEN = 170;
const SAYING = 260;

const shown = (app) => app.name.toUpperCase();

function key(app, index, apps, press) {
  const lead = index > 0 && apps[index - 1].tier !== app.tier;
  const node = el('button', { type: 'button', class: `who-name unsaid${lead ? ' lead' : ''}`, 'data-app': app.id, text: noise(shown(app), 300 + index), on: { click: () => press(app.id) } });
  return node;
}

/** Say a name: its shape in the field's characters becomes its letters, from the left. With `still` it is simply there. */
function speak(node, name, still) {
  const begun = performance.now();
  const step = (now) => {
    const count = still ? name.length : Math.floor((now - begun) / SAYING * name.length);
    if (count >= name.length) {
      node.classList.remove('unsaid');
      say(node, name);
      return;
    }
    say(node, name.slice(0, count) + noise(name.slice(count), Math.floor(now / 60), SIGNS));
    requestAnimationFrame(step);
  };
  step(begun);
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
 * Bring the names to the page. `host` asks the window: `connect(id, on)` and `allow(id)` answer false when it
 * could not. `changed()` is called after every change, `lit(id)` when an app was connected, and `chose(app, y)`
 * when a name was pressed (it stands `y` px down the list) or, with null, when none is chosen.
 */
export function mountWho(root, given, { text, host, changed, lit, chose, still }) {
  let [apps, chosen] = [given, null];
  const press = (id) => choose(chosen === id ? null : id);
  const keys = apps.map((app, index) => key(app, index, apps, press));
  const at = (id) => apps.findIndex((app) => app.id === id);
  const draw = () => apps.forEach((app, index) => {
    keys[index].classList.toggle('on', app.connected);
    keys[index].classList.toggle('chosen', app.id === chosen);
    flag(keys[index], 'aria-expanded', app.id === chosen);
    mark(keys[index], 'aria-label', text.state(app.name, app.connected));
  });
  const set = (id, fields) => {
    apps = withApp(apps, id, fields);
    draw();
    changed();
  };
  function choose(id) {
    chosen = id;
    draw();
    return id === null ? chose(null) : chose(apps[at(id)], keys[at(id)].offsetTop);
  }
  const struck = (id) => {
    replay(keys[at(id)], 'struck');
    lit(id);
  };
  mark(root, 'aria-label', text.apps);
  root.append(...keys);
  draw();
  return {
    ...deciding({ host, set, choose, struck }),
    /** The names are said, one after another. */
    arrive: () => apps.forEach((app, index) => setTimeout(() => speak(keys[index], shown(app), still), still ? 0 : FIRST + index * BETWEEN)),
    any: () => anyConnected(apps),
    choose,
    holds: (node) => root.contains(node),
  };
}
