// The usage view: one card per app that has something to show.

import { arrange, el } from '../dom.js';
import { cards } from '../model/usage.js';
import { scrollBody } from './inbox.js';
import { agentsCard, askCard, quotaCard } from './usage-card.js';

const INSIDES = { quota: quotaCard, agents: agentsCard, ask: askCard };

/** A card's outer part. Its inside is made again when the kind of card changes, as when an app is allowed. */
function cardPart(card, env) {
  const glass = el('div', { class: 'wc' });
  const node = el('div', { class: 'uitem fold-y' }, el('div', { class: 'uitem-in' }, glass));
  let kind = null;
  let inside = null;
  const update = (next) => {
    if (next.kind !== kind) {
      inside = INSIDES[next.kind](next.app.id, env);
      glass.replaceChildren(...inside.nodes);
      kind = next.kind;
    }
    node.classList.toggle('shut', !next.shown);
    node.classList.toggle('open', next.open === true);
    node.classList.toggle('hero', next.hero === true);
    node.inert = !next.shown;
    inside.update(next, env.text());
  };
  return { node, update };
}

/** Bring the usage view to life. Returns the function that redraws it for a state. */
export function mountUsage(root, store, now) {
  const { content } = scrollBody(root);
  content.before(el('div', { class: 'usage-top', 'aria-hidden': 'true' }));
  content.after(el('div', { class: 'usage-end', 'aria-hidden': 'true' }));
  root.append(el('div', { class: 'foot-gap', 'aria-hidden': 'true' }));
  let words = null;
  let parts = new Map();
  const env = {
    store,
    text: () => words,
    // Until the panel is connected to the real records, both of these only change what the page holds.
    allow: (id) => store.set((state) => ({ ...state, usageAllowed: { ...state.usageAllowed, [id]: true } })),
    refresh: (id) => store.set((state) => ({ ...state, usage: { ...state.usage, [id]: { ...state.usage[id], updatedAt: now() } } })),
  };
  return (state, text) => {
    words = text;
    parts = arrange(content, parts, cards(state, now(), text), (card) => card.app.id, (card) => cardPart(card, env));
  };
}
