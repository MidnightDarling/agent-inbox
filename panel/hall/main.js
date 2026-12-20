// The hall: the corridor with every piece, and one piece up close.

import { el, mark, picture } from '../scripts/dom.js';
import { requests } from '../wake/requests.js';
import { mountClose } from './close.js';
import { neighbour, wayOut } from './model.js';
import { TEXTS } from './strings.js';
import { mountWall } from './wall.js';

const CROSS = '<svg aria-hidden="true" width="15" height="15" viewBox="0 0 15 15"><path d="M4.2 4.2l6.6 6.6M10.8 4.2l-6.6 6.6" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>';
const LEAVE = 450;

const room = document.getElementById('room');
const corridor = document.getElementById('corridor');
const ruler = document.getElementById('ruler');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

function leaving(host) {
  let gone = false;
  return () => {
    if (gone) return;
    gone = true;
    room.toggleAttribute('data-on', false);
    setTimeout(() => host.leave(), still ? 0 : LEAVE);
  };
}

/** The keys of the hall. One that is held down does not step out twice or flicker between two views. */
function listen({ out, walk, read, reading }) {
  const once = { Escape: out, z: read };
  const held = { ArrowLeft: () => walk(-1), ArrowRight: () => walk(1) };
  document.addEventListener('keydown', (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const name = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    // While a piece is read closely, the arrow keys move about in it.
    const act = once[name] ?? (reading() ? null : held[name]);
    if (!act) return;
    event.preventDefault();
    if (!event.repeat || name in held) act();
  });
}

async function open(host, leave, visitor) {
  const { language, pieces } = await host.hall();
  const text = TEXTS[language] ?? TEXTS.en;
  document.documentElement.lang = language in TEXTS ? language : 'en';
  const cross = room.querySelector('.light');
  mark(cross, 'aria-label', text.leave);
  cross.title = text.leave;
  await document.fonts.load('12px "JetBrains Mono"');

  let up = -1;
  const close = mountClose(document.getElementById('close'), { text, still, back: () => stepBack(), walk: (by) => walk(by) });
  const wall = mountWall(corridor, ruler, { pieces, text, still, stepUp: (index) => stepUp(index), openFolder: () => host.folder() });

  function stepUp(index) {
    const arriving = up < 0;
    up = index;
    wall.light(index);
    corridor.hidden = true;
    close.show(pieces[index], [index === 0, index === pieces.length - 1], arriving);
  }
  function stepBack() {
    const from = up;
    up = -1;
    close.hide();
    corridor.hidden = false;
    wall.stand(from);
  }
  function walk(by) {
    if (up < 0) { wall.walk(by); return; }
    const next = neighbour(up, by, pieces.length);
    if (next !== up) stepUp(next);
  }
  Object.assign(visitor, {
    out: () => ({ hall: leave, reading: () => close.read(), piece: stepBack })[wayOut(up, close.reading())](), walk, read: () => { if (up >= 0) close.read(); }, reading: () => up >= 0 && close.reading(),
  });
  // A mark on the ruler leads to its piece, up close too.
  ruler.addEventListener('click', (event) => {
    const index = [...ruler.children].indexOf(event.target.closest('.mark'));
    if (up >= 0 && index >= 0) stepUp(index);
  });
}

async function start() {
  document.documentElement.dataset.host = 'window';
  const host = await requests('hall');
  const leave = leaving(host);
  // The way out works before anything else does.
  const visitor = { out: leave, walk: () => {}, read: () => {}, reading: () => false };
  listen({ out: () => visitor.out(), walk: (by) => visitor.walk(by), read: () => visitor.read(), reading: () => visitor.reading() });
  room.querySelector('.lights').append(el('button', { type: 'button', class: 'light', on: { click: leave } }, picture(CROSS)));
  try {
    await open(host, leave, visitor);
    room.toggleAttribute('data-on', true);
    await host.here();
  } catch (error) {
    console.error('The hall could not be shown:', error);
    leave();
  }
}

start();
