// The sunken plate that tells what an app did on this computer: who took the tokens of the last days, and with which model.

import { el, mark, resize, say } from '../dom.js';

const kind = () => el('span', {}, el('em'), el('b'));
/** What a line of the table tells, in the order of its columns. */
const COLUMNS = ['name', 'share', 'in', 'out', 'cached'];
const line = () => el('tr', {}, el('th', { scope: 'row' }), ...COLUMNS.slice(1).map(() => el('td')));

function drawKinds(holder, bar, kinds, text) {
  holder.hidden = bar.hidden = kinds.length === 0;
  resize(holder, kinds.length, kind);
  kinds.forEach((part, at) => {
    const node = holder.children[at];
    say(node.firstElementChild, part.label);
    say(node.lastElementChild, `${part.percent}%`);
    // The amount, and what is counted with the subagents, are said where they are asked for.
    mark(node, 'title', at ? `${part.amount} · ${text.helpersTip}` : part.amount);
  });
  mark(bar, 'aria-label', kinds.map((part) => `${part.label} ${part.percent}%`).join(', '));
  bar.firstElementChild.style.width = `${kinds[0]?.percent ?? 0}%`;
}

function drawLines(body, lines) {
  resize(body, lines.length, line);
  lines.forEach((entry, at) => {
    const row = body.children[at];
    row.classList.toggle('sum', entry.sum === true);
    mark(row, 'title', entry.tip);
    COLUMNS.forEach((column, place) => say(row.children[place], entry[column]));
  });
}

/** What a figure says of itself where it is asked for, and that it is only close where days had to be shared out. */
export const withSpread = (tip, told, text) => (told?.spread ? `${tip}\n${text.spreadTip}` : tip);

/** Returns the plate and the function that redraws it for what `ledger` in model/ledger.js worked out. */
export function ledgerPlate() {
  const name = el('span');
  const note = el('b', { class: 'num' });
  const title = el('div', { class: 'wt' }, name, note);
  const kinds = el('div', { class: 'lkinds' });
  const bar = el('div', { class: 'pl', role: 'img' }, el('i'));
  const heads = COLUMNS.map(() => el('th', { scope: 'col' }));
  const body = el('tbody');
  const node = el('div', { class: 'wl ledger' }, title, kinds, bar, el('table', {}, el('thead', {}, el('tr', {}, ...heads)), body));
  const update = (told, text) => {
    say(name, told.title);
    say(note, told.note);
    mark(title, 'title', withSpread(text.ledgerTip, told, text));
    drawKinds(kinds, bar, told.kinds, text);
    [text.lastDays, text.shareOf, text.givenIn, text.putOut, text.fromCache].forEach((word, at) => say(heads[at], word));
    drawLines(body, told.lines);
  };
  return { node, update };
}
