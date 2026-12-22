// Small worlds of springs, worked out ahead of time and handed over as numbers, one for each frame. Nothing here touches the
// page. Played one after the other the numbers need no curve of their own, which older versions of macOS could not draw.

/** Seconds between two steps of a world, and between two of the frames that are kept of it. */
const STEP = 1 / 480;
export const FRAME = 1 / 60;

/** The last of a run of frames. */
export const last = (frames) => frames[frames.length - 1];

/** The frame of a run at `place`; a run that has ended stays where it ended. */
export const at = (frames, place) => frames[Math.min(place, frames.length - 1)];

/** One value for each frame of `long` seconds, from a world that `step` moves on. `done` may end it sooner. */
function run(long, step, done) {
  const frames = [];
  let kept = 0;
  for (let time = 0; time <= long; time += STEP) {
    if (time >= kept - STEP / 2) {
      frames.push(step(0, time));
      kept += FRAME;
      if (done(time)) break;
    }
    step(STEP, time);
  }
  return frames;
}

/**
 * Something on a spring: it starts at `from` with the speed `speed`, is drawn to `to`, and comes to rest there. `pull` is how
 * stiff the spring is and `drag` what slows it down; `wait` is how many seconds it is held first.
 */
export function sprung({ from = 0, to = 1, speed = 0, pull, drag, wait = 0 }) {
  const near = Math.max(Math.abs(to - from), 1) * 0.0015;
  let place = from;
  let pace = speed;
  const frames = run(2, (by, time) => {
    if (by && time >= wait) {
      pace += (pull * (to - place) - drag * pace) * by;
      place += pace * by;
    }
    return place;
  }, (time) => time > wait + 0.1 && Math.abs(to - place) < near && Math.abs(pace) < near * 8);
  return [...frames, to];
}

/** Something that hangs on what is `led` along, `off` from it, both frame by frame: it is pulled after it, goes too far and swings back. */
export function towed(led, off, { from, speed = 0, pull, drag }) {
  const end = last(led) + last(off);
  let place = from;
  let pace = speed;
  const frames = run(3, (by, time) => {
    const frame = Math.round(time / FRAME);
    pace += (pull * (at(led, frame) + at(off, frame) - place) - drag * pace) * by;
    place += pace * by;
    return place;
  }, (time) => time > (led.length - 1) * FRAME && Math.abs(end - place) < 0.12 && Math.abs(pace) < 1.5);
  return [...frames, end];
}

/** A swing that dies away: how far out something is after a knock of the size `knock`, swinging `beats` times a second. */
export function swinging({ knock, beats, fade, wait = 0 }) {
  const frames = Array.from({ length: Math.ceil((wait + fade * 5) / FRAME) }, (_, frame) => {
    const since = frame * FRAME - wait;
    return since <= 0 ? 0 : knock * Math.exp(-since / fade) * Math.sin(2 * Math.PI * beats * since);
  });
  return [...frames, 0];
}

/**
 * The bellows the panel's body is: 0 while it stands open, 1 once it is folded. Folding, it is drawn in ever faster and
 * lands; opening, it drops, goes a little too far (below 0) and comes back. It goes on from where it is, at the speed it
 * has. `landing` is the speed it has at the end.
 */
export function bellows({ from, speed }, folding) {
  const goal = folding ? 1 : 0;
  const { pull, drag, push } = folding ? { pull: 9.6, drag: 0.5, push: 0.75 } : { pull: 80, drag: 13.2, push: -0.9 };
  let place = from;
  let pace = speed + push;
  const frames = run(1.6, (by) => {
    pace += (pull * (goal - place) - drag * pace) * by;
    place += pace * by;
    return folding ? Math.min(place, 1) : place;
  }, (time) => (folding ? place >= 1 : time > 0.3 && Math.abs(place) < 0.0008 && Math.abs(pace) < 0.02));
  return { frames: [...frames, goal], landing: pace };
}

/** Where a run of frames is after `time` seconds, and how fast it goes there: enough to go on from. */
export function midway(frames, time) {
  const place = Math.min(frames.length - 1, Math.max(0, time / FRAME));
  const before = Math.min(frames.length - 2, Math.floor(place));
  if (before < 0) return { from: frames[0], speed: 0 };
  const by = frames[before + 1] - frames[before];
  return { from: frames[before] + by * (place - before), speed: place >= frames.length - 1 ? 0 : by / FRAME };
}
