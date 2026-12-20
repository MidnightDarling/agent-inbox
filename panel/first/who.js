// The apps to connect: their names, one under the other, in the name's own dot-matrix letters, said the way the poem's lines were. Pressing a name
// opens its leave; connecting there lights the name in its app's own colour. That is the leave to read it,
// and disconnecting dims it again.

import { el, flag, mark, replay, say } from '../scripts/dom.js';
import { SIGNS, noise } from './field.js';
import { anyConnected, withApp } from './order.js';

/** When the first name is said after the page has opened, the time between two names, and how long one takes, in ms. */
const FIRST = 700;
const BETWEEN = 170;
const SAYING = 260;


function key(app, index, press) {
  const node = el('button', { type: 'button', class: 'who-name unsaid', 'data-app': app.id, text: noise(app.label, 300 + index), on: { click: () => press(app.id) } });
  return node;
}

/** Say a name: its shape in the field's characters becomes its letters, from the left. With `still` it is simply there. */
function speak(node, name, still) {
  const begun = performance.now();
  if (!still) node.classList.add('rising');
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
 * What the user can decide in an app's leave. Each decision is shown at once and then asked of the window
 * (`host`). Every app's decisions are numbered: when the window answers, the answer is shown only if no newer
 * decision has been made for that app meanwhile, so an old answer never writes over a newer choice. The choice to
 * ask a vendor goes in the same request as the connection it was made for.
 */
export function deciding({ host, get, set, choose, struck, refused }) {
  const turns = new Map();
  const open = new Set();
  /** Take the next number for an app. Answers the function that says whether it is still the newest. */
  const begin = (id) => {
    const mine = (turns.get(id) ?? 0) + 1;
    turns.set(id, mine);
    return () => turns.get(id) === mine;
  };
  const track = (work) => {
    open.add(work);
    const closed = () => open.delete(work);
    work.then(closed, closed);
    return work;
  };
  const connect = async (id, asking) => {
    const newest = begin(id);
    choose(null);
    // Shown at once as it was chosen, the vendor line too; what the window did not keep is taken back below.
    set(id, { connected: true, asking });
    struck(id);
    const kept = await host.connect(id, true, asking);
    if (!newest()) return;
    if (kept === false) { set(id, { connected: false, asking: false }); return; }
    const may = kept?.asking === true;
    set(id, { asking: may });
    // The app is connected, but the vendor line was not kept: its leave opens again, with that line off.
    if (asking && !may) refused(id);
  };
  const disconnect = async (id) => {
    const [newest, before] = [begin(id), get(id)];
    choose(null);
    set(id, { connected: false, asking: false });
    if ((await host.connect(id, false, false)) === false && newest()) set(id, { connected: before.connected, asking: before.asking });
  };
  const allow = async (id) => {
    const newest = begin(id);
    const kept = (await host.allow(id)) !== false;
    if (newest()) set(id, { asking: kept });
    return kept;
  };
  return {
    /** Connect an app, and let it ask its vendor too when `asking` was switched on. */
    connect: (id, asking) => track(connect(id, asking)),
    disconnect: (id) => track(disconnect(id)),
    /** Let a connected app ask its vendor. Answers whether the window kept it. */
    allow: (id) => track(allow(id)),
    /** Resolves once every decision, and whatever followed from it, has been answered. */
    async idle() {
      while (open.size) await Promise.allSettled([...open]);
    },
  };
}

/**
 * Bring the names to the page. `host` asks the window: `connect(id, on, asking)` and `allow(id)` answer false
 * when it could not. `changed()` is called after every change, `lit(id)` when an app was connected, and `chose(app, y)`
 * when a name was pressed (it stands `y` px down the list) or, with null, when none is chosen.
 */
export function mountWho(root, given, { text, host, changed, lit, chose, still }) {
  let [apps, chosen] = [given, null];
  const press = (id) => choose(chosen === id ? null : id);
  const keys = apps.map((app, index) => key(app, index, press));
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
    ...deciding({ host, set, choose, struck, get: (id) => apps[at(id)], refused: (id) => choose(id) }),
    /** The names are said, one after another. */
    arrive: () => apps.forEach((app, index) => setTimeout(() => speak(keys[index], app.label, still), still ? 0 : FIRST + index * BETWEEN)),
    any: () => anyConnected(apps),
    choose,
    holds: (node) => root.contains(node),
  };
}
