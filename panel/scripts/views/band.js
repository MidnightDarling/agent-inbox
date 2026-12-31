// The line beside an agent's steps. At rest it is a hair of the agent's colour, with a point for each stage and an open ring
// where the agent is now; what is still to come is the same hair without the colour. Each thing the agent does sends one soft
// stretch of light down the line, once, and then the line is still again. Round the ring a light goes for as long as the agent
// is at work (ring.js). GPT's line is of quicksilver instead, and a bead of it is its light (mercury.js).

import { el, shape } from '../dom.js';
import { still } from '../feel.js';
import { HIGH, beadOf, column, metals } from './mercury.js';
import { turningAt } from './ring.js';

/** Where the line runs, from the left: under the agent's figure, and beside it where it bends out to what is being done. */
const MAIN = 25.5;
const SIDE = 38;
/** How far the line takes to bend out, and the ring where the agent is. */
const TURN = 44;
const RING = 5;
/** How long a light is on its way, in ms, and how far from its middle its last glimmer reaches, in px. */
const TRAVEL = 1900;
const REACH = 46;
/** A light is made of strokes over one another: how long each is, how wide, and how strong. Their ends make it soft. */
const LIGHT = [[92, 1.4, 0.16], [74, 1.5, 0.2], [56, 1.6, 0.26], [38, 1.7, 0.34], [22, 1.8, 0.42], [84, 4.5, 0.05], [56, 4.5, 0.07], [30, 4.5, 0.08], [70, 10, 0.022], [38, 10, 0.03]];

/** Where a line is seen, the same as for the light on a ring (way.css). A light that sets out where nobody sees it costs as much as one that is seen, and on a page that is hidden it never arrives: they would pile up. */
const SEEN = 'html:not([data-paused]) .shell:not(.small) .view.on .grp:not(.shut) .item.open .band';

let made = 0;

const ease = (t) => { const s = Math.min(1, Math.max(0, t)); return s * s * s * (s * (s * 6 - 15) + 10); };
const path = (points) => `M${points.map(({ x, y }) => `${x.toFixed(2)} ${y.toFixed(2)}`).join('L')}`;

/**
 * The course of a line. `marks` are the places it passes, from the top: `y` and `kind` (past, here, ahead, deed, earlier).
 * Answers the points of its lit part, how long that is, and where the ring stands (null once the way is over).
 */
export function courseOf(marks, fullBend = false) {
  const here = marks.find((mark) => mark.kind === 'here');
  const deeds = marks.filter((mark) => mark.kind === 'deed');
  const at = deeds.at(-1) ?? here;
  // Even a single tool gets the full indent. Finish the curve just before its ring.
  const turn = fullBend && deeds.length === 1 ? at.y - here.y - RING - 4 : TURN;
  const x = (y) => MAIN + (deeds.length ? (SIDE - MAIN) * ease((y - here.y - 4) / turn) : 0);
  const ring = here ? { x: x(at.y), y: at.y } : null;
  const end = ring ? ring.y - RING : marks.at(-1).y + 14;
  const points = [];
  for (let y = 0; y < end; y += 2) points.push({ x: x(y), y });
  points.push({ x: x(end), y: end });
  const long = points.reduce((sum, point, i) => (i ? sum + Math.hypot(point.x - points[i - 1].x, point.y - points[i - 1].y) : 0), 0);
  return { points, long, ring, bent: deeds.length > 0 };
}

/** What is still to come: from the ring back to the main line, and down to the last stage. */
function comingPath({ ring }, ahead) {
  const top = ring.y + RING + 1;
  const last = ahead.at(-1).y;
  return ring.x === MAIN ? `M${MAIN} ${top}V${last}` : `M${ring.x} ${top}C${ring.x} ${top + 12} ${MAIN} ${top + 7} ${MAIN} ${top + 21}V${last}`;
}

/** How a light goes: it sets out `wait` ms from now, softly, and arrives as softly. */
const going = (wait) => ({ duration: TRAVEL, delay: wait, easing: 'cubic-bezier(.45, .05, .5, .95)', fill: 'both' });

/** A bead of quicksilver runs down the line, and comes to rest in the ring. */
function rollBead(light, points, id, wait) {
  const { node, places } = beadOf(id, points);
  light.append(node);
  return [node.animate(places.map((transform) => ({ transform })), going(wait))];
}

/** A stretch of light runs down the line. */
function runLight(light, { points, long }, wait) {
  const d = path(points);
  return LIGHT.map(([length, width, strong], at) => {
    const stroke = shape('path', { d, 'stroke-width': width, 'stroke-dasharray': `${length} ${Math.ceil(long + 2 * REACH + length)}`, opacity: strong, class: at < 5 ? 'heart' : 'glow' });
    light.append(stroke);
    const middle = (place) => ({ strokeDashoffset: `${(length / 2 - place).toFixed(1)}px` });
    return stroke.animate([middle(-REACH), middle(long + REACH)], going(wait));
  });
}

/** One light goes down the line, `wait` ms from now. It takes itself off the page at its end. */
function send(layer, course, id, wait, metal) {
  const { ring } = course;
  const light = shape('g', { class: 'band-light', mask: `url(#${id})` });
  const runs = metal ? rollBead(light, course.points, id, wait) : runLight(light, course, wait);
  layer.append(light);
  const gone = () => light.remove();
  Promise.all(runs.map((run) => run.finished)).then(gone, gone);
  if (!ring) return;
  const answer = shape('g', { class: 'band-answer', opacity: 0 });
  answer.append(shape('circle', { cx: ring.x, cy: ring.y, r: 20, fill: `url(#${id}-halo)` }), shape('circle', { cx: ring.x, cy: ring.y, r: RING, class: 'lit' }), shape('circle', { cx: ring.x, cy: ring.y, r: 1.8, class: 'seed' }));
  layer.append(answer);
  const over = () => answer.remove();
  answer.animate([{ opacity: 0 }, { opacity: 1, offset: 0.18 }, { opacity: 0 }], { duration: 900, delay: wait + TRAVEL * 0.8, easing: 'ease-out', fill: 'both' }).finished.then(over, over);
}

/** The line for one way, of quicksilver if `metal`. `draw(marks, height, asks, individual)` lays it out, `asks` where the agent waits for the user; `light(count)` lets that many lights run down it, one after the other, where it is seen. */
export function bandPart(metal = false, fullBend = false) {
  const id = `band-${++made}`;
  const svg = shape('svg', { width: 60, height: 0, 'aria-hidden': 'true' });
  const node = el('div', { class: 'band' }, svg);
  // The lights have a layer of their own: one that is on its way goes on while the line under it is laid out anew.
  const [lines, lights] = [shape('g', {}), shape('g', {})];
  svg.append(lines, lights);
  let course = null;
  let laid = null;
  let flow = null;
  const draw = (marks, height, asks, individual = false) => {
    const as = JSON.stringify([marks, asks, individual]);
    if (as === laid) return;
    laid = as;
    course = courseOf(marks, fullBend || individual);
    const d = path(course.points);
    const end = course.points.at(-1).y;
    const fade = shape('linearGradient', { id: `${id}-fade`, gradientUnits: 'userSpaceOnUse', x1: 0, x2: 0, y1: 0, y2: end });
    // It comes up out of the figure. A way that is over goes out again below its last stage.
    fade.append(...[[0, 0], [Math.min(0.5, 34 / end), 1], [course.ring ? 1 : 1 - 14 / end, 1], [1, course.ring ? 1 : 0]].map(([offset, much]) => shape('stop', { offset, 'stop-color': '#fff', 'stop-opacity': much })));
    const mask = shape('mask', { id, maskUnits: 'userSpaceOnUse', x: 0, y: 0, width: 60, height: end + 1 });
    mask.append(shape('rect', { x: 0, y: 0, width: 60, height: end + 1, fill: `url(#${id}-fade)` }));
    const halo = shape('radialGradient', { id: `${id}-halo` });
    halo.append(...[[0, 0.26], [0.3, 0.13], [0.65, 0.035], [1, 0]].map(([offset, much]) => shape('stop', { offset, class: 'glimmer', 'stop-opacity': much })));
    const defs = shape('defs', {});
    defs.append(fade, mask, halo);
    const rest = shape('g', { mask: `url(#${id})` });
    const ahead = marks.filter((mark) => mark.kind === 'ahead' && (!course.ring || mark.y > course.ring.y));
    const points = marks.filter((mark) => mark.kind === 'past' || (mark.kind === 'here' && course.bent));
    let fill = null;
    if (metal) {
      const drops = points.map(({ y }) => y);
      const made = column(id, course.points, drops);
      defs.append(...metals(id, course.points, drops));
      rest.append(shape('path', { d, class: 'air' }), ...made.parts);
      flow = made.flow;
    } else {
      // The reply owns the colour. The gradient belongs to this SVG, whose height changes with the drawer.
      const grok = node.closest('.v-build, .v-grok');
      if (grok) fill = grokLine(grok.classList.contains('v-build'), id, end, d, defs, rest);
      else rest.append(shape('path', { d, class: 'air' }), shape('path', { d, class: 'hair' }));
    }
    svg.setAttribute('height', height);
    lines.replaceChildren(defs, rest,
      ...(ahead.length && course.ring ? [shape('path', { d: comingPath(course, ahead), class: 'coming' })] : []),
      ...ahead.map(({ y }) => shape('circle', { cx: MAIN, cy: y, r: 1.8, class: 'unmade' })),
      ...(metal ? [] : points).map(({ y }) => shape('circle', { cx: MAIN, cy: y, r: 2.4, class: 'stop', ...(fill && { fill }) })),
      ...(course.ring ? [shape('circle', { cx: course.ring.x, cy: course.ring.y, r: RING, class: asks ? 'ring asks' : 'ring', ...(metal && !asks ? { style: `stroke: url(#${id}-ring)` } : {}) })] : []));
    node.replaceChildren(svg, ...(course.ring && !asks ? [turningAt(RING, course.ring)] : []));
  };
  const light = (count) => {
    if (!course || still() || !node.matches(SEEN)) return;
    for (let at = 0; at < count; at += 1) send(lights, course, id, at * 420, metal);
    if (count) flow?.animate([{ transform: 'none' }, { transform: `translateY(${HIGH}px)` }], { ...going(0), duration: TRAVEL + (count - 1) * 420, fill: 'none' });
  };
  return { node, draw, light };
}

// Use the height of the path, even on a straight line whose bounding box has zero width.
// Each open row owns its paint, so moving a light or closing a neighbour changes nothing here.
function grokLine(build, id, end, d, defs, rest) {
  const colors = build
    ? [[0, '#9c3b0b'], [.24, '#f57b19'], [.52, '#ffb329'], [.73, '#ffdb83'], [1, '#f8a627']]
    : [[0, '#f2489c'], [.54, '#f2489c'], [.85, '#ce43dd'], [1, '#ac14ff']];
  const tint = shape('linearGradient', { id: `${id}-tint`, gradientUnits: 'userSpaceOnUse', x1: 0, x2: 0, y1: 0, y2: end });
  tint.append(...colors.map(([offset, color]) => shape('stop', { offset, 'stop-color': color })));
  defs.append(tint);
  const paint = `url(#${id}-tint)`;
  rest.append(shape('path', { d, stroke: paint, 'stroke-width': 5, opacity: build ? .1 : .15 }));
  if (build) {
    // A dark edge lets the narrow streak of amber catch the existing travelling light.
    rest.append(shape('path', { d, stroke: '#241506', 'stroke-width': 2.8 }));
    const bead = shape('radialGradient', { id: `${id}-bead`, cx: '.36', cy: '.25', r: '.77' });
    bead.append(...[[0, '#fff4c8'], [.42, '#ffbf3c'], [.83, '#d7790c'], [1, '#844003']]
      .map(([offset, color]) => shape('stop', { offset, 'stop-color': color })));
    defs.append(bead);
  }
  rest.append(shape('path', { d, stroke: paint, 'stroke-width': 1.35, opacity: .88 }));
  return build ? `url(#${id}-bead)` : paint;
}
