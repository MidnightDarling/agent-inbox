// The way into the panel: a small raised dark key whose label is a grid of dots. Under the pointer the dots make
// way and the field's characters rain through in a circle around it; a press floods the key with rain and a
// word is decoded letter by letter, and then the panel follows. Strictly black and white, and no glow: the
// light is the characters. It draws only while something is happening to it. The behaviour and the layering
// follow a reference design known as the "Matrix Button"; the drawing here is our own.

import { LETTER, span, spell } from '../scripts/dots.js';
import { SIGNS } from './field.js';

/** The key, in px: its width, height and the pitch of its dots. */
export const KEY = { wide: 112, tall: 24, pitch: 2 };
/** What its dots spell, in every language: letters of five dots by seven hold no other script. The key's name for a reader of the screen is in strings.js. */
export const SPELLS = 'LISTEN';
/** Seconds after the press: when the word's first letter starts to turn, and when everything has been said. */
export const TIMES = { first: .32, between: .07, turning: .3, held: .5 };
/** How far around the pointer the rain shows, the columns' distance, the rows' distance, and a glyph's size, in px. */
/** How long, in seconds, the rain under a pointer that has stopped goes on in the default motion. */
export const LINGER = 1.6;
const REACH = 30;
const [COLUMN, ROW, GLYPH] = [7, 8, 7];
const RAIN = `${SIGNS}0123456789`;
const INK = '242,241,238';

const clamp = (value) => Math.max(0, Math.min(1, value));
const ramp = (time, from, lasts) => clamp((time - from) / lasts);

/** A fixed number in [0, 1) for up to three whole numbers: the rain is the same every time. */
export function hash(a, b, c = 0) {
  let mixed = Math.imul(a + 1, 0x9e3779b1) ^ Math.imul(b + 1, 0x85ebca6b) ^ Math.imul(c + 1, 0xc2b2ae35);
  mixed = Math.imul(mixed ^ (mixed >>> 15), 0x2c1b3c6d);
  return ((mixed ^ (mixed >>> 12)) >>> 0) / 4294967296;
}

/** Whether it still rains under the pointer, `since` seconds after it last moved: always in the rich setting, a moment otherwise. */
export const lively = (rich, since) => rich || since < LINGER;

/** When the letter in place `index` of the word locks, in seconds after the press. */
export const locks = (index) => TIMES.first + TIMES.turning + index * TIMES.between;
/** When the whole word has been decoded and held, so that the panel may follow. */
export const said = (word) => locks(word.length - 1) + TIMES.held;

/** How far inside the key's edge a point is, in px (negative outside). */
function inside(x, y) {
  const round = KEY.tall / 2;
  const [dx, dy] = [Math.abs(x - KEY.wide / 2) - (KEY.wide / 2 - round), Math.abs(y - round)];
  return round - Math.hypot(Math.max(dx, 0), dy);
}

/**
 * The dots of the key: a grid that stands evenly about its middle, each dot lit where a letter of the word has
 * one. The word is set out in the middle of the grid, dot for dot.
 */
function dots(word) {
  // As many dots as fit, less one where the word would otherwise stand half a dot off the middle.
  const fit = (room, needed) => {
    const count = Math.floor(room / KEY.pitch) + 1;
    return count - ((count - needed) % 2);
  };
  const [across, down] = [fit(KEY.wide - 2 * KEY.pitch, span(word)), fit(KEY.tall - 8, LETTER.down)];
  const [left, top] = [(across - span(word)) / 2, (down - LETTER.down) / 2];
  const lit = new Set(spell(word).map(([x, y]) => `${left + x},${top + y}`));
  const [x0, y0] = [(KEY.wide - (across - 1) * KEY.pitch) / 2, (KEY.tall - (down - 1) * KEY.pitch) / 2];
  const made = [];
  for (let row = 0; row < down; row += 1) {
    for (let column = 0; column < across; column += 1) {
      const [x, y] = [x0 + column * KEY.pitch, y0 + row * KEY.pitch];
      if (inside(x, y) >= 1.5) made.push({ x, y, lit: lit.has(`${column},${row}`) });
    }
  }
  return made;
}

/** The key itself: a top-lit dark gradient and a rim that is brightest along its top edge. */
function plate(ctx, hover, ready) {
  const fill = ctx.createLinearGradient(0, 0, 0, KEY.tall);
  fill.addColorStop(0, ready ? '#202023' : '#141416');
  fill.addColorStop(1, ready ? '#141416' : '#101012');
  ctx.beginPath();
  ctx.roundRect(.5, .5, KEY.wide - 1, KEY.tall - 1, KEY.tall / 2);
  ctx.fillStyle = fill;
  ctx.fill();
  const rim = ctx.createLinearGradient(0, 0, 0, KEY.tall);
  rim.addColorStop(0, `rgba(255,255,255,${(ready ? .2 : .08) + .3 * hover})`);
  rim.addColorStop(.4, `rgba(255,255,255,${.03 + .2 * hover})`);
  rim.addColorStop(1, `rgba(255,255,255,${.06 + .16 * hover})`);
  ctx.strokeStyle = rim;
  ctx.lineWidth = 1;
  ctx.stroke();
}

/** The label's dots. Under the pointer they make way for the rain; `show` fades them all. */
function label(ctx, made, { hover, x, y, show, ready }) {
  for (const dot of made) {
    const near = hover * clamp(1 - (Math.hypot(dot.x - x, dot.y - y) - REACH * .55) / (REACH * .45));
    const alpha = (dot.lit ? (ready ? .92 : .3) : .1) * (1 - near * .85) * show;
    if (alpha < .01) continue;
    ctx.fillStyle = `rgba(${INK},${alpha})`;
    ctx.beginPath();
    ctx.arc(dot.x, dot.y, dot.lit ? .78 : .46, 0, 7);
    ctx.fill();
  }
}

/** The rain: columns of the field's characters, each with a white head and a trail that fades behind it. */
function rain(ctx, { time, hover, x, y, flood }) {
  const fast = 1 + 1.2 * flood;
  ctx.font = `500 ${GLYPH}px "JetBrains Mono", monospace`;
  for (let column = 0, cx = 3.5; cx < KEY.wide; column += 1, cx += COLUMN) {
    const head = (time * (90 + 150 * hash(column, 1)) * fast + 200 * hash(column, 2)) % (KEY.tall + 90) - 14;
    for (let row = 0, cy = 4; cy < KEY.tall; row += 1, cy += ROW) {
      const behind = head - cy;
      const trail = behind >= 0 && behind < 90 ? Math.exp(-behind / 24) : 0;
      const near = hover * clamp(1 - (Math.hypot(cx - x, cy - y) - REACH * .6) / (REACH * .4));
      const alpha = Math.max(near * (.16 + .84 * trail) * (1 - flood), flood * (.1 + .9 * trail));
      if (alpha < .03) continue;
      const turn = Math.floor(time * 14 * fast + 9 * hash(column, row));
      ctx.fillStyle = behind >= 0 && behind < ROW ? `rgba(255,255,255,${alpha})` : `rgba(${INK},${alpha})`;
      ctx.fillText(RAIN[Math.floor(hash(column, row, turn) * RAIN.length)], cx, cy);
    }
  }
}

/** After a press: a flash, a dark band across the middle, and the word decoded letter by letter in the name's typeface. */
function decode(ctx, word, since, time) {
  ctx.fillStyle = `rgba(${INK},${.2 * Math.exp(-7 * since)})`;
  ctx.fillRect(0, 0, KEY.wide, KEY.tall);
  const band = ramp(since, TIMES.first - .06, .3);
  ctx.fillStyle = `rgba(10,10,12,${.84 * band})`;
  ctx.fillRect(0, KEY.tall / 2 - 8, KEY.wide, 16);
  ctx.font = '400 12px Workbench, "JetBrains Mono", monospace';
  const step = 11;
  [...word].forEach((letter, index) => {
    const starts = TIMES.first + index * TIMES.between;
    if (since < starts) return;
    const locked = since >= locks(index);
    const shown = locked ? letter : RAIN[Math.floor(hash(index, 9, Math.floor(time * 22)) * RAIN.length)];
    ctx.fillStyle = `rgba(${locked ? '255,255,255' : INK},${ramp(since, starts, .1) * (locked ? 1 : .7)})`;
    ctx.fillText(shown, KEY.wide / 2 + (index - (word.length - 1) / 2) * step, KEY.tall / 2 + 1);
  });
}

/** One picture of the key for a state: its plate, its dots, the rain inside it and, after a press, the word. */
function draw(ctx, made, word, state) {
  const { since, hover, ready } = state;
  const flood = since < 0 ? 0 : ramp(since, 0, .15);
  ctx.clearRect(0, 0, KEY.wide, KEY.tall);
  plate(ctx, hover, ready);
  label(ctx, made, { ...state, show: 1 - flood });
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(1, 1, KEY.wide - 2, KEY.tall - 2, KEY.tall / 2 - 1);
  ctx.clip();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  if (hover > .01 || flood > 0) rain(ctx, { ...state, flood });
  if (since >= 0) decode(ctx, word, since, state.time);
  ctx.restore();
}

/** A canvas in `button`, as sharp as the screen, with the key's own measures. */
function surface(button) {
  const canvas = button.appendChild(document.createElement('canvas'));
  const scale = Math.max(1, window.devicePixelRatio || 1);
  [canvas.width, canvas.height] = [KEY.wide * scale, KEY.tall * scale];
  canvas.setAttribute('aria-hidden', 'true');
  const ctx = canvas.getContext('2d');
  ctx.scale(scale, scale);
  return { canvas, ctx };
}

/** A press that is being played out, as the moment it was made, or -1: it is kept only while there is something to go in for. */
export const kept = (pressed, ready) => (ready ? pressed : -1);

/**
 * Bring the key to life in `button`. A press decodes `word` and then calls `enter()`.
 * With `still` nothing rains: a press enters at once. In the default motion the rain under the pointer stops a
 * moment after the pointer does; with `rich` it goes on while the pointer is there. Returns `ready(on)`, which says whether there is
 * something to go in for: until then the key is sunk, dim, and does not answer.
 */
export function mountGate(button, { word, enter, still, rich }) {
  const { canvas, ctx } = surface(button);
  const made = dots(SPELLS);
  let [on, over, hover, x, y, pressed, running, last, entered, moved] = [false, false, 0, -200, -200, -1, false, 0, false, 0];
  const rest = () => draw(ctx, made, word, { time: 0, since: -1, hover: 0, x, y, ready: on });

  function frame(now) {
    const time = now / 1000;
    const raining = on && over && lively(rich === true, time - moved);
    hover += ((raining ? 1 : 0) - hover) * (1 - Math.exp(-Math.min(.05, time - (last || time)) * 9));
    last = time;
    const since = pressed < 0 ? -1 : time - pressed;
    draw(ctx, made, word, { time, since, hover, x, y, ready: on });
    if (since >= said(word) && !entered) {
      entered = true;
      enter();
    }
    // It goes on drawing only while it rains under the pointer or a press is being played out.
    running = hover > .01 || raining || (pressed >= 0 && !entered);
    if (running) requestAnimationFrame(frame);
  }
  const wake = () => {
    if (running) return;
    [running, last] = [true, 0];
    requestAnimationFrame(frame);
  };
  button.addEventListener('pointermove', (event) => {
    const box = canvas.getBoundingClientRect();
    [x, y, over, moved] = [event.clientX - box.left, event.clientY - box.top, true, performance.now() / 1000];
    if (on && !still) wake();
  });
  button.addEventListener('pointerleave', () => { over = false; });
  button.addEventListener('click', () => {
    if (!on || pressed >= 0) return;
    if (still) { enter(); return; }
    pressed = performance.now() / 1000;
    wake();
  });
  rest();
  return (ready) => {
    if (ready === on) return;
    on = ready;
    // A press made while something was connected does not lead in once nothing is: it has to be made again.
    pressed = kept(pressed, on);
    button.disabled = !on;
    rest();
  };
}
