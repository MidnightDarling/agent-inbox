// The small figure that stands for each app beside a reply: Clawd for Claude, a blue ball for
// Kimi, the four-point star for Antigravity, and the app's own mark for the rest.

import { el, picture } from './dom.js';

const CLAWD = `
<svg class="clawd" width="18" height="12" viewBox="0 0 12 8" shape-rendering="crispEdges">
  <path class="cb" d="M2 0h8v2h2v2h-2v2H2V4H0V2h2z"/>
  <path class="ch" d="M2 0h8v1H2z"/>
  <path class="cl la" d="M2 6h1v2H2zM7 6h1v2H7z"/>
  <path class="cl lb" d="M4 6h1v2H4zM9 6h1v2H9z"/>
  <rect class="ce" x="3" y="1" width="1" height="1"/>
  <rect class="ce" x="8" y="1" width="1" height="1"/>
</svg>`;

const OWN = {
  claude: () => picture(CLAWD),
  kimi: () => el('span', { class: 'orb' }, el('i'), el('i')),
  ag: () => el('span', { class: 'gem' }, el('i', { class: 'gw' }, el('b')), el('i', { class: 'gm' }, el('b')), el('b', { class: 'gs' })),
};

const glyph = (id) => el('span', { class: 'g3' }, el('span', { class: `mk m-${id}` }));

/** An app's figure. `light(on)` makes it bright or sinks it into the panel. */
export function figure(id) {
  const node = (OWN[id] ?? (() => glyph(id)))();
  node.setAttribute('aria-hidden', 'true');
  return { node, light: (on) => node.classList.toggle('off', !on) };
}

/** An app's mark in one flat colour, taken from the text colour around it. */
export const flatMark = (id) => el('span', { class: `mark m-${id}`, 'aria-hidden': 'true' });
