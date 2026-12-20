// The wake screen: shows the piece the window hands over, then gives way to the panel.

import { play } from './play.js';

const REST = 2600;
const LEAVE = 600;
// A page that never says it has come to rest is taken to be resting after this long.
const PAGE_AT_MOST = 20000;
// How long a still page takes to come out of the dark, and is then left to be read.
const EMERGE = 4000;
const READ = 5000;
const SKIP = { 'zh-CN': '点一下，进收件箱', en: 'Click to open the inbox', de: 'Klicken öffnet den Posteingang' };

const plate = document.getElementById('plate');
const canvas = document.getElementById('art');
const over = new AbortController();
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
const skipped = new Promise((resolve) => { over.signal.addEventListener('abort', resolve, { once: true }); });

function bridge() {
  if (window.pywebview?.api?.piece) return window.pywebview.api;
  return new Promise((resolve) => {
    window.addEventListener('pywebviewready', () => resolve(window.pywebview.api), { once: true });
  });
}

/** One of our own pieces that is a page: it plays itself and sends word when it rests. A still one comes out of the dark, with time to read it. */
function playPage({ page, title, still: unmoving }) {
  const frame = document.createElement('iframe');
  frame.className = 'page';
  frame.title = title;
  frame.setAttribute('sandbox', 'allow-scripts');
  const rested = new Promise((resolve) => {
    window.addEventListener('message', (event) => {
      if (event.source === frame.contentWindow && event.data === 'rested') resolve();
    });
  });
  frame.src = page;
  canvas.replaceWith(frame);
  if (unmoving) {
    if (!still) frame.animate([{ opacity: 0 }, { opacity: 1 }], { duration: EMERGE, easing: 'ease-in' });
    return wait(EMERGE + READ);
  }
  return Promise.race([rested, wait(PAGE_AT_MOST)]);
}

function describe(piece) {
  const named = piece.author ? `${piece.title} — ${piece.author}` : piece.title;
  document.getElementById('title').textContent = named;
  document.getElementById('skip').textContent = SKIP[piece.language] ?? SKIP.en;
  document.documentElement.lang = piece.language in SKIP ? piece.language : 'en';
  document.documentElement.dataset.palette = piece.palette;
  canvas.setAttribute('aria-label', named);
}

async function show(piece) {
  describe(piece);
  await Promise.all([document.fonts.load('12px "JetBrains Mono"'), document.fonts.ready]);
  // It may have been clicked away while the typeface was loading.
  if (over.signal.aborted) return;
  const ink = getComputedStyle(document.documentElement).getPropertyValue('--ink').trim();
  plate.toggleAttribute('data-on', true);
  await (piece.page ? playPage(piece) : play(canvas, piece, ink, { still, signal: over.signal }));
  await wait(REST);
}

async function start() {
  plate.addEventListener('click', () => over.abort());
  window.addEventListener('keydown', (event) => {
    if (['Escape', 'Enter', ' '].includes(event.key)) over.abort();
  });
  const window_ = await bridge();
  try {
    await Promise.race([show(await window_.piece()), skipped]);
    plate.toggleAttribute('data-on', false);
    await wait(still ? 0 : LEAVE);
  } finally {
    over.abort();
    await window_.done();
  }
}

start();
