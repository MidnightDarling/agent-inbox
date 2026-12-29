// The way an agent went, or is going, in an opened row: who went it, its stages, and what is being done in the one it is at.
// The line beside them is drawn by band.js.

import { el } from '../dom.js';
import { linesOf, since, summed } from '../model/way.js';
import { bandPart } from './band.js';

/** Heights in px, the same as in way.css: the line that says who, a stage, and one thing done in a stage. */
const BY = 24;
const STAGE = 30;
const DEED = 24;
/** The most lights that go off together, however much was done since the last look. */
const TOGETHER = 3;

const line = ({ kind, label, note, last }) => el('li', { class: `way-line ${kind}${last ? ' last' : ''}`, 'aria-current': kind === 'here' ? 'step' : null },
  el('span', { class: 'way-name', text: label }), note ? el('span', { class: 'way-note', text: note }) : null);

/** Where the middle of each line is, below `top`, where the first one begins. */
function marksOf(lines, top) {
  let y = top;
  return lines.map(({ kind }) => {
    const high = kind === 'deed' ? DEED : STAGE;
    y += high;
    return { kind, y: y - high / 2 };
  });
}

/** Make the part for a way. `node` goes into the drawer, `band` beside it, from the top of the row. `text()` gives the current words, and `app` is whose agent it is. */
export function wayPart(text, app) {
  const by = el('div', { class: 'way-by' });
  const list = el('ol', { class: 'way-list', role: 'list' });
  const node = el('div', { class: 'way' }, by, list);
  const band = bandPart(app === 'gpt');
  let drawn = null;
  let shown = null;
  /** Show `way`, which begins `top` px below the top of its row. `open` says whether it is seen. */
  const update = (way, top, open) => {
    const words = text().way;
    const lines = linesOf(way, words);
    // Of some agents at work neither the model nor a step is known. Then there is no line that says who.
    const who = summed(way, words);
    const shape = JSON.stringify([lines, who, top, way.waits]);
    if (shape !== drawn) {
      by.textContent = who;
      by.hidden = !who;
      list.replaceChildren(...lines.map(line));
      const marks = marksOf(lines, top + (who ? BY : 0));
      // Without a step there is nothing for the line to lead to.
      if (marks.length) band.draw(marks, marks.at(-1).y + STAGE, way.waits);
      drawn = shape;
    }
    // Each thing it has done meanwhile is one light. One that opens the row of somebody at work sees it is alive.
    const at = way.stages.some((one) => one.kind === 'here');
    if (open && at && !way.waits) band.light(shown === null ? 1 : Math.min(TOGETHER, since(way, shown)));
    shown = open ? way : null;
  };
  return { node, band: band.node, update };
}
