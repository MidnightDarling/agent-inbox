// Letters as dots: five across and seven down, each one set out by hand on the grid, so every stroke of a letter
// stands exactly on the key's dots. Only capitals: a word on the key is one word in capitals.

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
};

/** A letter's width and height in dots, and the empty dots between two letters. */
export const LETTER = { across: 5, down: 7, apart: 1 };

/** How many dots across a word takes. */
export const span = (word) => word.length * LETTER.across + Math.max(0, word.length - 1) * LETTER.apart;

/**
 * The dots that are lit to spell `word`, as [across, down] places counted from the word's top left corner.
 * A sign that is no capital letter leaves its place empty.
 */
export function spell(word) {
  return [...word].flatMap((sign, at) => {
    const rows = (GLYPHS[sign] ?? '').split('/');
    const from = at * (LETTER.across + LETTER.apart);
    return rows.flatMap((row, down) => [...row].flatMap((dot, across) => (dot === '#' ? [[from + across, down]] : [])));
  });
}
