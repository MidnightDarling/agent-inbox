// The leave to read one app. It opens under the wire, below the app that was pressed: every thing connecting
// would read on a line of its own, and the key that connects. What uses the network is a line that is off
// until the user switches it on.

import { el, flag, picture, say } from '../scripts/dom.js';

const CHECK = '<svg aria-hidden="true" width="12" height="12" viewBox="0 0 14 14"><path d="M3 7.4l2.7 2.7L11 4.6" fill="none" stroke="#0b0b0b" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
/** How far to the left of the pressed app the lines begin, in px. */
const LEAD = 34;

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
 * user decides there. `show(app, x)` opens it for an app that stands `x` px along the wire.
 */
export function mountLeave(root, { text, connect, disconnect, allow }) {
  const name = el('p', { class: 'leave-name' });
  const body = el('div', { class: 'leave-lines' });
  const foot = el('div', { class: 'leave-foot' });
  root.append(el('span', { class: 'leave-lead', 'aria-hidden': 'true' }), el('div', { class: 'leave' }, name, body, foot));
  return {
    show(app, x) {
      const made = lines(app, text, allow);
      const key = app.connected
        ? el('button', { type: 'button', class: 'tl', text: text.disconnect, on: { click: () => disconnect(app.id) } })
        : el('button', { type: 'button', class: 'leave-go', text: text.connect, on: { click: () => connect(app.id, made.asking()) } });
      say(name, app.name.toUpperCase());
      body.replaceChildren(...made.rows);
      foot.replaceChildren(key);
      root.style.setProperty('--x', `${x}px`);
      root.style.setProperty('--lead', `${LEAD}px`);
      return key;
    },
  };
}
