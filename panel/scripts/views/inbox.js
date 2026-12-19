// The reply list: one group per app, a highlight that follows the pointer from row to row,
// and a row that arrives with its words typed in.

import { strips } from '../ascii.js';
import { arrange, el } from '../dom.js';
import { groups } from '../model/inbox.js';
import { replyPart } from './reply.js';

/** How long, in ms, a new row keeps the class that plays its arrival. */
const ARRIVAL = 2200;

/** When each row takes its turn in the shared cycle of the rich motion setting, in seconds. */
const beat = (row, appId) => 1.4 + row * 1.7 + (appId.length % 3) * 0.6;

function groupPart(group, env) {
  const hover = el('span', { class: 'hov', 'aria-hidden': 'true' });
  let rows = new Map();
  let under = null;
  const list = el('div', { class: 'list', on: { mouseleave: () => {
    under = null;
    hover.style.opacity = 0;
  } } }, hover);
  const node = el('div', { class: 'grp fold-y' }, el('div', { class: 'grp-in' }, el('div', { class: 'rule' }), list));
  const follow = (part) => {
    under = part;
    hover.style.top = `${part.node.offsetTop + 3}px`;
    hover.style.height = `${part.row.offsetHeight - 6}px`;
    hover.style.opacity = 1;
  };
  const make = (reply) => {
    const part = replyPart(reply, { ...env, strip: env.nextStrip() });
    part.row.addEventListener('mouseenter', () => follow(part));
    if (env.arrived(reply.id)) {
      part.node.classList.add('arrive');
      setTimeout(() => part.node.classList.remove('arrive'), ARRIVAL);
    }
    return part;
  };
  const update = (next) => {
    node.classList.toggle('shut', !next.shown);
    node.inert = !next.shown;
    rows = arrange(list, rows, next.rows, (reply) => reply.id, make, 1);
    next.rows.forEach((reply, at) => rows.get(reply.id).node.style.setProperty('--beat', `${beat(at, next.app.id).toFixed(1)}s`));
    // A reply that arrived above the row under the pointer has moved it: the highlight goes with it.
    if (under && rows.get(under.reply) === under) follow(under);
    else if (under) list.dispatchEvent(new Event('mouseleave'));
  };
  return { node, update };
}

/** Fade the bottom edge of a list only while more of it lies below. */
function watchOverflow(scroll, content) {
  const check = () => scroll.classList.toggle('more', scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight > 1);
  scroll.addEventListener('scroll', check, { passive: true });
  new ResizeObserver(check).observe(content);
  new ResizeObserver(check).observe(scroll);
}

/** A scrolling body for a view. Returns the scroll box and the element that holds the content. */
export function scrollBody(root) {
  const content = el('div');
  const scroll = el('div', { class: 'scroll' }, content);
  root.append(scroll);
  watchOverflow(scroll, content);
  return { scroll, content };
}

/** Bring the reply list to life. Returns the function that redraws it for a state. */
export function mountInbox(root, store, now) {
  const { content } = scrollBody(root);
  root.append(el('div', { class: 'foot-gap', 'aria-hidden': 'true' }));
  const band = strips();
  let used = 0;
  let words = null;
  let fresh = new Set();
  let parts = new Map();
  const env = { store, now, text: () => words, arrived: (id) => fresh.has(id), nextStrip: () => band[used++ % band.length] };
  return (state, text, before) => {
    words = text;
    // Only a reply the state before did not hold has just arrived; a row that is merely shown again has not.
    const known = new Set((before ?? state).replies.map((reply) => reply.id));
    fresh = new Set(state.replies.filter((reply) => !known.has(reply.id)).map((reply) => reply.id));
    const shown = groups(state);
    parts = arrange(content, parts, shown, (group) => group.app.id, (group) => groupPart(group, env));
    // A line parts two groups. The first group on screen has none above it, and no group has one below.
    const first = shown.find((group) => group.shown);
    for (const [id, part] of parts) part.node.classList.toggle('first', id === first?.app.id);
  };
}
