// Drawing text art on a canvas, character by character.

const TONES = { '░': 0.2, '▒': 0.42, '▓': 0.7, '█': 0.97 };
// Parts of a full block: left, top, right and bottom edge, as shares of the cell.
const BLOCKS = {
  '▀': [0, 0, 1, 1 / 2], '▄': [0, 1 / 2, 1, 1], '▌': [0, 0, 1 / 2, 1], '▐': [1 / 2, 0, 1, 1],
  '▁': [0, 7 / 8, 1, 1], '▂': [0, 3 / 4, 1, 1], '▃': [0, 5 / 8, 1, 1], '▅': [0, 3 / 8, 1, 1], '▆': [0, 1 / 4, 1, 1], '▇': [0, 1 / 8, 1, 1],
};
const ARRIVING = '·:░▒╱╲+';
/** Largest canvas side and total area in backing pixels, so huge pieces never overflow GPU texture memory. */
const MAX_SIDE = 8192;
const MAX_AREA = 16_000_000;
/** A character's width for a height of one. CELL in panel_wake.py must be the same. */
export const CELL = 0.56;
/** How long one character takes to arrive, in seconds. */
export const ARRIVE = 0.5;

/** A painter for a piece of `cols` by `rows` characters on `canvas`, in the colour `ink` ("r g b"). */
export function painter(canvas, { cols, rows }, ink) {
  canvas.style.aspectRatio = `${cols * CELL} / ${rows}`;
  const area = Math.max(1, canvas.clientWidth * canvas.clientHeight);
  const scale = Math.min(3, window.devicePixelRatio || 1, MAX_SIDE / Math.max(1, canvas.clientWidth), MAX_SIDE / Math.max(1, canvas.clientHeight), Math.sqrt(MAX_AREA / area));
  const wide = canvas.clientWidth * scale;
  const tall = canvas.clientHeight * scale;
  canvas.width = Math.round(wide);
  canvas.height = Math.round(tall);
  const context = canvas.getContext('2d');
  const cell = { width: wide / cols, height: tall / rows };
  // A character of the typeface is 0.6 of its size wide.
  context.font = `${cell.width / 0.6}px "JetBrains Mono", Menlo, Consolas, monospace`;
  context.textAlign = 'center';
  context.textBaseline = 'middle';

  // Edges fall on whole points of the screen, so neighbouring blocks meet without a seam.
  const box = ({ col, row, wide: two }, [left, top, right, bottom] = [0, 0, 1, 1]) => {
    const size = two ? 2 : 1;
    const x = Math.round((col + left * size) * cell.width);
    const y = Math.round((row + top) * cell.height);
    return [x, y, Math.round((col + right * size) * cell.width) - x, Math.round((row + bottom) * cell.height) - y];
  };
  const put = (place, glyph, strength) => {
    const solid = glyph in TONES || glyph in BLOCKS;
    context.fillStyle = `rgb(${ink} / ${strength * (TONES[glyph] ?? 0.95)})`;
    if (solid) context.fillRect(...box(place, BLOCKS[glyph]));
    else context.fillText(glyph, (place.col + (place.wide ? 1 : 0.5)) * cell.width, (place.row + 0.5) * cell.height);
  };

  return {
    /** The whole picture, finished. */
    whole(cells) {
      context.clearRect(0, 0, canvas.width, canvas.height);
      cells.forEach((place) => put(place, place.glyph, 1));
    },
    /** One character on its way, `share` from 0 to 1: a passing sign first, then itself. */
    arriving(place, share) {
      context.clearRect(...box(place));
      const passing = share < 0.6 && !/[\p{L}\p{N}]/u.test(place.glyph);
      const sign = ARRIVING[(place.col * 7 + place.row * 13 + Math.floor(share * 8)) % ARRIVING.length];
      put(place, passing ? sign : place.glyph, passing ? share : Math.min(1, share));
    },
  };
}
