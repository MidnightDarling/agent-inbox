// How the pieces hang. Pure: pieces in, sizes and places out.

import { CELL } from '../wake/draw.js';

/** The height of a line on the wall, in px: never more than this, so a small piece stays small, and never less. */
const WALL = { most: 9, least: 3 };
/** The height of a line up close, in px, at most. */
const CLOSE = 18;
/** The height of a line when a piece is read closely, in px. */
export const READING = 17;
/** How far a press may move and still be a press, in px. */
const PRESS = 4;
/** The smallest mark on the ruler, as a share of the tallest. */
const SMALLEST = 0.12;

const tallest = (pieces) => pieces.reduce((most, piece) => Math.max(most, piece.rows), 1);

/**
 * The height of a line on the wall: one for all pieces, so that their sizes are true to each other.
 * A piece hangs in the middle of `height`, and `labels` says how deep each one's label reaches under it, in px.
 */
export const hung = (pieces, height, labels = []) => (
  Math.max(WALL.least, Math.min(WALL.most, ...pieces.map((piece, at) => (height - 2 * (labels[at] ?? 0)) / Math.max(1, piece.rows)))));

/** How often the labels are measured again at most. */
const TRIES = 8;

/**
 * The height of a line at which every piece fits into `height` with its label under it. A piece made smaller is
 * narrower too, and its label may then take one more line: `depths(line)` hangs the pieces at `line` and says how
 * deep each label reaches, and it is asked until the line stays. Before anything is measured a label counts as `first` deep.
 */
export function settled(pieces, height, first, depths) {
  let line = hung(pieces, height, pieces.map(() => first));
  for (let left = TRIES; left > 0; left -= 1) {
    // Never larger again: two sizes that each undo the other's line break would otherwise take turns.
    const next = Math.min(line, hung(pieces, height, depths(line)));
    if (next === line) break;
    line = next;
  }
  return line;
}

/**
 * How much of a piece's height the wall shows, in px: all of it, or what a corridor `height` px high has left once
 * the label, `label` px deep, has its place under the piece. A piece taller than that is seen from its top.
 */
export const shown = (rows, line, height, label) => Math.max(line, Math.min(rows * line, height - 2 * label));

/** The height of a line for one piece seen up close in `room`. */
export const near = ({ cols, rows }, room) => Math.min(CLOSE, room.height / rows, room.width / (cols * CELL));

/** The height of a line for a piece read closely in `room`: never too small to read, however much larger than the room that makes the piece. */
export const read = (piece, room) => Math.max(READING, near(piece, room));

/** Where a piece that was at `from` when the pointer went down is moved to by the pointer `now`, and whether that is a drag at all. */
export const moved = (from, now) => ({
  left: from.left - (now.x - from.x),
  top: from.top - (now.y - from.y),
  dragged: Math.hypot(now.x - from.x, now.y - from.y) > PRESS,
});

/** Where Esc leads from the piece `up`, none at -1: out of a close reading first, then back to the corridor, then out of the hall. */
export const wayOut = (up, reading) => {
  if (up < 0) return 'hall';
  return reading ? 'reading' : 'piece';
};

/** The piece `by` places along from `index`; before the first piece stands the entrance, at -1. */
export const neighbour = (index, by, count) => Math.max(0, Math.min(count - 1, index + by));

/** The height of each piece's mark on the ruler, as a share of the tallest. */
export const heights = (pieces) => pieces.map((piece) => Math.max(SMALLEST, piece.rows / tallest(pieces)));

/** Who signs a piece: its author, and beside them whoever it was made with, if the piece names them. */
export const signed = (piece, text) => {
  const author = piece.author || text.unsigned;
  // Each name is set apart, so one written from right to left does not turn the other round. Marks that turn the
  // writing by force, or that end what sets a name apart, are left out: letters say by themselves which way they run.
  const apart = (name) => `\u2068${name.replace(/[\u202a-\u202e\u2066-\u2069]/g, '')}\u2069`;
  return piece.with ? text.pair(apart(author), apart(piece.with)) : author;
};

export const signers = (pieces) => new Set(pieces.map((piece) => piece.author).filter(Boolean)).size;
