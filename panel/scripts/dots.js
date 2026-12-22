// Letters as dots: five across and seven down, each one set out by hand on the grid, so every stroke of a letter
// stands exactly on the dots of what shows it: the key that leads out of the first run (first/gate.js) and the sign for
// a newer version (news.js). Only capitals, and the digits and the full stop, one dot wide, that a version is written with.

const GLYPHS = {
  A: '.###./#...#/#...#/#####/#...#/#...#/#...#',
  B: '####./#...#/#...#/####./#...#/#...#/####.',
  C: '.###./#...#/#..../#..../#..../#...#/.###.',
  D: '####./#...#/#...#/#...#/#...#/#...#/####.',
  E: '#####/#..../#..../####./#..../#..../#####',
  F: '#####/#..../#..../####./#..../#..../#....',
  G: '.###./#...#/#..../#.###/#...#/#...#/.###.',
  H: '#...#/#...#/#...#/#####/#...#/#...#/#...#',
  I: '.###./..#../..#../..#../..#../..#../.###.',
  J: '..###/...#./...#./...#./...#./#..#./.##..',
  K: '#...#/#..#./#.#../##.../#.#../#..#./#...#',
  L: '#..../#..../#..../#..../#..../#..../#####',
  M: '#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#',
  N: '#...#/##..#/#.#.#/#..##/#...#/#...#/#...#',
  O: '.###./#...#/#...#/#...#/#...#/#...#/.###.',
  P: '####./#...#/#...#/####./#..../#..../#....',
  Q: '.###./#...#/#...#/#...#/#.#.#/#..#./.##.#',
  R: '####./#...#/#...#/####./#.#../#..#./#...#',
  S: '.####/#..../#..../.###./....#/....#/####.',
  T: '#####/..#../..#../..#../..#../..#../..#..',
  U: '#...#/#...#/#...#/#...#/#...#/#...#/.###.',
  V: '#...#/#...#/#...#/#...#/#...#/.#.#./..#..',
  W: '#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#',
  X: '#...#/#...#/.#.#./..#../.#.#./#...#/#...#',
  Y: '#...#/#...#/.#.#./..#../..#../..#../..#..',
  Z: '#####/....#/...#./..#../.#.../#..../#####',
  0: '.###./#...#/#...#/#...#/#...#/#...#/.###.',
  1: '..#../.##../..#../..#../..#../..#../.###.',
  2: '.###./#...#/....#/...#./..#../.#.../#####',
  3: '.###./#...#/....#/..##./....#/#...#/.###.',
  4: '...#./..##./.#.#./#..#./#####/...#./...#.',
  5: '#####/#..../####./....#/....#/#...#/.###.',
  6: '..##./.#.../#..../####./#...#/#...#/.###.',
  7: '#####/....#/...#./..#../.#.../.#.../.#...',
  8: '.###./#...#/#...#/.###./#...#/#...#/.###.',
  9: '.###./#...#/#...#/.####/....#/...#./.##..',
  '.': '././././././#',
};

/** A letter's width and height in dots, and the empty dots between two letters. */
export const LETTER = { across: 5, down: 7, apart: 1 };

const rowsOf = (sign) => (Object.hasOwn(GLYPHS, sign) ? GLYPHS[sign].split('/') : []);
const widthOf = (sign) => rowsOf(sign)[0]?.length ?? LETTER.across;

/** How many dots across a word takes. */
export const span = (word) => [...word].reduce((sum, sign) => sum + widthOf(sign), 0) + Math.max(0, word.length - 1) * LETTER.apart;

/**
 * The dots that are lit to spell `word`, as [across, down] places counted from the word's top left corner.
 * A sign that is not among the letters here leaves its place empty.
 */
export function spell(word) {
  let from = 0;
  return [...word].flatMap((sign) => {
    const start = from;
    from += widthOf(sign) + LETTER.apart;
    return rowsOf(sign).flatMap((row, down) => [...row].flatMap((dot, across) => (dot === '#' ? [[start + across, down]] : [])));
  });
}
