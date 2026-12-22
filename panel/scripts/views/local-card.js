// The card of an app that has no allowance to show, only what it did on this computer. It has the build of a quota
// card, so the cards stand together as one set, and none of its instruments that measure an allowance: in place of the
// ruler the last days stand side by side as a skyline of ticks, with the app's figure at today's end.

import { el, mark, resize } from '../dom.js';
import { figure } from '../figures.js';
import { askLine, cardFace } from './usage-card.js';
import { ledgerPlate } from './ledger.js';

const day = () => el('span', {}, el('i'));

function skyline(appId) {
  const face = figure(appId);
  const days = el('span', { class: 'sky' });
  const node = el('span', { class: 'rul', role: 'img' }, days, el('span', { class: 'run gslot', 'aria-hidden': 'true' }, face.node));
  const update = (card) => {
    mark(node, 'aria-label', card.barLabel);
    resize(days, card.days.columns.length, day);
    card.days.columns.forEach((entry, at) => {
      const column = days.children[at];
      column.classList.toggle('today', entry.today);
      mark(column, 'title', `${entry.label} ${entry.amount}`);
      column.firstElementChild.style.height = `${entry.dots * 4}px`;
    });
  };
  return { node, update };
}

/** The inside of such a card. Returns its nodes and the function that redraws it. */
export function localCard(appId, env) {
  const face = cardFace(appId, env, skyline(appId));
  const plate = ledgerPlate();
  const ask = askLine(appId, env);
  const drawer = el('div', {}, el('div', { class: 'wells' }, plate.node), ask.node);
  const update = (card, text) => {
    face.update(card, text);
    plate.update(card.ledger, text);
    ask.update(card, text);
    drawer.inert = !card.open;
  };
  return { nodes: [face.node, el('div', { class: 'dr2 fold-y' }, drawer)], update };
}
