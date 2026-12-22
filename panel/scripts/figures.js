// The small figure that stands for each app beside a reply: Clawd for Claude,
// the four-point star for Antigravity, the head or photo of the bot that spoke for Grok, the face of
// the agent that spoke for Hermes, and the app's own mark for the rest.

import { el, picture } from './dom.js';
import { dim } from './feel.js';
import { headOf } from './model/heads.js';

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
  ag: () => el('span', { class: 'gem' }, el('i', { class: 'gw' }, el('b')), el('i', { class: 'gm' }, el('b')), el('b', { class: 'gs' })),
};

const glyph = (id) => el('span', { class: 'g3' }, el('span', { class: `mk m-${id}` }));

const SVG = 'http://www.w3.org/2000/svg';

function shape(name, attributes) {
  const node = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

/** The head of one of Grok's bots: its outline in its color, and two eyes. */
function head(bot) {
  const look = headOf(bot);
  const node = shape('svg', { class: 'head', viewBox: '-1 -1 2 2', width: 17, height: 17 });
  node.style.setProperty('--tint', look.fill);
  node.append(...look.pieces.map((d) => shape('path', { class: 'hs', d })), ...look.eyes.map((eye) => shape('ellipse', { class: 'he', ...eye })));
  return node;
}

/**
 * The face of one of Hermes's agents, or of one of Grok's bots with a photo: the picture it was given there, or else a ball in its
 * color. The picture is our own circle around the user's image; the ball is our own drawing.
 */
function agentFace({ color, picture: image }) {
  if (image) {
    const node = el('span', { class: 'face' }, el('img', { src: image, alt: '', draggable: 'false' }));
    if (color) node.style.setProperty('--tint', color);
    return node;
  }
  const node = shape('svg', { class: 'head ball', viewBox: '-1 -1 2 2', width: 17, height: 17 });
  node.style.setProperty('--tint', color);
  node.append(shape('circle', { class: 'hs', r: 0.86 }), shape('ellipse', { class: 'hl', cx: -0.28, cy: -0.36, rx: 0.3, ry: 0.18 }));
  return node;
}

/**
 * An app's figure, the head of `bot` when the reply came from one of Grok's bots, or the face of
 * the agent that said it when Hermes gave that agent one. `light(on)` makes it bright or sinks it
 * into the panel; one that was bright lets go of its light slowly.
 */
export function figure(id, bot = null, face = null) {
  const made = bot?.photo ? () => agentFace({ color: null, picture: bot.photo }) : bot && typeof bot === 'object' ? () => head(bot) : face?.picture || face?.color ? () => agentFace(face) : (OWN[id] ?? (() => glyph(id)));
  const node = made();
  node.setAttribute('aria-hidden', 'true');
  let bright = false;
  const light = (on) => {
    const sink = () => node.classList.toggle('off', !on);
    if (bright && !on) dim(node, sink);
    else sink();
    bright = on;
  };
  return { node, light };
}

/** An app's mark in one flat colour, taken from the text colour around it. */
export const flatMark = (id) => el('span', { class: `mark m-${id}`, 'aria-hidden': 'true' });
