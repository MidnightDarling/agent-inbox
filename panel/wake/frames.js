// How long each frame of a moving piece is shown.

const FRAME = 700;
const SHORTEST = 40;
const FOR = 7000;

/** Which frame to show, in order, and for how many milliseconds: whole rounds while they fit, about seven seconds in all. */
export function schedule(frames) {
  const holds = frames.map(({ hold }) => Math.min(FOR, Math.max(SHORTEST, hold ?? FRAME)));
  const round = holds.reduce((sum, ms) => sum + ms, 0);
  const count = Math.max(1, Math.floor(FOR / round)) * frames.length;
  const turns = [];
  let left = FOR;
  for (let turn = 0; turn < count && left > 0; turn += 1) {
    const at = turn % frames.length;
    const ms = Math.max(SHORTEST, Math.min(left, holds[at]));
    turns.push({ at, ms });
    left -= ms;
  }
  return turns;
}
