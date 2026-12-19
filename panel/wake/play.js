// Playing a piece: it wakes, moves if it has more than one frame, and rests. Nothing is drawn once it rests.

import { ARRIVE, painter } from './draw.js';
import { schedule } from './frames.js';
import { cellsOf, score } from './score.js';

const BREATH = { duration: 3200, iterations: 2, easing: 'ease-in-out' };

const wait = (ms, signal) => new Promise((resolve) => {
  const timer = setTimeout(resolve, ms);
  signal.addEventListener('abort', () => { clearTimeout(timer); resolve(); }, { once: true });
});

/** Draws the characters as their time comes and resolves when the last has arrived, or at once when stopped. */
function arrive(brush, timed, signal) {
  return new Promise((resolve) => {
    const start = performance.now();
    let first = 0;
    const step = (now) => {
      if (signal.aborted) { resolve(); return; }
      const time = Math.max(0, now - start) / 1000;
      for (let at = first; at < timed.length && timed[at].at <= time; at += 1) {
        const share = Math.min(1, (time - timed[at].at) / ARRIVE);
        brush.arriving(timed[at], share);
        // They are in the order they arrive, so what is before the first unfinished one needs no more drawing.
        if (share === 1 && at === first) first += 1;
      }
      if (first < timed.length) requestAnimationFrame(step);
      else resolve();
    };
    requestAnimationFrame(step);
  });
}

async function turnFrames(brush, pictures, frames, signal) {
  for (const { at, ms } of schedule(frames)) {
    if (signal.aborted) return;
    brush.whole(pictures[at]);
    await wait(ms, signal);
  }
}

/** Plays `piece` on `canvas`. With `still`, the finished picture is there at once. Resolves when it rests. */
export async function play(canvas, piece, ink, { still, signal }) {
  const brush = painter(canvas, piece, ink);
  const pictures = piece.frames.map((frame) => cellsOf(frame.lines, piece.wide));
  if (still || piece.mode === 'static') { brush.whole(pictures[0]); return; }
  await arrive(brush, score(pictures[0], piece.wake), signal);
  if (signal.aborted) return;
  // Once more as a whole: a line that reaches over the edge of its cell was cut while its neighbour arrived.
  brush.whole(pictures[0]);
  if (pictures.length > 1) await turnFrames(brush, pictures, piece.frames, signal);
  if (piece.mode === 'breath' && !signal.aborted) {
    const breath = canvas.animate([{ opacity: 1 }, { opacity: 0.6 }, { opacity: 1 }], BREATH);
    signal.addEventListener('abort', () => breath.finish(), { once: true });
    await breath.finished;
  }
}
