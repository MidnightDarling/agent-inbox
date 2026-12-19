// One reply: a line with the app's figure, the title and, rolled up under the pointer, the
// first words; opened, it unfolds into the steps the agent took and everything it said. A
// reply that is not the newest of its conversation is a shorter line under that one: it
// stands beside the same figure and shows its own first words.

import { el, flag, picture, say } from '../dom.js';
import { figure } from '../figures.js';
import { host } from '../host.js';
import { leaveFor, toggleReply } from '../model/inbox.js';
import { ago } from '../model/time.js';

const line = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"';
const CHEVRON = `<svg aria-hidden="true" class="chev2" width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 4.5L6 8l3.5-3.5" stroke-width="1.5" ${line}/></svg>`;
const DONE = `<svg aria-hidden="true" width="12" height="12" viewBox="0 0 14 14"><path d="M3 7.4l2.7 2.7L11 4.6" stroke-width="1.6" ${line}/></svg>`;
const OUT = `<svg aria-hidden="true" width="10" height="10" viewBox="0 0 11 11"><path d="M3 8l5-5M4 3h4v4" stroke-width="1.5" ${line}/></svg>`;

function who(agent) {
  return el('span', { class: 'who' },
    el('span', { class: 'av', 'aria-hidden': 'true', text: agent.name.slice(0, 1).toUpperCase() }),
    el('span', { class: 'ag', text: agent.name }),
    el('span', { class: agent.inverse ? 'tag inv' : 'tag', text: agent.route }));
}

function step({ sign, label, time }) {
  return el('div', { class: 'step' },
    el('span', { class: 'sg', 'aria-hidden': 'true', text: sign }),
    el('span', { class: 'sl', text: label }),
    el('span', { class: 'sd', text: time }),
    picture(DONE));
}

/** What the drawer holds: the steps, what was said (in full where the record has it), and the way out. */
function drawer(reply, open) {
  const said = reply.full || reply.body;
  return [...reply.steps.map(step), said ? el('p', { class: 'dp', text: said }) : null, open].filter(Boolean);
}

function heading(reply, strip) {
  const title = el('span', { class: 'rl title' });
  const body = el('span', { class: 'rx' });
  const again = el('span', { class: 'rl title', 'aria-hidden': 'true' });
  const roll = el('span', { class: 'roll' },
    el('span', { class: 'shim', 'aria-hidden': 'true', text: strip }),
    el('span', { class: 'rollin' }, title, el('span', { class: 'rl body' }, body), again));
  const node = el('span', { class: 'ty' }, roll);
  return { node, title, body, again };
}

/**
 * The figure in a row's slot. It is made again only when what it draws has changed: the app, or
 * the look of the bot that spoke. Only the first line of a conversation has one; the slot of
 * the lines under it stays empty, so they line up beside it.
 */
function facePart(slot) {
  let face = null;
  let drawn = null;
  const update = (next) => {
    if (!next.head) {
      if (drawn !== null) slot.replaceChildren();
      drawn = null;
      return;
    }
    const bot = next.bot ?? null;
    const shape = JSON.stringify([next.app, bot?.id, bot?.shape, bot?.color]);
    if (shape !== drawn) {
      face = figure(next.app, bot);
      slot.replaceChildren(face.node);
      drawn = shape;
    }
    face.light(next.lit);
  };
  return { update };
}

/**
 * The line above the title that says which agent of a container app spoke. It is made again only
 * when the agent changes; with none, the line is taken away.
 */
function agentPart(head, item) {
  let named = null;
  const update = (agent) => {
    const shape = JSON.stringify(agent);
    if (shape === named) return;
    named = shape;
    head.querySelector('.who')?.remove();
    if (agent) head.prepend(who(agent));
    item.classList.toggle('tall', Boolean(agent));
  };
  return { update };
}

/**
 * Make the part for one reply. `env` gives `store`, `now()` in seconds, `text()` for the
 * current words and `strip`, the characters behind the row.
 */
export function replyPart(reply, env) {
  const head = heading(reply, env.strip);
  const time = el('span', { class: 'tm' });
  const slot = el('span', { class: 'gslot talk' });
  const stamp = () => say(time, ago(env.now() - Number(time.dataset.at), env.text()));
  const row = el('button', { type: 'button', class: 'row', on: {
    click: () => env.store.set((state) => toggleReply(state, reply.id)),
    mouseenter: stamp,
  } }, el('span', { class: 'strip', 'aria-hidden': 'true', text: env.strip }), slot, head.node, time, picture(CHEVRON));
  const leave = el('span');
  const open = el('div', { class: 'lk' }, el('button', { type: 'button', on: { click: () => {
    host.open(reply.id);
    env.store.set((state) => leaveFor(state, reply.id));
  } } }, leave, picture(OUT)));
  const inner = el('div', { class: 'dr-in' });
  const node = el('div', { class: 'item' }, row, el('div', { class: 'dr fold-y' }, inner));
  let drawn = null;
  const face = facePart(slot);
  const agent = agentPart(head.node, node);
  const update = (next) => {
    node.classList.toggle('open', next.open);
    node.classList.toggle('lit', next.lit);
    node.classList.toggle('more', !next.head);
    face.update(next);
    flag(row, 'aria-expanded', next.open);
    // Like the figure, the agent is named once, on the first line of the conversation.
    agent.update(next.head ? next.agent : null);
    // A reply with no title is named after its app; one with no words says that the answer is done.
    const named = next.title || env.text().conversation(next.appName ?? '');
    const title = next.question ? env.text().choose(named) : named;
    say(head.title, title);
    say(head.again, title);
    say(head.body, next.body || env.text().finished);
    say(leave, env.text().openConversation);
    time.dataset.at = next.at;
    stamp();
    // The drawer is only built again when what it shows has changed, so an open one keeps its place.
    const shape = JSON.stringify([next.steps, next.full, next.body]);
    if (shape !== drawn) inner.replaceChildren(...drawer(next, open));
    drawn = shape;
    inner.inert = !next.open;
  };
  return { node, row, reply: reply.id, update };
}
