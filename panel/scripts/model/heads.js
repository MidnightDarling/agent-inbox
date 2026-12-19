// The heads of Grok's bots: a shape in one color with two eyes. Grok stores a shape and a
// color by name; a bot without a chosen look gets one from its id, by the rule Grok uses.
// The drawings are our own, and follow those of the existing panel (heads.py) so a bot looks
// the same in both.

export const COLORS = {
  brown: '#a5744a', red: '#f23d4f', orange: '#ff7420', yellow: '#ffa21f', green: '#10b96f',
  cyan: '#14b3a2', blue: '#2f8bfa', violet: '#9466f5', magenta: '#f2489c', gray: '#8b919c',
  // Black would vanish on the panel. Grok shows it as white on a dark background too.
  black: '#eef1f6', lemon: '#ffd21f',
};
const DEFAULT_COLORS = Object.keys(COLORS).slice(0, 10);
const DEFAULT_SHAPES = ['blob', 'pebble', 'squircle', 'tablet', 'wedge', 'hex', 'cloud', 'teardrop'];
const TURN = 2 * Math.PI;
const SMOOTH = 96;

const fixed = (value) => Number(value.toFixed(3));
const at = ([x, y]) => `${fixed(x)} ${fixed(y)}`;
const radians = (degrees) => (degrees * Math.PI) / 180;
const around = (count, point) => Array.from({ length: count }, (_, step) => point((TURN * step) / count));

// Every outline sits in a square from -1 to 1 with y pointing down, as a list of pieces that
// are drawn over each other.
const oval = (x, y, rx, ry) => `M${at([x - rx, y])}a${fixed(rx)} ${fixed(ry)} 0 1 0 ${fixed(2 * rx)} 0a${fixed(rx)} ${fixed(ry)} 0 1 0 ${fixed(-2 * rx)} 0z`;
const polygon = (points) => `M${points.map(at).join('L')}z`;

/** A polygon with round corners. The points mark the outline before rounding. */
function soft(points, radius) {
  const corner = ([x, y], index) => {
    const [before, after] = [points.at(index - 1), points[(index + 1) % points.length]].map(([ox, oy]) => {
      const share = Math.min(radius / Math.hypot(ox - x, oy - y), 0.5);
      return [x + (ox - x) * share, y + (oy - y) * share];
    });
    return `${index ? 'L' : 'M'}${at(before)}Q${at([x, y])} ${at(after)}`;
  };
  return `${points.map(corner).join('')}z`;
}

/** Between an ellipse (power 2) and a rectangle. */
const rounded = (rx, ry, power) => polygon(around(SMOOTH, (angle) => {
  const [c, s] = [Math.cos(angle), Math.sin(angle)];
  return [rx * Math.sign(c) * Math.abs(c) ** (2 / power), ry * Math.sign(s) * Math.abs(s) ** (2 / power)];
}));

/** Points that alternate between two radii, for stars. Equal radii give a polygon. */
const ring = (count, inner, outer, start = -90) => Array.from({ length: 2 * count }, (_, index) => {
  const angle = radians(start + (180 * index) / count);
  const radius = index % 2 ? inner : outer;
  return [radius * Math.cos(angle), radius * Math.sin(angle)];
});

const petals = (count, distance, size, start = -90) => [
  oval(0, 0, distance, distance),
  ...Array.from({ length: count }, (_, index) => {
    const angle = radians(start + (360 * index) / count);
    return oval(distance * Math.cos(angle), distance * Math.sin(angle), size, size);
  }),
];

const wavy = (amount) => polygon(around(SMOOTH, (angle) => [
  (0.88 + amount * Math.sin(3 * angle + 0.6)) * Math.cos(angle),
  (0.88 + amount * Math.sin(2 * angle + 1.1)) * Math.sin(angle),
]));

/** A round body that narrows to a soft point at the top. */
const drop = (tip, rx, middle, ry) => [
  `M${at([-0.1, tip + 0.06])}Q${at([0, tip - 0.04])} ${at([0.1, tip + 0.06])}`,
  `C${at([0.34, tip + 0.5])} ${at([rx, middle - 0.5])} ${at([rx, middle])}`,
  `C${at([rx, middle + ry * 0.62])} ${at([rx * 0.56, middle + ry])} ${at([0, middle + ry])}`,
  `C${at([-rx * 0.56, middle + ry])} ${at([-rx, middle + ry * 0.62])} ${at([-rx, middle])}`,
  `C${at([-rx, middle - 0.5])} ${at([-0.34, tip + 0.5])} ${at([-0.1, tip + 0.06])}z`,
].join('');

const arched = (shoulder, bottom, corner) => [
  `M${at([-0.88, shoulder])}C${at([-0.88, shoulder - 1.12])} ${at([0.88, shoulder - 1.12])} ${at([0.88, shoulder])}`,
  `L${at([0.88, bottom - corner])}Q${at([0.88, bottom])} ${at([0.88 - corner, bottom])}`,
  `L${at([-0.88 + corner, bottom])}Q${at([-0.88, bottom])} ${at([-0.88, bottom - corner])}z`,
].join('');

const HEART = 'M0 .92C-.35 .68 -1 .28 -1 -.28C-1 -.94 -.26 -1.06 0 -.52C.26 -1.06 1 -.94 1 -.28C1 .28 .35 .68 0 .92z';
const LEAF = 'M.9 -.9C-.5 -.98 -.98 -.2 -.86 .62Q-.84 .86 -.6 .88C.3 .98 .98 .4 .9 -.9z';

/** For each shape: its pieces, how far down the eyes sit, and their size. */
export const SHAPES = {
  blob: [() => [wavy(0.1)], 0, 1],
  pebble: [() => [rounded(0.98, 0.8, 2.3)], 0, 1],
  bean: [() => [oval(-0.12, -0.46, 0.54, 0.5), oval(0.1, 0, 0.6, 0.64), oval(-0.12, 0.46, 0.54, 0.5)], -0.1, 0.85],
  egg: [() => [drop(-0.98, 0.82, 0.18, 0.78)], 0.12, 0.95],
  squircle: [() => [rounded(0.92, 0.92, 4.2)], 0, 1],
  tablet: [() => [rounded(0.99, 0.66, 3.6)], 0, 0.9],
  capsule: [() => [rounded(0.64, 0.98, 3.2)], -0.16, 0.8],
  cylinder: [() => [rounded(0.78, 0.94, 5.5)], -0.06, 0.9],
  hex: [() => [soft(ring(3, 1.02, 1.02), 0.34)], 0, 1],
  gem: [() => [soft([[-0.56, -0.82], [0.56, -0.82], [1, -0.2], [0, 0.98], [-1, -0.2]], 0.3)], -0.22, 0.9],
  crystal: [() => [soft([[0, -1], [0.68, -0.42], [0.68, 0.42], [0, 1], [-0.68, 0.42], [-0.68, -0.42]], 0.24)], 0, 0.8],
  wedge: [() => [soft([[0, -1.16], [1.08, 0.88], [-1.08, 0.88]], 0.62)], 0.28, 0.85],
  shield: [() => [soft([[-0.88, -0.84], [0.88, -0.84], [0.86, 0.2], [0, 1.04], [-0.86, 0.2]], 0.4)], -0.16, 0.95],
  dome: [() => [arched(0.2, 0.72, 0.3)], 0.08, 0.95],
  arch: [() => [arched(-0.06, 0.94, 0.24)], 0.02, 0.95],
  cloud: [() => [oval(-0.56, 0.24, 0.42, 0.42), oval(0.56, 0.24, 0.42, 0.42), oval(-0.2, -0.2, 0.5, 0.5), oval(0.34, -0.06, 0.42, 0.42), oval(0, 0.3, 0.6, 0.36)], 0.1, 0.85],
  teardrop: [() => [drop(-1.02, 0.8, 0.26, 0.72)], 0.3, 0.9],
  leaf: [() => [LEAF], 0.02, 0.85],
  square: [() => [soft([[-0.88, -0.88], [0.88, -0.88], [0.88, 0.88], [-0.88, 0.88]], 0.3)], 0, 1],
  sparkle: [() => [soft(ring(4, 0.6, 1.16), 0.34)], 0, 0.75],
  clover: [() => petals(4, 0.46, 0.5, -45), 0, 0.95],
  flower: [() => petals(6, 0.56, 0.4), 0, 0.9],
  heart: [() => [HEART], -0.16, 0.9],
  house: [() => [soft([[0, -1.02], [0.94, -0.18], [0.78, 0.9], [-0.78, 0.9], [-0.94, -0.18]], 0.24)], 0.18, 0.9],
  star: [() => [soft(ring(5, 0.64, 1.12), 0.34)], 0.04, 0.8],
  pumpkin: [() => [oval(-0.5, 0.12, 0.46, 0.68), oval(0.5, 0.12, 0.46, 0.68), oval(0, 0.12, 0.52, 0.76), soft([[-0.12, -0.96], [0.18, -0.96], [0.14, -0.4], [-0.14, -0.4]], 0.1)], 0.08, 0.9],
  turkey: [() => [...petals(7, 0.58, 0.34), oval(0, 0.3, 0.62, 0.62)], 0.16, 0.85],
};

// The arithmetic below is on 32-bit unsigned numbers, as in Grok's own rule.
const mix = (a, b) => Math.imul(a, b) >>> 0;

function hash(text) {
  let value = 2166136261;
  for (const char of text) value = mix(value ^ char.codePointAt(0), 16777619);
  return value;
}

/** The shape a bot with no chosen shape is given. */
export function defaultShape(id) {
  let value = hash(id);
  for (const [shift, factor] of [[16, 73244475], [13, 3266489909]]) value = mix(value ^ (value >>> shift), factor);
  return DEFAULT_SHAPES[((value ^ (value >>> 16)) >>> 0) % DEFAULT_SHAPES.length];
}

/** The color a bot with no chosen color is given. */
export function defaultColor(id) {
  const seed = (hash(id) + 1831565813) >>> 0;
  const first = mix(seed ^ (seed >>> 15), seed | 1);
  const value = (first ^ ((first + mix(first ^ (first >>> 7), first | 61)) >>> 0)) >>> 0;
  return DEFAULT_COLORS[Math.floor((((value ^ (value >>> 14)) >>> 0) * DEFAULT_COLORS.length) / 2 ** 32)];
}

const named = (table, name) => typeof name === 'string' && Object.hasOwn(table, name);

/**
 * The names of a bot's shape and color, as Grok shows them. `bot` holds `id` and maybe
 * `shape` and `color`, which Grok's own record calls `avatarShape` and `avatarColor`: whatever
 * hands a bot over has to rename them. The bot comes from an app's records, so nothing about
 * it is taken on trust: a name that is not in the tables, or not text at all, gets the default.
 */
export function look(bot) {
  const id = typeof bot?.id === 'string' ? bot.id : '';
  return {
    shape: named(SHAPES, bot?.shape) ? bot.shape : defaultShape(id),
    color: named(COLORS, bot?.color) ? bot.color : defaultColor(id),
  };
}

const drawn = new Map();

/** What to draw for a bot: the pieces of its outline, its fill, and its two eyes. */
export function headOf(bot) {
  const { shape, color } = look(bot);
  const [pieces, down, size] = SHAPES[shape];
  if (!drawn.has(shape)) drawn.set(shape, pieces());
  const eye = (side) => ({ cx: fixed(side * 0.27 * size), cy: down, rx: fixed(0.125 * size), ry: fixed(0.245 * size) });
  return { pieces: drawn.get(shape), fill: COLORS[color], eyes: [eye(-1), eye(1)] };
}
