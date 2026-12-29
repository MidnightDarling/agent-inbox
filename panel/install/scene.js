// The scene of the installer. HOWL comes up out of the desktop, then the app and the folder. Whoever pulls the
// app towards the folder pulls the howl longer. Once the app is in, the howl breaks out over the whole screen, and out of
// its characters comes the figure (end.js). Pressed, it howls and leaps to where the panel will be, and the app is opened.

import { endOf, letGo } from './end.js';
import { both, clamp, hash, inkOn, out } from './ink.js';
import { ringsOver } from './rings.js';
import { reason } from './strings.js';
import { thingsIn } from './things.js';
import { signAt, wordIn } from './word.js';

/** When the two things come, how long the howl is held at its longest at the least, and how often it sounds when nothing is done. In s. */
const [THINGS, HELD, AGAIN] = [1.25, .55, 5.5];
/** How long the howl takes to run off the screen, and to come back where the app was refused. */
const [RUNS, RETURNS] = [.7, .5];
/** How long the figure waits before it goes on by itself. */
const WAITS = 14;

const part = (id) => document.getElementById(id);
const pointer = { x: 0, y: 0, there: false };
document.addEventListener('pointermove', (event) => { [pointer.x, pointer.y, pointer.there] = [event.clientX, event.clientY, true]; });
document.addEventListener('pointerleave', () => { pointer.there = false; });
/** How large everything is, by the screen. */
export const share = () => Math.min(innerWidth / 1440, innerHeight / 900);
const places = () => {
  const middle = innerWidth / 2;
  return {
    word: { x: middle, y: innerHeight * .35 },
    app: { x: middle - 250 * share(), y: innerHeight * .69 },
    folder: { x: middle + 250 * share(), y: innerHeight * .69 },
    figure: { x: middle, y: innerHeight * .47 },
  };
};

/**
 * Play the scene. `text` holds its words, `calm` says that nothing is to move by itself, and `api` is the window. Answers
 * `leave`, which ends it from outside: it does nothing while the app is being copied, for then it is done in a moment, and once
 * the app is in it lets the figure come to its end.
 */
export function play({ api, text, calm }) {
  const ink = inkOn(part('air'));
  const word = wordIn({ wide: innerWidth * .86, tall: innerHeight * .36 });
  const rings = ringsOver();
  /** When each thing happened, in s on the page's clock, or null while it has not. */
  const when = { rose: null, things: null, dropped: null, broke: null, left: null };
  /** The page's clock, when it last howled by itself, how far the howl has run off the screen, the end once it has begun, whether the page is over, and whether it can be seen. */
  let [clock, sounded, run, end, over, shown] = [0, 0, 0, null, false, false];

  const things = thingsIn(part('app'), part('folder'), places, {
    calm,
    taken: () => {
      part('why').textContent = '';
      if (!calm) rings.howl(things.app().x, things.app().y, clock, { loud: .55, reach: 420 });
    },
    dropped: async () => {
      if (over) return;
      when.dropped = clock;
      const kept = await api.install();
      if (over) return;
      if (kept.installed) setTimeout(breakOut, Math.max(0, HELD - (clock - when.dropped)) * 1000);
      else refuse(kept);
    },
  });

  const cellsNow = () => word.cells(places().word, things.pull(), both(run) ** 2);

  /** The howl breaks out: every character of the word is let go. */
  function breakOut() {
    const { folder } = places();
    end = endOf({ flying: letGo(cellsNow(), folder, ({ column, row }) => signAt(column, row, clock)), places, pointer, calm });
    when.broke = clock;
    if (!calm) rings.howl(folder.x, folder.y, clock, { loud: 1, speed: 760, reach: 1700 });
  }

  /** The app was not installed: it comes out of the folder again, and one line says why. */
  function refuse(kept) {
    [when.dropped, sounded] = [null, clock];
    things.refuse();
    part('why').textContent = reason(text, kept);
  }

  /** Go without having come to the end: everything fades where it is. Once the app is in there is only going on, for it is to be opened. */
  function leave() {
    if (end) {
      press();
      return;
    }
    if (over || when.dropped !== null) return;
    over = true;
    things.stop();
    document.body.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 260, fill: 'forwards', easing: 'ease' }).finished.then(() => api.done());
  }

  function press() {
    if (when.left !== null || !end || clock - when.broke < end.whole) return;
    when.left = clock;
    const { figure } = places();
    if (!calm) rings.howl(figure.x, figure.y, clock, { loud: 1, speed: 820, reach: 1600, first: 120 });
  }

  /** The word as it stands, or as it comes up from the desktop. */
  function drawWord() {
    const { app, word: at } = places();
    const [from, wide] = [at.x - innerWidth * .43, innerWidth * .86];
    for (const cell of cellsNow()) {
      const grows = .68 + .32 * clamp((cell.x - from) / wide) ** 1.3;
      if (calm) {
        ink.put(cell.x, cell.y, signAt(cell.column, cell.row, 0), grows * cell.bright * out((clock - when.rose) / .5));
        continue;
      }
      const late = Math.hypot(cell.x - app.x, cell.y - app.y) / 1500 + .35 * hash(cell.column, cell.row, 6);
      const up = out((clock - when.rose - late) / .85);
      if (up <= 0) continue;
      const sound = rings.at(cell.x, cell.y, clock);
      const near = pointer.there ? clamp(1 - Math.hypot(cell.x - pointer.x, cell.y - pointer.y) / 130) ** 2 : 0;
      const lift = up + sound * .5 + near * .8;
      const sway = Math.sin(clock * 1.1 + cell.x * .006 + cell.row * .16) * 2.2;
      ink.put(cell.x, cell.y + (1 - up) * (60 + 70 * hash(cell.row, cell.column)) - (lift - up) * 9 + sway,
        signAt(cell.column, cell.row, clock, .35 + (sound > .2 ? 7 : 0)), Math.min(1, grows * (cell.bright + sound * .6 + near * .5)) * up, { lift, scale: .7 + .3 * up });
    }
  }

  /** The end as it stands, with the key that lies over the figure while it waits. */
  function drawEnd() {
    const [age, gone] = [clock - when.broke, when.left === null ? null : clock - when.left];
    const { x, y, side } = end.draw(ink, clock, age, gone, (a, b) => rings.at(a, b, clock));
    const key = part('figure');
    const waits = age >= end.whole && gone === null;
    if (waits) {
      const [wide, tall] = [side * 11, side * 6.6];
      key.style.cssText = `left: ${x - wide / 2}px; top: ${y - tall / 2}px; width: ${wide}px; height: ${tall}px`;
      if (key.hidden) {
        key.hidden = false;
        key.focus({ preventScroll: true });
        if (!calm) rings.howl(x, y, clock, { loud: .8, reach: 900, first: 130 });
      }
      if (age > WAITS) press();
    } else key.hidden = true;
    if (gone !== null && end.left(gone) && !over) {
      over = true;
      api.done();
    }
  }

  let before = performance.now() / 1000;
  const began = before;
  function frame(ms) {
    const length = clamp(ms / 1000 - before, 0, .05);
    [before, clock] = [ms / 1000, ms / 1000 - began];
    if (when.rose === null) when.rose = clock;
    if (when.things === null && clock - when.rose > (calm ? 0 : THINGS)) {
      when.things = clock;
      things.rise(clock);
      sounded = clock - AGAIN + 1.1;
    }
    run = calm ? 0 : clamp(run + (when.dropped === null ? -length / RETURNS : length / RUNS));
    if (!calm && when.things !== null && when.dropped === null && !things.held && clock - sounded > AGAIN) {
      sounded = clock;
      rings.howl(places().app.x, places().app.y, clock, { loud: .7, speed: 430, reach: 820, first: 60 });
    }
    rings.draw(ink, clock);
    things.step(clock, length, end ? out((clock - when.broke - (calm ? 0 : .5)) / .5) : 0);
    if (end) drawEnd();
    else drawWord();
    ink.flush();
    // Only what has been drawn can be seen, and be left.
    if (!shown) api.here();
    shown = true;
    if (!over) requestAnimationFrame(frame);
  }

  part('figure').addEventListener('click', press);
  requestAnimationFrame(frame);
  return leave;
}
