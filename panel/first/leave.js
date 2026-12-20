// The leave to read one app: a sheet beside the name that was pressed. Every thing connecting would read is on
// a line of its own, and one key connects. What uses the network is a line that is off until the user
// switches it on.

import { el, flag, picture, say } from '../scripts/dom.js';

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

/** The lines for one app: its replies, and its usage where it has any. Answers the lines and whether asking is chosen. */
function lines(app, text, allow) {
  let asking = app.asking;
  const rows = [line(text.replies, text.repliesTip, true, null)];
  if (app.usage === 'here') rows.push(line(text.usageHere, text.usageHereTip, true, null));
  if (app.usage === 'asks') {
    // Once an app may ask, the line stays on: that leave ends when the app is disconnected.
    const flip = app.asking ? null : (check) => {
      asking = !asking;
      check.classList.toggle('on', asking);
      flag(check, 'aria-checked', asking);
      if (app.connected && asking) allow(app.id);
    };
    rows.push(line(text.usageAsks, text.usageAsksTip, asking, flip));
  }
  return { rows, asking: () => asking };
}

/**
 * Bring the leave to the page. `connect(id, asking)`, `disconnect(id)` and `allow(id)` carry out what the
 * user decides there. `show(app, y)` opens it beside a name that stands `y` px down the list, and keeps it
 * inside `within`, the part of the page the list stands in; `hide()` puts it away.
 */
export function mountLeave(root, within, { text, connect, disconnect, allow }) {
  const name = el('p', { class: 'leave-name' });
  const body = el('div', { class: 'leave-lines' });
  const foot = el('div', { class: 'leave-foot' });
  root.append(name, body, foot);
  return {
    show(app, y) {
      const made = lines(app, text, allow);
      const key = app.connected
        ? el('button', { type: 'button', class: 'tl', text: text.disconnect, on: { click: () => disconnect(app.id) } })
        : el('button', { type: 'button', class: 'leave-go', text: text.connect, on: { click: () => connect(app.id, made.asking()) } });
      say(name, app.name.toUpperCase());
      body.replaceChildren(...made.rows);
      foot.replaceChildren(key);
      root.hidden = false;
      // Beside the name, and never below the plate's lower edge: a tall sheet reaches up over the poem.
      root.style.setProperty('--top', `${Math.min(y - ABOVE, within.clientHeight - root.offsetHeight)}px`);
      key.focus({ preventScroll: true });
    },
    hide() { root.hidden = true; },
    holds: (node) => root.contains(node),
  };
}
