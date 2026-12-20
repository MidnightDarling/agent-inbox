// The strips of characters that light up behind a row. They are made from a fixed seed, so
// the panel looks the same every time it opens.

const GLYPHS = '..::--++**==//\\\\||0011#%';

/** `count` strips of `length` characters each. */
export function strips(count = 12, length = 300, seed = 20261219) {
  let state = seed;
  const next = () => {
    state = (state * 1103515245 + 12345) & 0x7fffffff;
    return state >> 8;
  };
  return Array.from({ length: count }, () => Array.from({ length }, () => GLYPHS[next() % GLYPHS.length]).join(''));
}
