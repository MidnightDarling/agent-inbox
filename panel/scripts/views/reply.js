// One reply: a line with its first words, under the title of its conversation and beside that
// conversation's figure; opened, it unfolds into everything it said and the way that led there. One who is still at work has
// a line as well: it says what is being done.

import { el, flag, picture, say } from '../dom.js';
import { host } from '../host.js';
import { leaveFor, toggleReply } from '../model/inbox.js';
import { ago } from '../model/time.js';
import { doing } from '../model/way.js';
import { wayPart } from './way.js';

const line = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"';
const CHEVRON = `<svg aria-hidden="true" class="chev2" width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 4.5L6 8l3.5-3.5" stroke-width="1.5" ${line}/></svg>`;
const OUT = `<svg aria-hidden="true" width="10" height="10" viewBox="0 0 11 11"><path d="M3 8l5-5M4 3h4v4" stroke-width="1.5" ${line}/></svg>`;

/** How high the row is above its drawer, in px (inbox.css). */
const ROW = 30;

/** What the drawer holds: what was said (in full where the record has it), the way to it, and the way out. */
function drawer(reply, way, open) {
  const said = reply.full || reply.body;
  return [said ? el('p', { class: 'dp', text: said }) : null, way, open].filter(Boolean);
}

/** The words of a reply on its line. In the rich motion setting a band of characters crosses them. */
function wording(strip) {
  const body = el('span', { class: 'rx' });
  const roll = el('span', { class: 'roll' },
    el('span', { class: 'shim', 'aria-hidden': 'true', text: strip }),
    el('span', { class: 'rollin' }, el('span', { class: 'rl body' }, body)));
  return { node: el('span', { class: 'ty' }, roll), body };
}

/**
 * Make the part for one reply. `env` gives `store`, `now()` in seconds, `text()` for the
 * current words and `strip`, the characters behind the row.
 */
export function replyPart(reply, env) {
  const words = wording(env.strip);
  const time = el('span', { class: 'tm' });
  const stamp = () => say(time, ago(env.now() - Number(time.dataset.at), env.text()));
  const row = el('button', { type: 'button', class: 'row', on: {
    click: () => env.store.set((state) => toggleReply(state, reply.id)),
    mouseenter: stamp,
  } }, el('span', { class: 'strip', 'aria-hidden': 'true', text: env.strip }), el('span', { class: 'gslot', 'aria-hidden': 'true' }), words.node, time, picture(CHEVRON));
  const leave = el('span');
  let going = false;
  // The row shuts once the window says the conversation is on its way. Where it could not open it (false) the
  // reply stays open, to be read on and tried again: a reply the window hands no longer would be gone with its row.
  const go = async () => {
    if (going) return;
    going = true;
    try {
      if ((await host.open(reply.id)) !== false) env.store.set((state) => leaveFor(state, reply.id));
    } finally {
      going = false;
    }
  };
  const open = el('div', { class: 'lk' }, el('button', { type: 'button', on: { click: go } }, leave, picture(OUT)));
  const inner = el('div', { class: 'dr-in' });
  const node = el('div', { class: `item v-${reply.app}` }, row, el('div', { class: 'dr fold-y' }, inner));
  let drawn = null;
  let way = null;
  const update = (next) => {
    node.classList.toggle('open', next.open);
    node.classList.toggle('lit', next.lit);
    flag(row, 'aria-expanded', next.open);
    // One at work has said nothing yet: its line tells what it does. A reply with no words says that the answer is done.
    say(words.body, next.live ? doing(next.way, env.text().way) : next.body || env.text().finished);
    say(leave, env.text().openConversation);
    time.dataset.at = next.at;
    stamp();
    // The drawer is only built again when what it shows has changed, so an open one keeps its place.
    // A drawer that shuts keeps what it holds until it is shut.
    if (way && !next.way && next.open) {
      way.band.remove();
      way.node.remove();
      way = null;
    }
    if (next.way && !way) {
      way = wayPart(env.text);
      node.prepend(way.band);
    }
    const shape = JSON.stringify([next.full, next.body]);
    if (shape !== drawn) inner.replaceChildren(...drawer(next, way?.node, open));
    // The way is told of a moment after the row was opened. The words are still coming into sight then, and are left alone.
    else if (way && !inner.contains(way.node)) open.before(way.node);
    drawn = shape;
    if (next.way) way.update(next.way, ROW + way.node.offsetTop, next.open);
    inner.inert = !next.open;
  };
  /** Say which title the reply stands under: assistive technology reads it out with the reply. */
  const describe = (titleId) => {
    if (row.getAttribute('aria-describedby') !== titleId) row.setAttribute('aria-describedby', titleId);
  };
  return { node, row, reply: reply.id, update, describe };
}
