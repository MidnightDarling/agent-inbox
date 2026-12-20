// The first run: HOWL is said, then the page opens further down and the apps found on this computer stand
// there to be connected, one by one. When the user goes on, the panel takes the page's place.

import { el, replay, say } from '../scripts/dom.js';
import { requests } from '../wake/requests.js';
import { field, strip } from './field.js';
import { mountGate } from './gate.js';
import { mountLeave } from './leave.js';
import { arrange } from './order.js';
import { holding } from './pace.js';
import { lines, read } from './poem.js';
import { mountPoem } from './recite.js';
import { textsFor } from './strings.js';
import { mountWho } from './who.js';

/** How long the last line stands alone before the page opens, and how long when the poem was gone past, in ms. */
const HOLD = 2400;
const PAST = 500;
/** How long the opening takes, and the leaving, in ms. */
const OPENING = 1500;
const LEAVE = 550;
/** The least time between two steps on through the poem, in ms: one turn of the wheel is one step. */
const STEP_REST = 380;
/** A character of the field, in px: its width and its line. */
const CELL = [9, 18];
/** How many other characters a letter of the name rolls through, and the seeds its two halves roll from. */
const TURNS = 7;
const SEEDS = [20, 40];
/** What the name gains when the page opens. */
const BOX = 'BOX';

const page = document.documentElement;
const part = (id) => document.getElementById(id);
const perch = document.querySelector('.perch');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

/** Letters of the name, each landing after a short roll through other characters. Where nothing is to move they are simply there. */
function letters(word, seed) {
  return [...word].map((letter, index) => {
    if (still) return el('span', { text: letter });
    const roll = el('span', { class: 'ws', text: strip(letter, TURNS, seed + index) });
    roll.style.setProperty('--d', `${index * .09}s`);
    return el('span', { class: 'wc' }, roll);
  });
}

function name(word, seed) {
  part('mark').append(...letters(word, seed));
  part('mark').classList.add('on');
}

/** What is on the page besides the poem and the apps: the field behind them, who wrote the poem, the words on the keys. */
function lay(text, author) {
  const box = part('plate').getBoundingClientRect();
  const signs = field(Math.ceil(box.width / CELL[0]) + 1, Math.ceil(box.height / CELL[1]) + 1);
  say(part('field'), signs);
  say(part('by'), author);
  say(part('way'), text.skip);
}

/** The keys and the wheel that step on through the poem while it is said, and Escape that goes past it. */
function listen(poem, saying, skip) {
  let stepped = 0;
  const step = () => {
    if (!saying() || performance.now() - stepped < STEP_REST) return;
    stepped = performance.now();
    poem.advance();
  };
  document.addEventListener('keydown', (event) => {
    if (!saying() || event.metaKey || event.ctrlKey || event.altKey) return;
    // Escape goes past the poem wherever the focus is. Any other key pressed on a button belongs to that button.
    if (event.key === 'Escape') skip();
    else if (event.target.closest?.('button')) return;
    else if ([' ', 'Enter', 'ArrowDown', 'ArrowRight', 'PageDown'].includes(event.key)) step();
    else return;
    event.preventDefault();
  });
  part('poem').addEventListener('wheel', (event) => { if (event.deltaY > 0) step(); }, { passive: true });
  part('poem').addEventListener('click', step);
}

/** The poem begins: said line by line or, where nothing is to move, simply there from its title on. */
function begin(poem) {
  if (!still) return poem.recite();
  part('poem').toggleAttribute('data-laid', true);
  return poem.lay();
}

/** The line that leaves without connecting is offered, or with `gone` it is not: then it can be neither seen nor pressed. */
function offer(gone) {
  const way = part('way');
  // The focus it held goes to the first name, or to the key that leads in.
  if (gone && document.activeElement === way) (part('who').querySelector('button') ?? part('enter')).focus({ preventScroll: true });
  way.classList.toggle('gone', gone);
  way.disabled = gone;
}

/**
 * The page opens: the name takes its second half, the poem moves up to rest, and the apps come to stand under it.
 * `ways()` is called as soon as the names can be reached.
 */
async function open(poem, who, text, ways) {
  page.dataset.phase = 'who';
  name(BOX, SEEDS[1]);
  part('unfold').classList.remove('shut');
  part('unfold').inert = false;
  ways();
  part('by').classList.add('gone');
  say(part('way'), text.later);
  replay(perch, 'hop');
  who.arrive();
  if (!still) {
    poem.settle(OPENING);
    await wait(OPENING);
  }
  // From here on the poem can be scrolled back through, with the keyboard too, and an app's explanation may reach up over it.
  part('poem').toggleAttribute('data-rest', true);
  part('poem').tabIndex = 0;
  part('unfold').classList.add('open');
}

/** Bring the poem and the apps to the page. `ways()` is called whenever what is connected has changed. */
function mount(given, parts, text, host, ways) {
  const poem = mountPoem(part('poem'), part('lines'), parts, {
    titleGone: () => name(parts[0].text, SEEDS[0]),
    turned: () => replay(perch, 'hop'),
  });
  const apps = arrange(given.apps);
  // One request at a time, in the order the keys were pressed: the window answers each on a thread of its own.
  let turn = Promise.resolve();
  const ask = (action) => (...values) => {
    turn = turn.then(() => host[action](...values)).catch(() => false);
    return turn;
  };
  const who = mountWho(part('who'), apps, {
    text, still, changed: ways, host: { connect: ask('connect'), allow: ask('allow') },
    // Claude is connected: Clawd hops on the top edge.
    lit: (id) => { if (id === 'claude') replay(perch, 'hop'); },
    chose: (app, y, from) => (app ? leave.show(app, y, from) : leave.hide()),
  });
  const leave = mountLeave(part('leave'), part('lineup'), { text, connect: who.connect, disconnect: who.disconnect, allow: who.allow });
  // Escape, or a press anywhere but on the names and the leave, puts the leave away.
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') who.choose(null); });
  document.addEventListener('click', (event) => { if (!who.holds(event.target) && !leave.holds(event.target)) who.choose(null); });
  // The way into the panel is open once something is connected, or when there is nothing here to connect.
  return { poem, who, ready: () => who.any() || apps.length === 0 };
}

async function start() {
  page.dataset.host = 'window';
  const host = await requests('first');
  const given = await host.first();
  const text = textsFor(given.language);
  const parts = lines(read(given.poem));
  page.lang = given.language;
  page.dataset.motion = given.motion === 'rich' ? 'rich' : 'calm';
  await Promise.all([document.fonts.load('15px "JetBrains Mono"'), document.fonts.load('17px "Workbench"')]);
  lay(text, parts.find((line) => line.kind === 'signature').text);

  let phase = 'poem';
  const hold = holding();
  const ways = () => {
    gate(stage.ready());
    offer(phase !== 'poem' && stage.ready());
  };
  const stage = mount(given, parts, text, host, ways);
  const leave = async () => {
    if (phase === 'gone') return;
    phase = 'gone';
    part('plate').toggleAttribute('data-on', false);
    await wait(still ? 0 : LEAVE);
    // The panel reads the settings as it takes over, so every connection asked for is saved first.
    await stage.who.idle();
    // Whatever the window answers, the page has gone: there is nothing left here to go back to.
    await host.done().catch((error) => console.error('The window could not take over:', error));
  };
  // Going past the poem: it is all there at once, and the page opens without the long hold on its last line, begun or not.
  const skip = () => { hold.cut(PAST); stage.poem.finish(); };
  part('way').onclick = () => (phase === 'poem' ? skip() : leave());
  // The key that leads in decodes the page's whole name, and then the panel follows.
  part('enter').setAttribute('aria-label', text.enter);
  part('enter').title = text.enter;
  const gate = mountGate(part('enter'), { word: `${parts[0].text}${BOX}`, enter: leave, still, rich: given.motion === 'rich' });
  listen(stage.poem, () => phase === 'poem', skip);
  ways();

  part('plate').toggleAttribute('data-on', true);
  perch.classList.add('peek');
  await host.here();
  begin(stage.poem);
  await stage.poem.rested;
  await hold.rest(still ? 0 : HOLD);
  if (phase !== 'poem') return;
  phase = 'who';
  await open(stage.poem, stage.who, text, ways);
}

start();
