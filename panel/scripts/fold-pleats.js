// The panel's body as a bellows whose pleats are its lines: how each of them lies, and how high the whole is, at every frame of
// a fold. The lines lean to and fro in turn, so that two of them close like a hinge. Nothing here touches the page.

import { FRAME } from './physics.js';

/** How many lines are on their way at once: the fold runs through them as a wave, not as a cut. */
const WAVE = 6.5;
/** Let down, a line that has just come to lie flat gives by a few px before it rests, and for how many frames. */
const GIVE = { by: 2.6, beats: 4.4, fade: 0.09, frames: 18 };
/** How much of the way the bellows goes too far shows as room under the last line. Nothing in a line is ever stretched. */
const SLACK = 0.55;
/** How strong the light on a line that faces up is at most, the shade on one that faces down, and how far each fades as it turns away. */
const LIGHT = 0.085;
const SHADE = 0.45;
const FADE = 0.7;

const smooth = (part) => {
  const x = Math.min(1, Math.max(0, part));
  return x * x * (3 - 2 * x);
};

/** How flat line `index` of `count` lies while the bellows is `shut` so far: 1 is open, 0 is folded away. The lowest folds first. */
export const openness = (index, count, shut) => smooth(((1 - Math.max(0, shut)) * (count - 1 + WAVE) - index) / WAVE);

/** Whether a line leans back from its lower edge. Such a line faces up and catches the light; the others are in the shade. */
export const facesUp = (index) => index % 2 === 1;

/**
 * The look of a line that is `flat` so far and has its upper edge `top` px down, as numbers for the styles
 * (fold-move.css): how far it is off its place, how flat it lies and how strong the light or shade on it is.
 */
const lying = (line, index, flat, top) => ({
  '--off': (top - line.top).toFixed(2),
  '--flat': flat.toFixed(4),
  '--sheet': (line.bare ? (facesUp(index) ? LIGHT : SHADE) * Math.sqrt(1 - flat * flat) : 0).toFixed(3),
});

/** How far a line that is `flat` so far has faded into the ground. */
const fading = (flat) => ({ '--dim': (FADE * (1 - flat * flat)).toFixed(3) });

/** How far a line that has lain flat for `since` seconds is off its place, in px. */
const giving = (since) => GIVE.by * Math.exp(-since / GIVE.fade) * Math.sin(2 * Math.PI * GIVE.beats * since);

/**
 * The frames in which a line is on its way, the last one before and the first one after it included, or null where it is not.
 * In a fold that was turned round a line may come to lie flat and then fold after all: that is one way. `laid` is the frame at
 * which it first lies flat.
 */
function turnOf(flats, folding) {
  const under = flats.map((flat) => flat > 0 && flat < 1);
  const first = under.indexOf(true);
  if (first < 0) return null;
  const laid = flats.findIndex((flat, frame) => frame > first && flat === 1);
  const end = Math.max(under.lastIndexOf(true) + 1, folding ? 0 : laid + GIVE.frames);
  return { from: Math.max(0, first - 1), laid, to: Math.min(flats.length - 1, end) };
}

/**
 * The body as it folds or opens. `lines` are its lines from top to bottom, each with its `top` and `height` in the open body
 * of `body` px, and `course` says how far the bellows is shut at each frame. Answers the body's height at each frame, and for
 * each line the frame its turn begins with (`from`), and its `looks` and how it `fades` from there on. Outside its turn a line
 * needs neither: it lies in its place, and while it is folded away that place is below the body's lower edge.
 */
export function pleated({ lines, body }, course, folding) {
  const count = lines.length + 1;
  const end = lines.length ? lines[lines.length - 1].top + lines[lines.length - 1].height : 0;
  const flats = course.map((shut) => Array.from({ length: count }, (_, index) => openness(index, count, shut)));
  const turns = lines.map((_, index) => turnOf(flats.map((row) => row[index]), folding));
  const looks = lines.map(() => []);
  const fades = lines.map(() => []);
  const high = flats.map((row, frame) => {
    let top = (lines[0]?.top ?? 0) * row[0];
    lines.forEach((line, index) => {
      const turn = turns[index];
      const give = turn && !folding && frame >= turn.laid ? giving((frame - turn.laid) * FRAME) : 0;
      if (turn && frame >= turn.from && frame <= turn.to) {
        looks[index].push(lying(line, index, row[index], top + give));
        fades[index].push(fading(row[index]));
      }
      // The room between two lines folds away with the upper one.
      top += ((lines[index + 1]?.top ?? end) - line.top) * row[index];
    });
    return top + (body - end) * row[lines.length] + Math.max(0, -course[frame]) * SLACK * body;
  });
  return { high, turns: turns.map((turn, index) => turn && { from: turn.from, looks: looks[index], fades: fades[index] }) };
}
