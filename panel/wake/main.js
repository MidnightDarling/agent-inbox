// The wake screen: shows the piece the window hands over, then gives way to the panel.

import { playPage } from './page.js';
import { play } from './play.js';
import { requests } from './requests.js';

const REST = 2600;
// A still page is there to be read.
const READ = 7600;
const LEAVE = 600;
const SKIP = { 'zh-CN': '点一下，进收件箱', en: 'Click to open the inbox', de: 'Klicken öffnet den Posteingang' };

const plate = document.getElementById('plate');
const canvas = document.getElementById('art');
const over = new AbortController();
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
const skipped = new Promise((resolve) => { over.signal.addEventListener('abort', resolve, { once: true }); });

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
  await (piece.page ? playPage(canvas, piece, over.signal, still) : play(canvas, piece, ink, { still, signal: over.signal }));
  await wait(piece.still ? READ : REST);
}

async function start() {
  plate.addEventListener('click', () => over.abort());
  window.addEventListener('keydown', (event) => {
    if (['Escape', 'Enter', ' '].includes(event.key)) over.abort();
  });
  const host = await requests('piece');
  try {
    await Promise.race([show(await host.piece()), skipped]);
    plate.toggleAttribute('data-on', false);
    await wait(still ? 0 : LEAVE);
  } finally {
    over.abort();
    await host.done();
  }
}

start();
