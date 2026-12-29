// The setup view, the panel's third view. Its settings lie on five pages, one for each tab on the line under the header:
// how the panel looks, what comes into the inbox, the way into the hall, the apps and what each one plays, and what the
// system does for the panel. At the very bottom, on every page, is the way out of the program.

import { leadsTo, plainToPointer } from '../arrows.js';
import { arrange, el, flag, mark, picture, say } from '../dom.js';
import { flatMark } from '../figures.js';
import { CLEAREST } from '../data/adopt.js';
import { RANGES, setHidden } from '../model/inbox.js';
import { tonesChanged } from '../model/tones.js';
import { withSettings, withUi } from '../store.js';
import { LANGUAGES } from '../strings.js';
import { explained, level, segment, toggle } from './controls.js';
import { door } from './door.js';
import { familyLine } from './family-line.js';
import { foot } from './foot.js';
import { scrollBody } from './inbox.js';
import { toneSelect } from './tone-select.js';
import { unsaved } from './unsaved.js';

const CHECK = '<svg aria-hidden="true" width="12" height="12" viewBox="0 0 14 14"><path d="M3 7.4l2.7 2.7L11 4.6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const MOTIONS = ['calm', 'rich'];
const LANGUAGE_NAMES = Object.fromEntries(LANGUAGES.map((language) => [language.code, language.name]));
/** The pages of setup in the order of their tabs. The way into the hall stands in the middle. */
export const TABS = ['look', 'inbox', 'hall', 'apps', 'system'];
/** The page that shows for a state: the one its tab names, or the first. */
export const tabOf = (state) => (TABS.includes(state.ui.tab) ? state.ui.tab : TABS[0]);
/** The word on the middle tab, spelled the same in every language. */
const HALL = 'HALL';
/** Which of the panel's words names each of the others. */
const TAB_WORDS = { look: 'tabLook', inbox: 'tabInbox', apps: 'tabApps', system: 'tabSystem' };

const line = (...children) => el('div', { class: 'line' }, ...children);
/** One page of setup: the lines of one tab. */
const page = (name, ...lines) => el('div', { class: 'page sect', role: 'tabpanel', id: `page-${name}`, 'aria-labelledby': `tab-${name}` }, ...lines);
const set = (store, fields) => store.set((state) => withSettings(state, fields));
/** The keys among the tabs, as on the app bar. */
const WAYS = { back: ['ArrowLeft'], on: ['ArrowRight'], round: true };

/**
 * The tabs: four names and, in the middle, HALL in the letters of the panel's name, each letter an element of its own so
 * that the word can flicker through (styles/setup-tabs.css). The tab that shows is the only one Tab stops at; the arrow
 * keys go to its neighbours and show them, Home and End to the first and the last. A reader of the screen is told the
 * row by the name of the view, which the header spells the same in every language.
 */
function tabBar(store) {
  const keys = TABS.map((name) => {
    const key = el('button', { type: 'button', class: name === 'hall' ? 'tab hall' : 'tab', role: 'tab', id: `tab-${name}`, 'aria-controls': `page-${name}`, on: {
      click: () => store.set((state) => withUi(state, { tab: name })),
    } });
    if (name === 'hall') key.append(...[...HALL].map((letter) => el('i', { text: letter })));
    plainToPointer(key);
    return key;
  });
  const node = el('div', { class: 'tabs', role: 'tablist', 'aria-label': 'SETUP' }, ...keys);
  node.addEventListener('keydown', (event) => {
    const at = keys.indexOf(event.target);
    const to = at < 0 ? null : leadsTo(event, at, keys.length, WAYS);
    if (to === null) return;
    event.preventDefault();
    const next = keys[to];
    next.focus();
    next.click();
  });
  const update = (tab, text) => keys.forEach((key, index) => {
    const [name, on] = [TABS[index], TABS[index] === tab];
    key.classList.toggle('on', on);
    flag(key, 'aria-selected', on);
    mark(key, 'tabindex', on ? '0' : '-1');
    // A reader of the screen is told the word that is seen, then what it is the name of; in English the two are one.
    if (name === 'hall') mark(key, 'aria-label', text.hall.toUpperCase() === HALL ? text.hall : `${HALL}, ${text.hall}`);
    else say(key, text[TAB_WORDS[name]]);
  });
  return { node, update };
}

/** A line with a switch for the setting `name`. Where the window has no use for the setting yet (null), the line is left out. */
function onOff(store, name) {
  const label = explained();
  const control = toggle(() => store.set((state) => withSettings(state, { [name]: !state.settings[name] })));
  const node = line(label.node, control.node);
  const update = ({ settings }, text) => {
    node.hidden = settings[name] === null;
    label.update(text[name], text[`${name}Tip`]);
    control.update(settings[name] === true, text[name]);
  };
  return { node, update };
}

/**
 * Why the system did not switch starting at login, said under its line until the switch changes or the setup view is left.
 * A reader of the screen hears it from beside the line.
 */
function startupRefusal(row) {
  const words = el('p', { class: 'why', 'aria-hidden': 'true' });
  const fold = el('div', { class: 'fold-y shut' }, el('div', {}, words));
  const heard = el('span', { class: 'heard', role: 'status' });
  row.classList.add('told');
  row.append(fold, heard);
  let shown = null;
  let over = null;
  return ({ settings, ui: { view, refused } }, { startupRefused: reasons }) => {
    const fits = view === 'setup' && refused?.stays === settings.startup;
    if (refused === shown && !fits) over = refused;
    const stands = fits && refused !== over;
    if (stands) shown = refused;
    const said = stands ? reasons[Object.hasOwn(reasons, refused.why) ? refused.why : 'failed'] : '';
    fold.classList.toggle('shut', !said);
    // On their way out of sight the words stay as they are.
    if (said) say(words, said);
    say(heard, said);
  };
}

/** How the panel looks: its language, how much it moves, how far it can be seen through. */
function look(store) {
  const languageLabel = el('span', { class: 'line-label' });
  const language = segment(LANGUAGES.map((entry) => entry.code), (code) => set(store, { language: code }));
  // Four names: each has a little less room than the two or three words of other lines.
  language.node.classList.add('names');
  const motionLabel = el('span', { class: 'line-label' });
  const motion = segment(MOTIONS, (value) => set(store, { motion: value }));
  const clearLabel = el('span', { class: 'line-label' });
  const clear = level((value) => set(store, { clear: value }), [0, CLEAREST]);
  const clearFigure = el('span', { class: 'num vol' });
  const node = page('look', line(languageLabel, language.node), line(motionLabel, motion.node), line(clearLabel, clear.node, clearFigure));
  const update = ({ settings }, text) => {
    say(languageLabel, text.language);
    language.update(settings.language, LANGUAGE_NAMES, text.language);
    say(motionLabel, text.motion);
    motion.update(settings.motion, text.motions, text.motion);
    say(clearLabel, text.clear);
    clear.update(settings.clear, true, text.clear);
    say(clearFigure, `${settings.clear}%`);
  };
  return { node, update };
}

/** What comes into the inbox: how far back it goes, what counts as read and whether that is hidden, and the sound of a new reply. */
function inbox(store) {
  const recentLabel = el('span', { class: 'line-label' });
  const recent = segment(Object.keys(RANGES), (value) => set(store, { recent: value }));
  // Five short words: each needs less room than the two or three of the other choices.
  recent.node.classList.add('many');
  const [sync, hideRead, keepAsked] = [onOff(store, 'sync'), onOff(store, 'hideRead'), onOff(store, 'keepAsked')];
  const soundLabel = el('span', { class: 'line-label clip' });
  const volume = level((value) => set(store, { volume: value }));
  const figure = el('span', { class: 'num vol' });
  const sound = toggle(() => store.set((state) => withSettings(state, { sound: !state.settings.sound })));
  const node = page('inbox', line(recentLabel, recent.node), sync.node, hideRead.node, keepAsked.node, line(soundLabel, volume.node, figure, sound.node));
  const update = (state, text) => {
    const { settings } = state;
    say(recentLabel, text.recent);
    recent.update(settings.recent, text.ranges, text.recent);
    sync.update(state, text);
    hideRead.update(state, text);
    keepAsked.update(state, text);
    // It says something only where what was read is hidden.
    keepAsked.node.hidden = !settings.hideRead;
    say(soundLabel, text.replySound);
    volume.update(settings.volume, settings.sound, text.volume);
    say(figure, `${settings.volume}%`);
    figure.classList.toggle('muted', !settings.sound);
    sound.update(settings.sound, text.replySound);
  };
  return { node, update };
}

/** The way into the hall, and what else belongs to it: the piece that wakes at the start, and the figure that leads there. */
function hall(store) {
  const way = door();
  const [wake, perch] = [onOff(store, 'wake'), onOff(store, 'perch')];
  const node = page('hall', way.node, wake.node, perch.node);
  let seen = false;
  const update = (state, text) => {
    way.update(text);
    wake.update(state, text);
    perch.update(state, text);
    // The piece plays when its page comes into sight, by its tab or with the setup view.
    const shows = state.ui.view === 'setup' && tabOf(state) === 'hall';
    if (shows && !seen) way.play();
    seen = shows;
  };
  return { node, update };
}

/** What the system does for the panel: starting it at login, and looking for a newer version. */
function system(store) {
  const [startup, updates] = [onOff(store, 'startup'), onOff(store, 'updates')];
  const refusal = startupRefusal(startup.node);
  const node = page('system', startup.node, updates.node);
  const update = (state, text) => {
    startup.update(state, text);
    updates.update(state, text);
    refusal(state, text);
  };
  return { node, update };
}

function appLine(app, store) {
  const check = el('button', { type: 'button', class: 'ck', role: 'checkbox', on: {
    click: () => store.set((state) => setHidden(state, app.id, !state.settings.hidden[app.id])),
  } }, picture(CHECK));
  const badge = el('span', { class: 'app-mark' }, flatMark(app.id));
  const tone = toneSelect(app, store);
  const node = line(el('span', { class: 'app-id' }, check, badge), tone.node);
  const update = (state, text) => {
    const shown = !state.settings.hidden[app.id];
    check.classList.toggle('on', shown);
    flag(check, 'aria-checked', shown);
    mark(check, 'aria-label', text.showApp(app.name));
    badge.classList.toggle('muted', !shown);
    node.classList.toggle('live', state.ui.openTone === app.id);
    tone.update(state, text, shown && state.settings.sound);
  };
  return { node, update };
}

/** The apps that have a line of their own: those that stand under the name of no other. */
const named = (state) => state.apps.filter((app) => !app.within);
const isShared = (state, app) => state.apps.some((one) => one.within === app.id);

function apps(store) {
  const restore = el('button', { type: 'button', class: 'tl', on: { click: () => set(store, { tones: {} }) } });
  const list = el('div', { class: 'sect' });
  const node = page('apps', list, el('div', { class: 'sect-foot' }, restore));
  let lines = new Map();
  let current = null;
  let words = null;
  // The list of apps can arrive after the view was made, when the first look at the records failed.
  const make = (app) => {
    const line = isShared(current, app) ? familyLine(app, CHECK, store) : appLine(app, store);
    return { node: line.node, update: () => line.update(current, words) };
  };
  const update = (state, text) => {
    const changed = tonesChanged(state);
    [current, words] = [state, text];
    say(restore, text.resetSounds);
    restore.classList.toggle('gone', !changed);
    restore.disabled = !changed;
    // A line is made anew when another app comes to stand under its name, or leaves it.
    lines = arrange(list, lines, named(state), (app) => `${app.id}${isShared(state, app) ? '+' : ''}`, make);
  };
  return { node, update };
}

/** Bring the setup view to life. Returns the function that redraws it for a state. */
export function mountSetup(root, store) {
  const { content } = scrollBody(root);
  const bar = tabBar(store);
  const pages = { look: look(store), inbox: inbox(store), hall: hall(store), apps: apps(store), system: system(store) };
  const parts = [...TABS.map((name) => pages[name]), foot(store), unsaved()];
  content.className = 'sbody';
  content.append(bar.node, ...parts.map((part) => part.node));
  // A press anywhere else, or Escape, shuts an open list of sounds.
  const shut = () => store.set((state) => (state.ui.openTone ? withUi(state, { openTone: null }) : state));
  document.addEventListener('click', shut);
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') shut(); });
  return (state, text) => {
    const tab = tabOf(state);
    bar.update(tab, text);
    for (const name of TABS) pages[name].node.hidden = name !== tab;
    parts.forEach((part) => part.update(state, text));
  };
}
