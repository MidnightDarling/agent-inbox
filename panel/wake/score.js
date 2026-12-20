// When each character of a piece appears. Pure: a picture in, a time for every character out, always the same.

/** The longest a piece takes to wake, in seconds. */
export const LENGTH = 9;
/** The ways a piece can wake. A piece names one with `# wake: ...`; the first is for pieces that name none. */
export const WAKES = ['bloom', 'grow', 'surround', 'settle'];

const CELL = 0.56;
// Signs that change the character before them and take no room of their own.
const MARK = /[\p{Mn}\p{Me}\p{Cf}]/u;

/** Every visible character with its column and row. `wide` holds the characters that take two columns. */
export function cellsOf(lines, wide = '') {
  const two = new Set(wide);
  return lines.flatMap((line, row) => {
    const cells = [];
    let col = 0;
    for (const glyph of line) {
      if (MARK.test(glyph)) {
        // A mark sits on the character before it.
        if (cells.length) cells[cells.length - 1] = { ...cells.at(-1), glyph: cells.at(-1).glyph + glyph };
        continue;
      }
      const broad = two.has(glyph);
      if (glyph.trim()) cells.push({ glyph, col, row, wide: broad });
      col += broad ? 2 : 1;
    }
    return cells;
  });
}

/** A number from 0 to 1 that belongs to a place, so that a piece wakes the same way every time. */
const chance = (a, b) => {
  const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
  return s - Math.floor(s);
};

// A word is written as words are: one case, at least two letters with a vowel among them, none three times in a row.
const WORD = /^[('"“‘]*(?:\p{Lu}?\p{Ll}+|\p{Lu}+)(?:['’-]\p{L}+)*[.,!?:;…)'"”’_]*$/u;
const isWord = (token) => WORD.test(token) && /[aeiouyäöüàéèíóúæøå]/iu.test(token)
  && !/(.)\1\1/iu.test(token) && token.replace(/\P{L}/gu, '').length > 1;
const isHan = (token) => /^[\p{Script=Han}\p{Script=Hiragana}\p{Script=Hangul}\p{P}]{2,}$/u.test(token) && /\p{L}/u.test(token);
const isSmall = (token) => /^(?:[\p{L}\p{N}.&'’-]{1,4}|[\p{N}.,:%-]{1,12}|[—–&])$/u.test(token) && /[\p{L}\p{N}—–&]/u.test(token);

/** The cells of one row that are words: runs of words one space apart, with the short ones between them. */
function wordsIn(row) {
  const tokens = [];
  for (const cell of row) {
    const last = tokens.at(-1);
    const edge = last ? last.at(-1).col + (last.at(-1).wide ? 2 : 1) : -1;
    if (cell.col === edge) last.push(cell);
    else tokens.push([cell]);
  }
  const runs = [];
  let edge = -9;
  for (const token of tokens) {
    const said = token.map((cell) => cell.glyph).join('');
    const word = isWord(said) || isHan(said);
    if (word || isSmall(said)) {
      if (token[0].col - edge === 1) runs.at(-1).push({ token, word });
      else runs.push([{ token, word }]);
      edge = token.at(-1).col + (token.at(-1).wide ? 2 : 1);
    } else edge = -9;
  }
  return runs.filter((run) => run.some((entry) => entry.word)).flatMap((run) => run.flatMap((entry) => entry.token));
}

function split(cells) {
  const rows = [];
  cells.forEach((cell) => { (rows[cell.row] ??= []).push(cell); });
  const words = new Set(rows.filter(Boolean).flatMap(wordsIn));
  return { words: [...words], picture: cells.filter((cell) => !words.has(cell)) };
}

const span = (values) => {
  const low = values.reduce((a, b) => Math.min(a, b), Infinity);
  return { low, size: values.reduce((a, b) => Math.max(a, b), -Infinity) - low || 1 };
};

/** Opens from the middle outwards. */
function bloom(cells) {
  const x = cells.reduce((sum, cell) => sum + cell.col, 0) / cells.length;
  const y = cells.reduce((sum, cell) => sum + cell.row, 0) / cells.length;
  const far = cells.map((cell) => Math.hypot((cell.col - x) * CELL, cell.row - y));
  const most = span([0, ...far]).size;
  return far.map((distance) => distance / most);
}

/** Rises from the ground. */
function grow(cells) {
  const { low, size } = span(cells.map((cell) => cell.row));
  return cells.map((cell) => 1 - (cell.row - low) / size);
}

/** Every blank place, joined with its neighbours, as a list of patches. */
function blanks(taken, cols, rows) {
  const seen = new Uint8Array(cols * rows);
  const patches = [];
  for (let start = 0; start < seen.length; start += 1) {
    if (seen[start] || taken[start]) continue;
    const patch = { places: [start], open: false };
    seen[start] = 1;
    for (let at = 0; at < patch.places.length; at += 1) {
      const place = patch.places[at];
      const col = place % cols;
      const row = (place - col) / cols;
      if (!col || !row || col === cols - 1 || row === rows - 1) patch.open = true;
      for (const next of around(place, cols, rows)) {
        if (!seen[next] && !taken[next]) { seen[next] = 1; patch.places.push(next); }
      }
    }
    patches.push(patch);
  }
  return patches;
}

function around(place, cols, rows) {
  const col = place % cols;
  return [col > 0 && place - 1, col < cols - 1 && place + 1, place >= cols && place - cols, place < cols * (rows - 1) && place + cols]
    .filter((next) => next !== false);
}

/** Fills everything around a figure that was left blank, so the figure appears last, out of nothing. */
function surround(cells) {
  const across = span(cells.map((cell) => cell.col));
  const down = span(cells.map((cell) => cell.row));
  const cols = across.size + 2;
  const rows = down.size + 1;
  if (cols * rows > 1_000_000) return bloom(cells);
  const place = (cell) => (cell.row - down.low) * cols + cell.col - across.low;
  const taken = new Uint8Array(cols * rows);
  cells.forEach((cell) => { taken[place(cell)] = 1; if (cell.wide) taken[place(cell) + 1] = 1; });
  // The spare column at the right is no part of the picture.
  for (let row = 0; row < rows; row += 1) if (!taken[row * cols + cols - 1]) taken[row * cols + cols - 1] = 2;
  const figure = blanks(taken, cols, rows).filter((patch) => !patch.open).sort((a, b) => b.places.length - a.places.length)[0];
  // With no blank figure inside, the middle of the picture stands in for one.
  const queue = figure ? [...figure.places] : [Math.floor(rows / 2) * cols + Math.floor(cols / 2)];
  const steps = new Int32Array(cols * rows).fill(-1);
  queue.forEach((start) => { steps[start] = 0; });
  for (let at = 0; at < queue.length; at += 1) {
    for (const next of around(queue[at], cols, rows)) if (steps[next] < 0) { steps[next] = steps[queue[at]] + 1; queue.push(next); }
  }
  // By turn, not by distance: few cells lie farthest out, and the plane would stay empty for long.
  const far = cells.map((cell) => steps[place(cell)]);
  const turns = new Array(cells.length);
  far.map((_, index) => index).sort((a, b) => far[b] - far[a]).forEach((index, turn) => { turns[index] = turn / cells.length; });
  return turns;
}

const WEIGHTS = [[/[·.,:'`´˙∙⋅]/u, 0], [/[─│┌┐└┘├┤┬┴┼╌╎┄┆╱╲\-|/\\░]/u, 0.3], [/[▒]/u, 0.55], [/[═║╔╗╚╝╠╣╦╩╬╪╫━┃#@]/u, 0.8], [/[▓]/u, 0.9], [/[█▀▄▌▐■●]/u, 1]];
const weight = (glyph) => WEIGHTS.find(([signs]) => signs.test(glyph))?.[1] ?? 0.5;

/** Lays the faint net over the whole plane first, then lets the heavier signs sink into it. */
function settle(cells) {
  return cells.map((cell) => weight(cell.glyph) * 0.85 + chance(cell.row, cell.col) * 0.1);
}

const ORDERS = { bloom, grow, surround, settle };
const LOOSE = 0.05;
const PER_LETTER = 0.05;
const WORDS_AT_MOST = 3;

/** The cells with `at`, the second each appears: the picture in the order of `wake`, then its words, as they are read. */
export function score(cells, wake) {
  const { words, picture } = split(cells);
  const writing = Math.min(words.length * PER_LETTER, picture.length ? WORDS_AT_MOST : LENGTH);
  const before = picture.length ? LENGTH - writing : 0;
  const order = picture.length ? (Object.hasOwn(ORDERS, wake) ? ORDERS[wake] : bloom)(picture) : [];
  const timed = picture.map((cell, index) => (
    { ...cell, at: before * (order[index] * (1 - LOOSE) + chance(cell.col, cell.row) * LOOSE) }));
  const said = [...words].sort((a, b) => a.row - b.row || a.col - b.col)
    .map((cell, index) => ({ ...cell, at: before + writing * (index / words.length) }));
  return [...timed, ...said].sort((a, b) => a.at - b.at);
}
