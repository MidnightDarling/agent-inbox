// The leave to read one app: a sheet beside the name that was pressed. Every thing connecting would read is on
// a line of its own, and one key connects. What uses the network is a line that is off until the user
// switches it on.

import { el, flag, picture, say } from '../scripts/dom.js';
import { asksLine, pressed } from './order.js';

const CHECK = '<svg aria-hidden="true" width="12" height="12" viewBox="0 0 14 14"><path d="M3 7.4l2.7 2.7L11 4.6" fill="none" stroke="#0b0b0b" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
/** How far above the pressed name the sheet begins, in px. */
const ABOVE = 16;

/** One line: a check, what is read, and its explanation under the pointer. `flip` makes the check a switch. */
function line(what, explained, on, flip) {
  const check = flip
    ? el('button', { type: 'button', class: 'ck', role: 'switch', 'aria-label': what, on: { click: () => flip(check) } }, picture(CHECK))
    : el('span', { class: 'ck', 'aria-hidden': 'true' }, picture(CHECK));
  check.classList.toggle('on', on);
  if (flip) flag(check, 'aria-checked', on);
  return el('div', { class: 'well line' }, el('span', { class: 'tip leave-what' }, check, el('span', { text: what }), el('span', { class: 'tt', text: explained })));
}

/** Show a check as its line stands: on or off, and no longer a switch once it is settled. */
function paint(check, state) {
  check.classList.toggle('on', state.on);
  flag(check, 'aria-checked', state.on);
  check.disabled = state.settled;
}

/**
 * The lines for one app: its replies, and its usage where it has any. Answers the lines, whether asking is chosen,
 * and `settle(on)`, which shows the vendor line as the window keeps it. `answered(id, kept)` is called when the
 * window answered a switch whose sheet is no longer the one on the page. `allow(id)` answers null when a newer
 * decision for the app overtook the switch: such an answer changes nothing here, on this sheet or on a later one.
 */
function lines(app, text, allow, answered) {
  let state = asksLine(app);
  // What is read where the usual words do not say it: of Grok, the records of Grok Bot, and nothing said in a terminal; of
  // Claude, the steps on the way to a reply as well.
  const read = { ...text, ...text.read[app.id] };
  const rows = [line(read.replies, text.repliesTip, true, null)];
  if (app.usage === 'here' || app.usage === 'both') rows.push(line(read.usageHere, text.usageHereTip, true, null));
  if (app.usage === 'asks' || app.usage === 'both') {
    // On a connected app a press allows at once, and what was allowed stays shown as allowed: that leave ends
    // only when the app is disconnected. If the window could not keep it, the line is off again.
    const flip = async (check) => {
      const next = pressed(state, app.connected);
      if (next === state) return;
      state = next;
      paint(check, state);
      if (!state.settled) return;
      const kept = await allow(app.id);
      // Leave given to a connection that has ended since must not show, or be sent, with the next one.
      if (kept === null) return;
      if (!kept) {
        state = { on: false, settled: false };
        paint(check, state);
      }
      // The sheet was put away and opened again meanwhile: the line that stands there now shows what was kept.
      if (!check.isConnected) answered(app.id, kept);
    };
    // Hermes has no usage of its own. Its line says whose is asked for.
    const asks = text.usagePlans[app.id] ?? { line: text.usageAsks, tip: text.usageAsksTip };
    const row = line(asks.line, asks.tip, state.on, flip);
    const check = row.querySelector('.ck');
    paint(check, state);
    rows.push(row);
    return { rows, asking: () => state.on, settle: (on) => { state = { on, settled: on }; paint(check, state); } };
  }
  return { rows, asking: () => false, settle: () => {} };
}

/**
 * Bring the leave to the page. `connect(id, asking)`, `disconnect(id)` and `allow(id)` carry out what the
 * user decides there; `allow` answers whether the window kept it, or null for a switch that was overtaken. `show(app, y, from)` opens it beside a name that stands `y` px down the list, and keeps it
 * inside `within`, the part of the page the list stands in; `hide()` puts it away, and the focus it held goes
 * back to `from`, the name it was opened from.
 */
export function mountLeave(root, within, { text, connect, disconnect, allow }) {
  const name = el('p', { class: 'leave-name' });
  const body = el('div', { class: 'leave-lines' });
  const foot = el('div', { class: 'leave-foot' });
  root.append(name, body, foot);
  let [opener, open] = [null, null];
  return {
    show(app, y, from) {
      opener = from ?? null;
      const made = lines(app, text, allow, (id, kept) => { if (open?.id === id) open.settle(kept); });
      open = { id: app.id, settle: made.settle };
      const key = app.connected
        ? el('button', { type: 'button', class: 'tl', text: text.disconnect, on: { click: () => disconnect(app.id) } })
        : el('button', { type: 'button', class: 'leave-go', text: text.connect, on: { click: () => connect(app.id, made.asking()) } });
      say(name, app.label);
      body.replaceChildren(...made.rows);
      foot.replaceChildren(key);
      root.hidden = false;
      // Beside the name, and never below the plate's lower edge: a tall sheet reaches up over the poem.
      root.style.setProperty('--top', `${Math.min(y - ABOVE, within.clientHeight - root.offsetHeight)}px`);
      key.focus({ preventScroll: true });
    },
    hide() {
      const held = root.contains(document.activeElement);
      open = null;
      root.hidden = true;
      if (held) opener?.focus({ preventScroll: true });
    },
    holds: (node) => root.contains(node),
  };
}
