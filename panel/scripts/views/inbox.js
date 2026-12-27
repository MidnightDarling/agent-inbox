// The reply list: one group per app; in it each conversation's title line with its replies
// under it, a highlight that follows the pointer from reply to reply, and a reply that
// arrives with its words typed in.

import { strips } from '../ascii.js';
import { arrange, el, say } from '../dom.js';
import { inOrder } from '../make-room.js';
import { ALL, arrivals, groups, shownApps } from '../model/inbox.js';
import { headPart } from './head.js';
import { replyPart } from './reply.js';

/** How long, in ms, a line keeps the class that plays an arrival. */
const ARRIVAL = 2200;
/** How long, in ms, the highlight takes to go out (inbox.css). */
const FADE = 180;

/** Play an arrival on a line: a reply types itself in, a title line's figure answers (`arrive`) or a new title line opens (`opens`). */
function arrive(node, name = 'arrive') {
  node.classList.add(name);
  setTimeout(() => node.classList.remove(name), ARRIVAL);
}

/** When each reply takes its turn in the shared cycle of the rich motion setting, in seconds. */
const beat = (reply, appId) => 1.4 + reply * 1.7 + (appId.length % 3) * 0.6;

/** Give each line of a group what depends on where it stands: its beat, its arrival, and for a reply the title above it. */
function place(parts, group, env) {
  let said = 0;
  let head = null;
  for (const row of group.rows) {
    const part = parts.get(row.id);
    const mine = row.kind === 'head';
    // A title line takes its turn with the reply under it, so the figure speaks as that reply's line lights.
    part.node.style.setProperty('--beat', `${beat(mine ? said : said++, group.app.id).toFixed(1)}s`);
    // The figure on a title line answers the reply that has just arrived under it.
    if (mine && env.arrived(row.newest)) arrive(part.node);
    // A reply is read out with the name of its conversation, which stands on the title line and not on the reply.
    if (mine) head = part;
    else part.describe(head.says());
  }
}

function groupPart(group, env) {
  const hover = el('span', { class: 'hov', 'aria-hidden': 'true' });
  let rows = new Map();
  let under = null;
  let left = -Infinity;
  const rest = () => {
    if (under) left = performance.now();
    under = null;
    hover.style.opacity = 0;
  };
  const list = el('div', { class: 'list', on: { mouseleave: rest } }, hover);
  const node = el('div', { class: 'grp fold-y' }, el('div', { class: 'grp-in' }, el('div', { class: 'rule' }), list));
  const follow = (part) => {
    // Once it has gone out it comes on where the pointer is. It does not fly in from where it was last.
    const anew = !under && performance.now() - left > FADE;
    under = part;
    hover.classList.toggle('placed', anew);
    hover.style.transform = `translateY(${part.node.offsetTop + 3}px)`;
    hover.style.height = `${part.row.offsetHeight - 6}px`;
    hover.style.opacity = 1;
    if (!anew) return;
    void hover.offsetWidth;
    hover.classList.remove('placed');
  };
  const title = (row) => {
    const part = headPart(env);
    // A title line is not a control, so the highlight does not stay behind on the reply the pointer has left.
    part.node.addEventListener('mouseenter', rest);
    // The title line of a conversation that has only just begun opens, as its reply does.
    if (env.arrived(row.newest)) arrive(part.node, 'opens');
    return part;
  };
  const make = (row) => {
    if (row.kind === 'head') return title(row);
    const part = replyPart(row, { ...env, strip: env.nextStrip() });
    part.row.addEventListener('mouseenter', () => follow(part));
    if (env.arrived(row.id)) arrive(part.node);
    return part;
  };
  const update = (next) => {
    node.classList.toggle('shut', !next.shown);
    node.inert = !next.shown;
    rows = arrange(list, rows, next.rows, (row) => row.id, make, 1);
    place(rows, next, env);
    // A reply that arrived above the row under the pointer has moved it: the highlight goes with it.
    if (under && rows.get(under.reply) === under) follow(under);
    else if (under) rest();
  };
  return { node, update };
}

/** Fade an edge of a list only while more of it lies beyond that edge. Answers what looks whether there is. */
function watchOverflow(scroll, content) {
  const check = () => {
    scroll.classList.toggle('past', scroll.scrollTop > 1);
    scroll.classList.toggle('more', scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight > 1);
  };
  scroll.addEventListener('scroll', check, { passive: true });
  new ResizeObserver(check).observe(content);
  new ResizeObserver(check).observe(scroll);
  return check;
}

/** A scrolling body for a view. Returns the scroll box, the element that holds the content, and what looks whether more of it lies below. */
export function scrollBody(root) {
  const content = el('div');
  const scroll = el('div', { class: 'scroll' }, content);
  root.append(scroll);
  return { scroll, content, look: watchOverflow(scroll, content) };
}

/** Leave the keyboard where it was while the list is put in order around it. Returns what does so once the list stands. */
function holdFocus(list) {
  const focused = document.activeElement;
  return () => {
    if (focused && focused !== document.activeElement && list.contains(focused)) focused.focus({ preventScroll: true });
  };
}

/** Whether anything of the list is seen. */
const seen = (state) => !state.ui.compact && state.ui.view === 'inbox';

/** Bring the reply list to life. Returns the function that redraws it for a state. */
export function mountInbox(root, store, now) {
  const { scroll, content, look } = scrollBody(root);
  // Where a line that is dropped fades.
  scroll.append(el('div', { class: 'ghosts', 'aria-hidden': 'true' }));
  // Says that nothing was said lately, or that nothing is unread, where an empty list would look like a panel that does not work.
  const quiet = el('p', { class: 'quiet' });
  content.before(quiet);
  root.append(el('div', { class: 'foot-gap', 'aria-hidden': 'true' }));
  const band = strips();
  let used = 0;
  let words = null;
  let fresh = new Set();
  let parts = new Map();
  const env = { store, now, text: () => words, arrived: (id) => fresh.has(id), nextStrip: () => band[used++ % band.length] };
  return (state, text, before) => {
    words = text;
    // A row that is merely shown again has not just arrived.
    fresh = arrivals(state, before ?? state);
    const settle = holdFocus(content);
    const shown = groups(state, now(), [...parts.keys()]);
    // A line parts two groups. The first group on screen has none above it, and no group has one below.
    const first = shown.find((group) => group.shown);
    const order = () => {
      parts = arrange(content, parts, shown, (group) => group.app.id, (group) => groupPart(group, env));
      for (const [id, part] of parts) part.node.classList.toggle('first', id === first?.app.id);
      quiet.hidden = Boolean(first) || shownApps(state).length === 0;
      say(quiet, text.quiet[state.settings.hideRead ? 'unread' : state.ui.app === ALL ? 'lately' : 'inRange']);
    };
    // A line that glides counts as more of the list for as long as it is on its way: that is looked at again afterwards.
    if (before && seen(before) && seen(state)) inOrder(scroll, content, order).then(look);
    else order();
    settle();
  };
}
