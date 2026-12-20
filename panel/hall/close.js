// One piece up close. It wakes out of the dark, and again whenever it is asked to.

import { el, mark, say } from '../scripts/dom.js';
import { CELL, painter } from '../wake/draw.js';
import { playPage } from '../wake/page.js';
import { play } from '../wake/play.js';
import { cellsOf } from '../wake/score.js';
import { READING, moved, near, read as readAt, signed } from './model.js';

const key = (act) => el('button', { type: 'button', class: 'text-key', on: { click: act } });

/** Lets what is in `place` be moved about by dragging it, while `may()` says so. */
function draggable(place, may) {
  let held = null;
  const drop = () => {
    held = null;
    place.classList.remove('dragging');
  };
  place.addEventListener('pointerdown', (event) => {
    if (!may() || event.button !== 0) return;
    held = { x: event.clientX, y: event.clientY, left: place.scrollLeft, top: place.scrollTop };
    place.setPointerCapture(event.pointerId);
  });
  place.addEventListener('pointermove', (event) => {
    if (!held) return;
    // The button may have been let go where the page was not told, in another app or over a system menu.
    if (!(event.buttons & 1)) {
      drop();
      return;
    }
    const to = moved(held, { x: event.clientX, y: event.clientY });
    // A press that hardly moves is not a drag; once it is one, it stays one however close it comes back.
    if (!to.dragged && !place.classList.contains('dragging')) return;
    place.classList.add('dragging');
    place.scrollTo(to.left, to.top);
  });
  place.addEventListener('pointerup', drop);
  place.addEventListener('pointercancel', drop);
  place.addEventListener('lostpointercapture', drop);
}

export function mountClose(section, { text, still, back, walk }) {
  const title = el('h2', { tabindex: '-1' });
  const who = el('p', { class: 'who' });
  const when = el('time');
  const size = el('p', { class: 'size' });
  const said = el('p', { class: 'said' });
  const note = el('p', { class: 'said note' });
  const againKey = key(() => (reading ? wake() : touch()));
  const closerKey = key(() => read(!reading));
  const backKey = key(back);
  const wholeKey = key(() => read(false));
  const under = el('p');
  const turn = [['←', text.before, -1], ['→', text.next, 1]].map(([sign, name, by]) => (
    el('button', { type: 'button', 'aria-label': name, title: name, text: sign, on: { click: () => walk(by) } })));
  const place = el('div', { class: 'place', role: 'group', tabindex: '-1', on: { click: () => touch() } });
  section.append(el('div', { class: 'about' }, title, who, el('p', { class: 'when' }, when), size, said, note, el('div', { class: 'keys' }, el('div', { class: 'turn' }, ...turn), againKey, closerKey, backKey)), place,
    el('footer', { class: 'under' }, under, wholeKey));
  say(backKey, text.back);
  say(wholeKey, text.whole);

  let piece = null;
  let reading = false;
  let waking = null;

  const wakes = (now) => {
    waking = now;
    say(againKey, now ? text.finish : text.again);
  };
  const stop = () => { waking?.abort(); wakes(null); };
  const ink = () => getComputedStyle(section).getPropertyValue('--ink').trim();

  /** An empty canvas for the piece with lines of `line` px, in its place. */
  const lay = (line) => {
    const canvas = el('canvas', { role: 'img', 'aria-label': [piece.title, (piece.author || piece.with) && signed(piece, text)].filter(Boolean).join(' — ') });
    canvas.style.width = `${piece.cols * CELL * line}px`;
    canvas.style.height = `${piece.rows * line}px`;
    place.replaceChildren(canvas);
    return canvas;
  };
  const room = () => ({ width: place.clientWidth, height: place.clientHeight });
  const fitting = () => near(piece, room());
  const whole = (canvas) => painter(canvas, piece, ink()).whole(cellsOf(piece.frames[0].lines, piece.wide));
  const reads = (on) => {
    const was = reading;
    reading = on;
    // Read closely, the piece has the whole room to itself.
    section.classList.toggle('reading', on);
    place.classList.toggle('reading', on);
    // And it takes the keyboard itself, so that the arrow keys move about in it. The key that leads back can only
    // take it once it is there again.
    if (on) { place.tabIndex = 0; place.focus(); }
    else if (was) { place.tabIndex = -1; closerKey.focus(); }
    say(closerKey, on ? text.whole : text.closer);
  };

  async function wake() {
    stop();
    reads(false);
    const mine = new AbortController();
    wakes(mine);
    const canvas = lay(fitting());
    await (piece.page ? playPage(canvas, piece, mine.signal, still) : play(canvas, piece, ink(), { still, signal: mine.signal }));
    if (waking === mine) wakes(null);
  }

  function read(on) {
    stop();
    reads(on);
    const canvas = lay(on ? readAt(piece, room()) : fitting());
    // The light and dark of a still page are in the page, not in its text.
    if (piece.still && !on) playPage(canvas, piece, new AbortController().signal, true);
    else whole(canvas);
  }

  /** A click on the piece: while it wakes, it is there at once; at rest, it wakes again. Read closely, it is only moved about. */
  function touch() {
    if (reading) return;
    if (waking) read(false);
    else wake();
  }

  draggable(place, () => reading);

  return {
    /** `ends` says whether this is the first piece, and whether it is the last; `arriving`, that the visitor comes from the corridor. */
    show(next, ends, arriving) {
      piece = next;
      turn.forEach((button, side) => { button.disabled = ends[side]; });
      const held = turn.some((button) => button.disabled && button === document.activeElement);
      mark(section, 'data-palette', piece.palette || 'bone');
      section.hidden = false;
      say(title, piece.title);
      mark(place, 'aria-label', piece.title);
      if (arriving || held) title.focus({ preventScroll: true });
      say(who, signed(piece, text));
      say(under, [piece.title, (piece.author || piece.with) && signed(piece, text), piece.date].filter(Boolean).join(' · '));
      say(when, piece.date || '');
      mark(when, 'datetime', piece.date || null);
      when.parentElement.hidden = !piece.date;
      say(size, text.size(piece.cols, piece.rows, piece.frames.length));
      for (const [node, words] of [[said, piece.epigraph], [note, piece.note]]) {
        say(node, words);
        node.hidden = !words;
      }
      wake();
      // A piece that can be read from where one stands needs no second look. Asked only now: waking has ended any
      // close reading, so the place is the one a piece has up close.
      closerKey.hidden = fitting() >= READING - 3;
    },
    reading: () => reading,
    read: () => { if (!closerKey.hidden) read(!reading); },
    hide() {
      stop();
      reading = false;
      section.classList.remove('reading');
      place.classList.remove('reading', 'dragging');
      place.tabIndex = -1;
      place.replaceChildren();
      section.hidden = true;
    },
  };
}
