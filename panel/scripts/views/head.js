// The title line of a conversation: the figure of who is speaking and the conversation's
// name. Its replies stand under it, so the next figure is the next conversation.

import { el, mark, say } from '../dom.js';
import { figure } from '../figures.js';
import { ago } from '../model/time.js';
import { smallRing } from './ring.js';

function who(agent) {
  // An agent whose face is beside the title needs no initial of its own; where it goes through a route, that is named.
  return el('span', { class: 'who' },
    agent.face ? null : el('span', { class: 'av', 'aria-hidden': 'true', text: agent.name.slice(0, 1).toUpperCase() }),
    el('span', { class: 'ag', text: agent.name }),
    agent.route ? el('span', { class: agent.inverse ? 'tag inv' : 'tag', text: agent.route }) : null);
}

/**
 * The figure in the line's slot. It is made again only when what it draws has changed: the app, the
 * look of the bot that spoke, the face of the agent, or the look of the channel. A picture is compared as it is, never copied.
 */
function facePart(slot) {
  let face = null;
  let drawn = null;
  const update = (next) => {
    const bot = next.bot ?? null;
    const agentFace = next.agent?.face ?? null;
    const channel = next.channel ?? null;
    const shape = [next.app, next.badge, channel?.icon, channel?.color, bot?.id, bot?.shape, bot?.color, bot?.photo, agentFace?.color, agentFace?.picture];
    if (!drawn || shape.some((part, at) => part !== drawn[at])) {
      face = figure(next.app, bot, agentFace, channel);
      if (next.badge) face.node.append(el('span', { class: 'model-badge', 'data-model': next.badge }));
      slot.replaceChildren(face.node);
      drawn = shape;
    }
    mark(slot, 'title', next.badgeName || null);
    face.light(next.lit);
  };
  return { update };
}

/**
 * The line above the title that says which agent of a container app spoke. It is made again only
 * when the agent changes; with none, the line is taken away.
 */
function agentPart(text, line) {
  let named = null;
  const update = (agent) => {
    const shape = JSON.stringify(agent && [agent.name, agent.route, agent.inverse, Boolean(agent.face)]);
    if (shape === named) return;
    named = shape;
    text.querySelector('.who')?.remove();
    if (agent) text.prepend(who(agent));
    line.classList.toggle('tall', Boolean(agent));
  };
  return { update };
}

/** How many title lines have been made, so each title has a name of its own on the page. */
let made = 0;

/**
 * Make the title line of one conversation. `env` gives `text()` for the current words.
 * `says()` names what the replies under it point at: the title and, where it waits or is at work, the words for that.
 */
export function headPart(env) {
  const slot = el('span', { class: 'gslot talk' });
  const titleId = `talk-${++made}`;
  const title = el('span', { class: 'rl title', id: titleId });
  // The folder the user put a channel of Claude Duet in, or that it is a Project.
  const place = el('span', { class: 'place' });
  const text = el('span', { class: 'ty' }, el('span', { class: 'named' }, title, place));
  const whenId = `${titleId}-when`;
  const when = el('span', { class: 'when', id: whenId });
  let says = titleId;
  let ring = null;
  const model = el('span', { id: `${titleId}-model`, hidden: true });
  const node = el('div', { class: 'hd' }, slot, text, model, when);
  let app = null;
  const face = facePart(slot);
  const agent = agentPart(text, node);
  const update = (next) => {
    if (app !== next.app) node.classList.remove(`v-${app}`);
    app = next.app;
    node.classList.add(`v-${app}`);
    node.classList.toggle('lit', next.lit);
    face.update(next);
    agent.update(next.agent);
    // A conversation with no title is named after its app.
    say(title, next.title || env.text().conversation(next.appName ?? ''));
    say(place, app === 'build' ? 'Build' : next.channel?.project ? env.text().project : next.channel?.folder ?? '');
    // One that waits for a choice says so, and one at work that it is; of any other it says when it spoke last.
    // Only one that was neither read nor answered calls for the user.
    node.classList.toggle('waits', next.question === true && next.lit === true);
    // While somebody is at work a light goes round beside the words. With the row open, that is the ring on its line.
    const busy = next.live === true && !next.question && !next.watched;
    if (busy && !ring) when.before(ring = smallRing());
    else if (!busy && ring) ring = ring.remove() ?? null;
    say(model, next.badgeName || '');
    says = [titleId, next.badgeName && `${titleId}-model`, (next.question || next.live) && whenId].filter(Boolean).join(' ');
    say(when, next.question ? env.text().way.waits : next.live ? env.text().way.now : ago(env.now() - next.at, env.text()));
  };
  return { node, update, says: () => says };
}
