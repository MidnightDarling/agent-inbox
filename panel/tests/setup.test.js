// The setup view as a whole: what the user can switch there reaches the settings, and its foot is there.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { CLEAREST } from '../scripts/data/adopt.js';
import { createStore, withUi } from '../scripts/store.js';
import { LANGUAGES, stringsFor } from '../scripts/strings.js';
import { DOOR_PIECE } from '../scripts/views/door-piece.js';
import { starts } from '../scripts/views/door.js';
import { TABS, mountSetup, tabOf } from '../scripts/views/setup.js';
import { state } from './helpers.js';
import { page } from './standin.js';

const text = stringsFor('en');

/** The setup view for a state on a stand-in page, drawn again after every change, in the language of its settings: English unless a test says otherwise. */
function setup(t, overrides = {}) {
  globalThis.document = page();
  document.addEventListener = () => {};
  globalThis.ResizeObserver = class { observe() {} };
  t.after(() => { delete globalThis.document; delete globalThis.ResizeObserver; });
  const root = document.createElement('div');
  document.body.append(root);
  const store = createStore(state({ ...overrides, settings: { language: 'en', ...overrides.settings }, ui: { view: 'setup', ...overrides.ui } }));
  const update = mountSetup(root, store);
  const draw = (next) => update(next, stringsFor(next.settings.language));
  store.subscribe(draw);
  draw(store.get());
  return { root, store };
}

const lineOf = (root, name) => root.querySelectorAll('.line').find((node) => node.querySelector('.sw')?.getAttribute('aria-label') === name);

test('every on-off setting has its switch, and a press changes that setting alone', (t) => {
  for (const name of ['startup', 'sync', 'updates', 'wake', 'perch']) {
    const { root, store } = setup(t);
    const before = store.get().settings;
    const control = root.querySelectorAll('.sw').find((node) => node.getAttribute('aria-label') === text[name]);
    assert.ok(control, `${name} has a switch`);
    assert.equal(control.getAttribute('aria-checked'), 'true');
    control.click();
    assert.deepEqual(store.get().settings, { ...before, [name]: false });
    assert.equal(control.getAttribute('aria-checked'), 'false');
  }
});

test('what was read is hidden only once that is switched on, under the switch for what counts as read', (t) => {
  const { root, store } = setup(t);
  const control = lineOf(root, text.hideRead).querySelector('.sw');
  assert.equal(control.getAttribute('aria-checked'), 'false');
  control.click();
  assert.equal(store.get().settings.hideRead, true);
  assert.equal(control.getAttribute('aria-checked'), 'true');
  const names = root.querySelectorAll('.sw').map((node) => node.getAttribute('aria-label'));
  assert.equal(names.indexOf(text.hideRead), names.indexOf(text.sync) + 1);
});

test('whether a question without an answer stays can be chosen where what was read is hidden, and only there', (t) => {
  const { root, store } = setup(t);
  const line = lineOf(root, text.keepAsked);
  assert.equal(line.hidden, true);
  lineOf(root, text.hideRead).querySelector('.sw').click();
  assert.deepEqual([line.hidden, line.querySelector('.sw').getAttribute('aria-checked')], [false, 'true']);
  line.querySelector('.sw').click();
  assert.equal(store.get().settings.keepAsked, false);
  lineOf(root, text.hideRead).querySelector('.sw').click();
  assert.equal(line.hidden, true);
});

test('only that GitHub is asked is said under the pointer', (t) => {
  const { root } = setup(t);
  const said = root.querySelectorAll('.tt').filter((tip) => !tip.hidden).map((tip) => tip.textContent);
  assert.deepEqual(said, [text.updatesTip]);
});

test('a switch the window has no use for yet is left out', (t) => {
  const { root } = setup(t, { settings: { startup: null } });
  assert.equal(lineOf(root, text.startup).hidden, true);
});

/** What the line of starting at login says under its switch: what is to be seen, and what a screen reader is told. */
function under(root, words = text) {
  const line = lineOf(root, words.startup);
  const seen = line.querySelector('.fold-y');
  return [seen.classList.contains('shut') ? null : seen.querySelector('.why').textContent, line.querySelector('.heard').textContent || null];
}

test('why starting at login could not be switched is said under its switch, in the language of the panel, also when that changes', (t) => {
  for (const why of Object.keys(text.startupRefused)) {
    const { root, store } = setup(t, { settings: { startup: false } });
    assert.deepEqual(under(root), [null, null], 'nothing is said before anything was asked');
    store.set((now) => withUi(now, { refused: { stays: false, why } }));
    assert.deepEqual(under(root), [text.startupRefused[why], text.startupRefused[why]]);
    for (const { code } of LANGUAGES) {
      store.set((now) => ({ ...now, settings: { ...now.settings, language: code } }));
      const words = stringsFor(code);
      assert.deepEqual(under(root, words), [words.startupRefused[why], words.startupRefused[why]], code);
    }
  }
});

test('a reason the panel has no words for is told as one that is not known', (t) => {
  for (const why of ['constructor', 'somethingNew']) {
    const { root } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why } } });
    assert.deepEqual(under(root), [text.startupRefused.failed, text.startupRefused.failed]);
  }
});

test('it stands for as long as the switch stays as it was, whichever way that is', (t) => {
  for (const stays of [false, true]) {
    const { root, store } = setup(t, { settings: { startup: stays }, ui: { refused: { stays, why: 'denied' } } });
    assert.equal(under(root)[1], text.startupRefused.denied);
    // Pressed again, or allowed meanwhile in the system's own settings.
    store.set((now) => ({ ...now, settings: { ...now.settings, startup: !stays } }));
    assert.deepEqual(under(root), [null, null]);
  }
});

test('once the switch has moved it is over, and does not come back with the next press', (t) => {
  const { root, store } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why: 'switchedOff' } } });
  const move = (startup) => store.set((now) => ({ ...now, settings: { ...now.settings, startup } }));
  move(true);
  move(false);
  assert.deepEqual(under(root), [null, null], 'allowed in System Settings meanwhile, and then switched off here');
});

test('an answer that comes while the user looks elsewhere is told when they are back', (t) => {
  const { root, store } = setup(t, { settings: { startup: false }, ui: { view: 'inbox' } });
  store.set((now) => withUi(now, { refused: { stays: false, why: 'denied' } }));
  store.set((now) => withUi(now, { view: 'setup' }));
  assert.equal(under(root)[1], text.startupRefused.denied);
});

test('it is forgotten once the setup view is left, and said again when it happens again', (t) => {
  const { root, store } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why: 'denied' } } });
  store.set((now) => withUi(now, { view: 'inbox' }));
  store.set((now) => withUi(now, { view: 'setup' }));
  assert.deepEqual(under(root), [null, null]);
  store.set((now) => withUi(now, { refused: { stays: false, why: 'denied' } }));
  assert.equal(under(root)[1], text.startupRefused.denied);
});

test('no other line has words under it', (t) => {
  const { root } = setup(t, { settings: { startup: false }, ui: { refused: { stays: false, why: 'denied' } } });
  assert.equal(root.querySelectorAll('.why').length, 1);
});

test('the foot says which version this is and lets the user look for a newer one', (t) => {
  const { root } = setup(t, { version: '1.0.0' });
  const foot = root.querySelector('.sfoot');
  assert.equal(foot.querySelector('.ver').textContent, 'v1.0.0');
  assert.deepEqual(foot.querySelectorAll('button').map((key) => key.textContent), [text.lookNow, text.quit]);
});

const FAMILY = [{ id: 'claude', name: 'Claude Code', family: 'Claude' }, { id: 'duet', name: 'Claude Duet', label: 'Duet', within: 'claude' }, { id: 'gpt', name: 'GPT' }];
const boxes = (root) => root.querySelectorAll('.ck').map((box) => [box.getAttribute('aria-label'), box.getAttribute('aria-checked'), box.getAttribute('aria-disabled') === 'true']);

test('Claude has one line in setup, with a check for each of its apps and one sound for both', (t) => {
  const { root, store } = setup(t, { apps: FAMILY, settings: { hidden: { claude: false, duet: true, gpt: false } } });
  assert.deepEqual(boxes(root), [[text.showApp('Claude Code'), 'true', false], [text.showApp('Claude Duet'), 'false', false], [text.showApp('GPT'), 'true', false]]);
  assert.equal(root.querySelectorAll('.trig').length, 2);
  root.querySelectorAll('.ck')[1].click();
  assert.deepEqual(store.get().settings.hidden, { claude: false, duet: false, gpt: false });
  root.querySelectorAll('.ck')[0].click();
  assert.deepEqual(store.get().settings.hidden, { claude: true, duet: false, gpt: false });
  assert.equal(root.querySelectorAll('.trig')[0].classList.contains('muted'), false, 'the sound is still that of Duet');
});

test('Duet cannot be switched on where its app is not, but one that is on can be switched off', (t) => {
  const apps = FAMILY.map((app) => (app.id === 'duet' ? { ...app, missing: true } : app));
  const { root, store } = setup(t, { apps, settings: { hidden: { claude: false, duet: true } } });
  assert.deepEqual(boxes(root)[1], [`${text.showApp('Claude Duet')}, ${text.needsApp}`, 'false', true]);
  root.querySelectorAll('.ck')[1].click();
  assert.equal(store.get().settings.hidden.duet, true);
  assert.ok(root.querySelectorAll('small').some((node) => node.textContent === text.needsApp && !node.hidden));
  const on = setup(t, { apps, settings: { hidden: { claude: false, duet: false } } });
  assert.deepEqual(boxes(on.root)[1], [text.showApp('Claude Duet'), 'true', false]);
});

test('where Claude Code is the only one, its line is like any other', (t) => {
  const { root } = setup(t, { apps: [{ id: 'claude', name: 'Claude Code', family: 'Claude' }, { id: 'gpt', name: 'GPT' }] });
  assert.equal(root.querySelectorAll('.family').length, 0);
});

test('the line of Claude follows which apps there are', (t) => {
  const { root, store } = setup(t, { apps: FAMILY.filter((app) => app.id !== 'duet') });
  assert.equal(root.querySelectorAll('.family').length, 0);
  store.set((now) => ({ ...now, apps: FAMILY }));
  assert.deepEqual(boxes(root).map(([label]) => label), [text.showApp('Claude Code'), text.showApp('Claude Duet'), text.showApp('GPT')]);
  store.set((now) => ({ ...now, apps: FAMILY.filter((app) => app.id !== 'duet') }));
  assert.equal(root.querySelectorAll('.family').length, 0);
});

test('the view fades at an edge only where it goes on beyond it: there is no line under the header to cut it off', (t) => {
  const { root } = setup(t);
  const scroll = root.querySelector('.scroll');
  const at = (scrollTop) => {
    Object.assign(scroll, { scrollHeight: 900, clientHeight: 600, scrollTop });
    scroll.listeners.get('scroll').forEach((heard) => heard());
    return ['past', 'more'].map((name) => scroll.classList.contains(name));
  };
  assert.deepEqual([at(0), at(120), at(300)], [[false, true], [true, true], [true, false]]);
});

const tabsOf = (root) => root.querySelectorAll('.tab');
const pagesOf = (root) => root.querySelectorAll('.page');
/** The labels and names of the lines on the page that shows: what a setting is called, or what its switch is called. */
const shown = (root) => pagesOf(root).filter((one) => !one.hidden).flatMap((one) => one.querySelectorAll('.line'))
  .filter((line) => !line.hidden).map((line) => line.querySelector('.line-label')?.textContent || line.querySelector('.sw')?.getAttribute('aria-label') || line.querySelector('.app-mark, .ck') && 'app');

test('setup has five tabs with HALL in the middle, and one page shows at a time with the settings that belong to it', (t) => {
  const { root, store } = setup(t);
  const tabs = tabsOf(root);
  assert.deepEqual(TABS, ['look', 'inbox', 'hall', 'apps', 'system']);
  assert.deepEqual(tabs.map((tab) => tab.textContent || tab.querySelectorAll('i').map((letter) => letter.textContent).join('')),
    [text.tabLook, text.tabInbox, 'HALL', text.tabApps, text.tabSystem]);
  // What a reader of the screen goes by: a named row of tabs, each of which says which page is its own.
  const bar = root.querySelector('.tabs');
  assert.deepEqual([bar.getAttribute('role'), bar.getAttribute('aria-label')], ['tablist', 'SETUP']);
  assert.deepEqual(bar.children, tabs, 'the row holds the tabs and nothing else');
  assert.ok(tabs.every((tab) => tab.getAttribute('role') === 'tab'));
  assert.ok(pagesOf(root).every((one) => one.getAttribute('role') === 'tabpanel'));
  assert.deepEqual(tabs.map((tab) => tab.getAttribute('aria-controls')), pagesOf(root).map((one) => one.getAttribute('id')));
  assert.equal(new Set(pagesOf(root).map((one) => one.getAttribute('id'))).size, TABS.length);
  const pages = {
    look: [text.language, text.motion, text.clear],
    inbox: [text.recent, text.sync, text.hideRead, text.replySound],
    hall: [text.wake, text.perch],
    apps: store.get().apps.map(() => 'app'),
    system: [text.startup, text.updates],
  };
  for (const [index, name] of TABS.entries()) {
    tabs[index].click();
    assert.equal(store.get().ui.tab, name);
    assert.deepEqual(pagesOf(root).map((one) => one.hidden), TABS.map((other) => other !== name), `${name} alone shows`);
    assert.deepEqual(shown(root), pages[name], name);
    assert.deepEqual(tabs.map((tab) => [tab.getAttribute('aria-selected'), tab.getAttribute('tabindex')]), TABS.map((other) => (other === name ? ['true', '0'] : ['false', '-1'])));
    assert.equal(pagesOf(root)[index].getAttribute('aria-labelledby'), tabs[index].getAttribute('id'));
  }
  assert.equal(root.querySelectorAll('.sfoot').length, 1, 'the foot stands under every page');
});

test('a state that names no tab shows the first, and the tabs say their names in the language of the panel', (t) => {
  const { root, store } = setup(t);
  assert.equal(tabOf(store.get()), 'look');
  assert.equal(tabOf(withUi(store.get(), { tab: 'nowhere' })), 'look');
  for (const { code } of LANGUAGES) {
    store.set((state) => ({ ...state, settings: { ...state.settings, language: code } }));
    const words = stringsFor(code);
    assert.deepEqual(tabsOf(root).filter((tab) => !tab.classList.contains('hall')).map((tab) => tab.textContent), [words.tabLook, words.tabInbox, words.tabApps, words.tabSystem], code);
    // A reader of the screen hears the word that is seen, then what it names, and one word only once.
    const heard = { en: 'Hall', de: 'HALL, Galerie', 'zh-CN': 'HALL, 展馆', 'zh-TW': 'HALL, 展館' };
    assert.equal(tabsOf(root)[2].getAttribute('aria-label'), heard[code], code);
  }
});

test('the arrow keys go to the neighbouring tab and show it, round the ends; Home and End go to the first and the last', (t) => {
  const { root, store } = setup(t);
  const [bar, tabs] = [root.querySelector('.tabs'), tabsOf(root)];
  const press = (key, from, held = {}) => {
    let kept = 0;
    bar.listeners.get('keydown').forEach((heard) => heard({ key, target: from, ...held, preventDefault: () => { kept += 1; } }));
    return kept;
  };
  assert.equal(press('ArrowRight', tabs[0]), 1);
  assert.deepEqual([store.get().ui.tab, document.activeElement], ['inbox', tabs[1]]);
  press('ArrowLeft', tabs[0]);
  assert.equal(store.get().ui.tab, 'system', 'left of the first is the last');
  press('ArrowRight', tabs[4]);
  assert.equal(store.get().ui.tab, 'look', 'right of the last is the first');
  press('End', tabs[1]);
  assert.equal(store.get().ui.tab, 'system');
  press('Home', tabs[3]);
  assert.equal(store.get().ui.tab, 'look');
  assert.equal(press('a', tabs[0]), 0, 'any other key is left alone');
  assert.equal(press('ArrowRight', root), 0, 'and so is a key from elsewhere');
  for (const held of ['metaKey', 'ctrlKey', 'altKey']) assert.equal(press('ArrowRight', tabs[0], { [held]: true }), 0, `held with ${held} a key is the system's`);
  assert.equal(store.get().ui.tab, 'look');
  assert.ok(tabs.every((tab) => tab.listeners.get('mousedown')?.length), 'a press of the pointer finds a tab as it finds any button');
});

test('the way into the hall is a piece that plays when its page comes and under the pointer, and a press on it goes in', async (t) => {
  const { root, store } = setup(t);
  const door = root.querySelector('.door');
  const frames = door.querySelectorAll('.frame');
  assert.equal(door.querySelector('.door-go').textContent, text.hallGo, 'the key says where it leads');
  assert.ok(frames.every((frame) => frame.getAttribute('aria-hidden') === 'true'), 'the piece is not read out character by character');
  // Each frame is told when it comes and how long it stays; the style sheet does the rest.
  assert.deepEqual(frames.map((frame) => frame.textContent), DOOR_PIECE.map(([, art]) => art));
  assert.deepEqual(frames.map((frame) => [frame.style.properties.get('--at'), frame.style.properties.get('--hold')]),
    DOOR_PIECE.map(([hold], index) => [`${starts(DOOR_PIECE)[index]}ms`, `${hold}ms`]));
  assert.equal(door.classList.contains('play'), false, 'at rest on another page');
  store.set((state) => withUi(state, { tab: 'hall' }));
  assert.equal(door.classList.contains('play'), true, 'it plays when its page comes');
  door.classList.remove('play');
  store.set((state) => withUi(state, { openTone: null }));
  assert.equal(door.classList.contains('play'), false, 'and not again while the page stays');
  store.set((state) => withUi(state, { view: 'inbox' }));
  store.set((state) => withUi(state, { view: 'setup' }));
  assert.equal(door.classList.contains('play'), true, 'coming back to setup with that page open plays it again');
  door.classList.remove('play');
  door.listeners.get('pointerenter').forEach((heard) => heard({}));
  assert.equal(door.classList.contains('play'), true, 'and so does the pointer');
  // A piece that is still playing starts again: the page is made to look while the class is off, or nothing would begin anew.
  const looked = [];
  Object.defineProperty(door, 'offsetWidth', { get: () => looked.push(door.classList.contains('play')) });
  door.listeners.get('pointerenter').forEach((heard) => heard({}));
  assert.deepEqual([looked, door.classList.contains('play')], [[false], true]);
  let asked = 0;
  globalThis.window = { pywebview: { api: { hall: async () => { asked += 1; } } } };
  t.after(() => { delete globalThis.window; });
  door.click();
  await new Promise((resolve) => { setTimeout(resolve, 0); });
  assert.equal(asked, 1);
});

test('the piece on the way into the hall is the one in the gallery, frame for frame', () => {
  const file = readFileSync(new URL('../../gallery/the-light-walks-with-you.howl.txt', import.meta.url), 'utf8');
  const [head, body] = file.split('\n---\n');
  assert.match(head, /^# author: Claude Fable 5\.2$/m);
  const parts = body.split(/^=== FRAME (\d+)ms ===\n/m).slice(1);
  const frames = [];
  for (let at = 0; at < parts.length; at += 2) frames.push([Number(parts[at]), parts[at + 1].replace(/\n+$/, '').split('\n')]);
  const tall = Math.max(...frames.map(([, rows]) => rows.length));
  const filled = [...Array(tall).keys()].filter((row) => frames.some(([, rows]) => (rows[row] ?? '').trim()));
  // Rows that are empty in every frame are left out, as the hall leaves them out.
  const cut = frames.map(([hold, rows]) => [hold, [...Array(filled.at(-1) - filled[0] + 1).keys()].map((row) => rows[filled[0] + row] ?? '').join('\n')]);
  assert.deepEqual(DOOR_PIECE, cut);
  assert.deepEqual(starts([[100, ''], [250, ''], [40, '']]), [0, 100, 350]);
});

test('the piece plays once and comes to rest on its last frame, also where nothing is to move', () => {
  const css = readFileSync(new URL('../styles/setup-tabs.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ');
  assert.ok(css.includes('.frame { grid-area: 1 / 1;') && css.includes('opacity: 0; }'), 'a frame is not seen by itself');
  assert.ok(css.includes('.frame:last-child { opacity: 1; }'), 'but the last one is: it is what rests there, and what reduced motion shows');
  assert.ok(css.includes('.door.play .frame { animation: frame-shows var(--hold) linear var(--at) 1; }'));
  assert.ok(css.includes('.door.play .frame:last-child { animation: frame-waits var(--at) linear 0s 1; }'));
});

test('HALL flickers through once when the view comes, and again and again only in rich motion while the panel is open', () => {
  const sheet = (name) => readFileSync(new URL(`../styles/${name}`, import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ');
  const [tabs, rich] = [sheet('setup-tabs.css'), sheet('motion-rich.css')];
  assert.ok(tabs.includes('.view.on .tab.hall > i { animation: howl-catch 1.5s linear .6s both; }'), 'once, and only in the view that shows');
  assert.deepEqual([...tabs.matchAll(/\.view\.on \.tab\.hall > i:nth-child\((\d)\) \{ animation-delay: ([.\d]+)s; \}/g)].map(([, at, delay]) => [at, delay]), [['2', '.69'], ['3', '.78'], ['4', '.87']], 'letter after letter');
  assert.equal(/infinite|animation-iteration-count/.test(tabs), false, 'nothing here goes on by itself');
  assert.ok(rich.includes("[data-motion='rich'] .shell:not(.small) .view.on .tab.hall > i { animation-name: hall-again; animation-duration: 9s; animation-iteration-count: infinite; }"), 'not in the folded row');
});

test('how far the panel can be seen through is set from not at all to as far as its words can still be read', (t) => {
  const { root, store } = setup(t);
  const line = root.querySelectorAll('.line').find((node) => node.querySelector('.line-label')?.textContent === text.clear);
  const track = line.querySelector('.track');
  const press = (key) => track.listeners.get('keydown').forEach((heard) => heard({ key, preventDefault: () => {} }));
  assert.deepEqual(['aria-valuemin', 'aria-valuemax', 'aria-valuenow'].map((name) => track.getAttribute(name)), ['0', '10', '0']);
  press('ArrowLeft');
  assert.equal(store.get().settings.clear, 0);
  for (let at = 0; at < 14; at += 1) press('ArrowRight');
  assert.deepEqual([store.get().settings.clear, line.querySelector('.num').textContent], [10, '10%']);
  assert.equal(CLEAREST, Number(/^CLEAREST = (\d+)$/m.exec(readFileSync(new URL('../panel_prefs.py', import.meta.url), 'utf8'))[1]), 'the page and the program agree on how far');
});
