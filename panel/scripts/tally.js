// The compact panel is one row: the figure of each app in a round of its own and, where it has
// unread replies, their number on a round badge at its upper right. A figure with nothing unread
// sinks into the panel. A number that changes is read out of a flicker of signs, as the name is on
// the first run, and a press on a figure opens the panel on that app; held and moved, a figure drags the window.

import { arrange, el, mark, replay } from './dom.js';
import { pressOrDrag } from './drag.js';
import { figure } from './figures.js';
import { tally } from './model/inbox.js';
import { withUi } from './store.js';

/** The highest number the row writes out; a plus sign follows where there are more. */
const MOST = 99;
/** One column of a number: every digit under the other, so the column can roll to any of them. */
const DIGITS = '0\n1\n2\n3\n4\n5\n6\n7\n8\n9';

/** How many different places the flicker of signs can start from, so that neighbours do not flicker alike. */
const STARTS = 7;

/** The badge at a figure's upper right: a number, each digit in a column of its own. Nothing unread takes the badge away. */
function badge() {
  const plus = el('span', { class: 'tplus', text: '+' });
  const node = el('span', { class: 'tb none', 'aria-hidden': 'true' }, plus);
  const columns = [];
  const column = () => {
    const made = el('span', { class: 'td none' }, el('span', { class: 'tds', text: DIGITS }));
    made.style.setProperty('--k', columns.length);
    node.insertBefore(made, plus);
    // Where the badge is already on the row, the new column is laid out once while shut, so that it opens from nothing.
    void made.offsetWidth;
    return made;
  };
  const update = (count) => {
    const digits = count > 0 ? String(Math.min(count, MOST)) : '';
    while (columns.length < digits.length) columns.push(column());
    // A badge that goes keeps its last number while it does.
    if (digits) columns.forEach((part, at) => part.classList.toggle('none', at >= digits.length));
    [...digits].forEach((digit, at) => columns[at].style.setProperty('--d', digit));
    if (digits) plus.classList.toggle('on', count > MOST);
    node.classList.toggle('none', !digits);
  };
  return { node, update, decode: () => replay(node, 'again'), rest: () => node.classList.remove('again') };
}

function item(app, store, words) {
  const face = figure(app.id);
  const count = badge();
  const open = () => store.set((state) => withUi(state, { compact: false, keys: false, view: 'inbox', app: app.id, openTone: null }));
  const node = el('button', { type: 'button', class: 'ti' }, el('span', { class: 'tf' }, face.node), count.node);
  // The row is nearly all figures: each can be pressed, and the window can be dragged by it too.
  pressOrDrag(node, open);
  let last = null;
  const update = (next) => {
    const label = words().unread(next.name, next.count);
    mark(node, 'aria-label', label);
    mark(node, 'title', label);
    node.style.setProperty('--i', next.at);
    node.style.setProperty('--o', next.at % STARTS);
    node.classList.toggle('lit', next.count > 0);
    face.light(next.count > 0);
    count.update(next.count);
    // On the open panel nothing is read out. A badge that comes along when the panel folds is not either (tally.css).
    if (!next.small) count.rest();
    // The number changed: it is read out of the flicker anew. A reply that arrived also gives the figure a start.
    if (next.small && last !== null && next.count > 0 && next.count !== last) count.decode();
    if (last !== null && next.count > last) replay(node, 'land');
    last = next.count;
  };
  return { node, update };
}

/** Bring the compact panel's row to life. Returns the function that redraws it for a state. */
export function mountTally(row, store) {
  let parts = new Map();
  let words = null;
  return (state, text) => {
    words = text;
    const all = tally(state).map((entry, at) => ({ ...entry, at, small: state.ui.compact }));
    mark(row, 'aria-label', text.tally);
    row.inert = !state.ui.compact;
    row.style.setProperty('--n', all.length);
    parts = arrange(row, parts, all, (entry) => entry.id, (entry) => item(entry, store, () => words));
  };
}
