// How the pieces hang. Pure: pieces in, sizes and places out.

import { CELL } from '../wake/draw.js';

/** The height of a line on the wall, in px: never more than this, so a small piece stays small, and never less. */
const WALL = { most: 9, least: 3 };
/** The height of a line up close, in px, at most. */
const CLOSE = 18;
/** The smallest mark on the ruler, as a share of the tallest. */
const SMALLEST = 0.12;

const tallest = (pieces) => pieces.reduce((most, piece) => Math.max(most, piece.rows), 1);

/** The height of a line on the wall: one for all pieces, so that their sizes are true to each other. */
export const hung = (pieces, height) => Math.max(WALL.least, Math.min(WALL.most, height / tallest(pieces)));

/** The height of a line for one piece seen up close in `room`. */
export const near = ({ cols, rows }, room) => Math.min(CLOSE, room.height / rows, room.width / (cols * CELL));

/** The piece `by` places along from `index`; before the first piece stands the entrance, at -1. */
export const neighbour = (index, by, count) => Math.max(0, Math.min(count - 1, index + by));

/** The height of each piece's mark on the ruler, as a share of the tallest. */
export const heights = (pieces) => pieces.map((piece) => Math.max(SMALLEST, piece.rows / tallest(pieces)));

export const signers = (pieces) => new Set(pieces.map((piece) => piece.author).filter(Boolean)).size;
