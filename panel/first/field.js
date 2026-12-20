// The characters a line is made of before it is said, and the field of them behind the page. They come from a
// fixed seed, so the page looks the same every time.

/** The panel's own strip characters, and the ones the wordmark turns through. */
export const SIGNS = '..::--++**==//\\\\||0011#%';
export const LETTERS = 'ABCDEFGHKLMNPRSTUVWXYZ0123456789#%*+=/\\$@';

function source(seed) {
  let state = seed;
  return () => {
    state = (state * 1103515245 + 12345) & 0x7fffffff;
    return state >> 8;
  };
}

/** `text` with every character but its spaces replaced by one from `signs`: the same shape, nothing to read. */
export function noise(text, seed, signs = SIGNS) {
  const next = source(seed);
  return Array.from(text, (sign) => (sign === ' ' ? ' ' : signs[next() % signs.length])).join('');
}

/** `rows` lines of `cols` characters. */
export function field(cols, rows, seed = 20261219) {
  const next = source(seed);
  return Array.from({ length: rows }, () => Array.from({ length: cols }, () => SIGNS[next() % SIGNS.length]).join('')).join('\n');
}

/** The strip a letter of the wordmark rolls through before it lands: `turns` other characters, then the letter. */
export function strip(letter, turns, seed) {
  return [...noise('x'.repeat(turns), seed, LETTERS), letter].join('\n');
}
