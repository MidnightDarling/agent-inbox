// One app's usage card. A quota card shows each week as a large figure over a tick ruler, one
// line under the other, the other windows as pills, and unfolds into the last days, the reset times and, for an
// app whose records tell, who took the tokens of those days.

import { el, flag, mark, picture, replay, resize, say } from '../dom.js';
import { figure } from '../figures.js';
import { ALL } from '../model/inbox.js';
import { withUi } from '../store.js';
import { ledgerPlate, withSpread } from './ledger.js';

const line = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"';
const CHEVRON = `<svg aria-hidden="true" class="chev2" width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 4.5L6 8l3.5-3.5" stroke-width="1.5" ${line}/></svg>`;
const TURN = `<svg aria-hidden="true" width="12" height="12" viewBox="0 0 11 11"><path d="M9 5.5a3.5 3.5 0 1 1-1.2-2.6M9 1.6v2.2H6.8" stroke-width="1.4" ${line}/></svg>`;

const pill = () => el('span', { class: 'wr' }, el('span', { class: 'wn' }), el('span', { class: 'pl', role: 'img' }, el('i')), el('b'));
const day = () => el('span', { class: 'dcl' }, el('span', {}, el('i')), el('b'));
const reset = () => el('div', { class: 'rs' }, el('span', { class: 'tr', 'aria-hidden': 'true' }), el('em'), el('b'));

function drawPills(holder, others) {
  resize(holder, others.length, pill);
  others.forEach((window, at) => {
    const [name, bar, figureText] = holder.children[at].children;
    say(name, window.label);
    mark(bar, 'aria-label', window.aria);
    bar.firstElementChild.style.width = `${window.fill ?? window.percent}%`;
    say(figureText, `${window.percent}%`);
  });
}

function drawWells(dayRow, resetList, card) {
  // An app that keeps no record of its days has none to show.
  const days = card.days?.columns ?? [];
  dayRow.parentElement.hidden = card.days === null;
  resize(dayRow, days.length, day);
  days.forEach((entry, at) => {
    const column = dayRow.children[at];
    column.classList.toggle('today', entry.today);
    mark(column, 'title', entry.amount);
    column.firstElementChild.firstElementChild.style.height = `${entry.dots * 8}px`;
    say(column.lastElementChild, entry.label);
  });
  // The first child of the list is its heading.
  while (resetList.children.length - 1 > card.resets.length) resetList.lastElementChild.remove();
  while (resetList.children.length - 1 < card.resets.length) resetList.append(reset());
  card.resets.forEach((entry, at) => {
    const [ring, name, when] = resetList.children[at + 1].children;
    ring.style.setProperty('--run', `${entry.degrees}deg`);
    say(name, entry.label);
    say(when, entry.clock);
  });
}

function ruler(appId) {
  const face = figure(appId);
  const rest = el('span', { class: 'rb', 'aria-hidden': 'true' });
  const fill = el('span', { class: 'rf' });
  const marker = el('span', { class: 'rm', 'aria-hidden': 'true' });
  const head = el('span', { class: 'run gslot', 'aria-hidden': 'true' }, face.node);
  const node = el('span', { class: 'rul', role: 'img' }, rest, fill, marker, head);
  const update = (card) => {
    mark(node, 'aria-label', card.barLabel);
    rest.style.left = `${card.ruler.rest}px`;
    fill.style.width = `${card.ruler.fill}px`;
    marker.hidden = card.ruler.marker === null;
    marker.style.left = `${card.ruler.marker ?? 0}px`;
    head.style.left = `${card.ruler.head}px`;
    // The figure only speaks, with the rich motion setting, while there is something to warn about.
    head.classList.toggle('talk', card.chip !== '');
  };
  return { node, update };
}

function refreshKey(appId, env) {
  const age = el('span', { class: 'uft' });
  const node = el('button', { type: 'button', class: 'urf', on: { click: () => {
    replay(node, 'spin');
    env.refresh(appId);
  } } }, picture(TURN), age);
  return { node, age };
}

/** One large figure: a line of words that may end in `sign`, the figure with the smaller ones beside it, and under them its `instrument`. */
function faceLine(instrument, sign = null) {
  const label = el('span', { class: 'ulab' });
  const note = el('span');
  const top = el('span', { class: 'wa' }, label, note, ...(sign ? [sign] : []));
  const big = document.createTextNode('');
  const unit = el('i');
  const pills = el('span', { class: 'wk' });
  const middle = el('span', { class: 'wb' }, el('span', { class: 'upct' }, big, unit), pills);
  const update = (line) => {
    say(label, line.label);
    note.className = line.chip ? 'uchip' : 'urst';
    say(note, line.chip || line.reset);
    top.classList.toggle('man', line.onRequest === true);
    if (big.data !== line.figure) big.data = line.figure;
    say(unit, line.unit);
    middle.style.setProperty('--pills', `${line.pills ?? 0}px`);
    drawPills(pills, line.others ?? []);
    instrument.update(line);
  };
  return { node: el('span', { class: 'uln' }, top, middle, instrument.node), update };
}

/**
 * The key that is a card's face and unfolds it: its large figure over the card's `instrument`, and under that a line with
 * a ruler for each further one. Returns its node and the function that redraws it.
 */
export function cardFace(appId, env, instrument) {
  const first = faceLine(instrument, picture(CHEVRON));
  const more = [];
  const toggle = () => env.store.set((state) => (state.ui.app === ALL ? withUi(state, { openUsage: state.ui.openUsage === appId ? null : appId }) : state));
  const node = el('button', { type: 'button', class: 'ubtn', on: { click: toggle } }, first.node);
  const update = (card, text) => {
    const further = card.more ?? [];
    // One chosen app's card is always open and does not fold, so it claims no such state.
    if (card.hero) node.removeAttribute('aria-expanded');
    else flag(node, 'aria-expanded', card.open);
    // A key is read out by its label alone, so that names the small figures as well.
    const small = card.more ? card.others.map((window) => window.aria) : [];
    mark(node, 'aria-label', [text.usageOf(card.app.name), ...[card, ...further].flatMap((line) => [line.barLabel, line.chip || line.reset]), ...small].filter(Boolean).join(', '));
    first.update(card);
    while (more.length > further.length) more.pop().node.remove();
    while (more.length < further.length) {
      const line = faceLine(ruler(appId));
      more.push(line);
      node.append(line.node);
    }
    further.forEach((line, at) => more[at].update(line));
  };
  return { node, update };
}

/** Whether the vendor's tool cannot answer until the user has done something about it. */
const helpless = (card) => card.signedOut === true || card.tooOld === true;

/** What the switch for asking does, in full: through which tool, and whose usage. Hermes has none of its own; it is asked for that of a plan it runs on. */
const askWords = ({ app }, text) => text.askOnlineOf(text.plans?.[app.id] ?? app.name, text.tools?.[app.id]);

/** What a card says of the vendor's tool in the place of its switch, or beside it: what the user has to do for it, that an answer is awaited, or that it can be asked. */
function toolWords(card, text) {
  const tool = text.tools?.[card.app.id];
  if (card.signedOut) return text.signedOut(tool, text.signIn[card.app.id]);
  if (card.tooOld) return text.tooOld(tool, text.update[card.app.id]);
  if (card.waits) return text.waitsFor(tool);
  return text.plans?.[card.app.id] ? askWords(card, text) : text.askOnline(tool);
}

/**
 * The line that offers to ask the app's vendor as well: its switch is the permission. Given, it says so until there is
 * an answer to show, and says what to do where the tool cannot answer without that.
 */
export function askLine(appId, env) {
  const words = el('span');
  const flip = el('button', { type: 'button', class: 'usw', role: 'switch', 'aria-checked': 'false', on: { click: () => env.allow(appId) } }, el('i'));
  const node = el('div', { class: 'uask uask-live' }, words, flip);
  const update = (card, text) => {
    node.hidden = !card.canAsk && !card.waits && !helpless(card);
    flip.hidden = !card.canAsk;
    say(words, toolWords(card, text));
    mark(flip, 'aria-label', askWords(card, text));
  };
  return { node, update };
}

/** The inside of a quota card. Returns its nodes and the function that redraws it. */
export function quotaCard(appId, env) {
  const face = cardFace(appId, env, ruler(appId));
  const refresh = refreshKey(appId, env);
  const daysName = el('span');
  const daysSum = el('b', { class: 'num' });
  const daysTitle = el('div', { class: 'wt' }, daysName, daysSum);
  const dayRow = el('div', { class: 'dcs', role: 'img' });
  const resetTitle = el('div', { class: 'wt' });
  const resetList = el('div', { class: 'wl' }, resetTitle);
  const wells = el('div', { class: 'wells' }, el('div', { class: 'wl days' }, daysTitle, dayRow), resetList);
  const plate = ledgerPlate();
  const below = el('div', { class: 'wells' }, plate.node);
  const ask = askLine(appId, env);
  const drawer = el('div', {}, wells, below, ask.node);
  const update = (card, text) => {
    face.update(card, text);
    refresh.node.hidden = !card.onRequest;
    mark(refresh.node, 'aria-label', text.refresh(card.app.name));
    say(refresh.age, card.updated);
    say(daysName, text.lastDays);
    say(daysSum, card.days?.total ?? '');
    mark(daysTitle, 'title', withSpread(text.lastDaysTip, card.ledger, text));
    mark(dayRow, 'aria-label', card.days?.aria ?? '');
    say(resetTitle, text.resets);
    drawWells(dayRow, resetList, card);
    below.hidden = !card.ledger;
    if (card.ledger) plate.update(card.ledger, text);
    ask.update(card, text);
    drawer.inert = !card.open;
  };
  return { nodes: [face.node, refresh.node, el('div', { class: 'dr2 fold-y' }, drawer)], update };
}

/** The inside of a container app's card: which provider each of its agents goes through. */
export function agentsCard(appId) {
  const face = figure(appId);
  const column = el('div', { class: 'ucol' });
  const node = el('div', { class: 'uag' }, el('span', { class: 'gslot' }, face.node), column);
  const update = (card) => {
    resize(column, card.agents.length, () => el('div', { class: 'ual' }, el('b'), el('span')));
    card.agents.forEach((agent, at) => {
      say(column.children[at].firstElementChild, agent.name);
      say(column.children[at].lastElementChild, agent.route);
    });
  };
  return { nodes: [node], update };
}

/** The inside of the card of an app that has nothing to show yet: one switch, which is the permission. Once it is given, the card says that an answer is awaited, or what the tool needs for one. */
export function askCard(appId, env) {
  const face = figure(appId);
  face.light(false);
  const words = el('span');
  const flip = el('button', { type: 'button', class: 'usw', role: 'switch', 'aria-checked': 'false', on: { click: () => env.allow(appId) } }, el('i'));
  const node = el('div', { class: 'uask' }, el('span', { class: 'gslot' }, face.node), words, flip);
  const update = (card, text) => {
    flip.hidden = card.waits === true || helpless(card);
    say(words, toolWords(card, text));
    mark(flip, 'aria-label', askWords(card, text));
  };
  return { nodes: [node], update };
}
