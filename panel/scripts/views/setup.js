// The setup view, the panel's third view: language, motion, start-up, sounds, which apps are
// shown and what each one plays, and at the very bottom the way out of the program.

import { arrange, el, flag, mark, picture, say } from '../dom.js';
import { flatMark } from '../figures.js';
import { host } from '../host.js';
import { RANGES, setHidden } from '../model/inbox.js';
import { tonesChanged } from '../model/tones.js';
import { withSettings, withUi } from '../store.js';
import { LANGUAGES } from '../strings.js';
import { explained, level, segment, toggle } from './controls.js';
import { foot } from './foot.js';
import { scrollBody } from './inbox.js';
import { toneSelect } from './tone-select.js';

const CHECK = '<svg aria-hidden="true" width="12" height="12" viewBox="0 0 14 14"><path d="M3 7.4l2.7 2.7L11 4.6" fill="none" stroke="#0b0b0b" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const MOTIONS = ['calm', 'rich'];
const LANGUAGE_NAMES = Object.fromEntries(LANGUAGES.map((language) => [language.code, language.name]));

const line = (...children) => el('div', { class: 'well line' }, ...children);
const section = (head, ...lines) => el('div', { class: 'sect' }, head, ...lines);
const set = (store, fields) => store.set((state) => withSettings(state, fields));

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

function general(store) {
  const cap = el('p', { class: 'cap sect-head' });
  const languageLabel = el('span', { class: 'line-label' });
  const language = segment(LANGUAGES.map((entry) => entry.code), (code) => set(store, { language: code }));
  const motionLabel = explained();
  const motion = segment(MOTIONS, (value) => set(store, { motion: value }));
  const recentLabel = explained();
  const recent = segment(Object.keys(RANGES), (value) => set(store, { recent: value }));
  // Five short words: each needs less room than the two or three of the lines above.
  recent.node.classList.add('many');
  const switches = ['startup', 'sync', 'updates', 'wake', 'perch'].map((name) => {
    const label = explained();
    const control = toggle(() => store.set((state) => withSettings(state, { [name]: !state.settings[name] })));
    return { name, label, control, node: line(label.node, control.node) };
  });
  const refusal = startupRefusal(switches.find(({ name }) => name === 'startup').node);
  const hallLabel = explained();
  const hall = el('button', { type: 'button', class: 'tl', on: { click: () => host.hall() } });
  const node = section(cap, line(languageLabel, language.node), line(motionLabel.node, motion.node), line(recentLabel.node, recent.node), ...switches.map((entry) => entry.node), line(hallLabel.node, hall));
  const update = (state, text) => {
    const { settings } = state;
    say(cap, text.general);
    say(languageLabel, text.language);
    language.update(settings.language, LANGUAGE_NAMES, text.language);
    motionLabel.update(text.motion, text.motionTip);
    motion.update(settings.motion, text.motions, text.motion);
    recentLabel.update(text.recent, text.recentTip);
    recent.update(settings.recent, text.ranges, text.recent);
    hallLabel.update(text.hall, text.hallTip);
    say(hall, text.hallGo);
    switches.forEach(({ name, label, control, node: row }) => {
      // null means the window cannot do this yet, so the line is left out.
      row.hidden = settings[name] === null;
      label.update(text[name], text[`${name}Tip`]);
      control.update(settings[name] === true, text[name]);
    });
    refusal(state, text);
  };
  return { node, update };
}

function sounds(store) {
  const cap = el('p', { class: 'cap sect-head' });
  const label = el('span', { class: 'line-label clip' });
  const volume = level((value) => set(store, { volume: value }));
  const figure = el('span', { class: 'num vol' });
  const sound = toggle(() => store.set((state) => withSettings(state, { sound: !state.settings.sound })));
  const node = section(cap, line(label, volume.node, figure, sound.node));
  const update = ({ settings }, text) => {
    say(cap, text.sounds);
    say(label, text.replySound);
    volume.update(settings.volume, settings.sound, text.volume);
    say(figure, `${settings.volume}%`);
    figure.classList.toggle('muted', !settings.sound);
    sound.update(settings.sound, text.replySound);
  };
  return { node, update };
}

function appLine(app, row, store) {
  const check = el('button', { type: 'button', class: 'ck', role: 'checkbox', on: {
    click: () => store.set((state) => setHidden(state, app.id, !state.settings.hidden[app.id])),
  } }, picture(CHECK));
  const tip = el('span', { class: 'tt' });
  const badge = el('span', { class: 'app-mark' }, flatMark(app.id));
  // The first app's list opens downward; the others open upward, into the lines above them.
  const tone = toneSelect(app, row > 0, store);
  const node = line(el('span', { class: 'app-id' }, el('span', { class: 'tip' }, check, tip), badge), tone.node);
  const update = (state, text) => {
    const shown = !state.settings.hidden[app.id];
    check.classList.toggle('on', shown);
    flag(check, 'aria-checked', shown);
    mark(check, 'aria-label', text.showApp(app.name));
    say(tip, text.showAppTip);
    badge.classList.toggle('muted', !shown);
    node.classList.toggle('live', state.ui.openTone === app.id);
    tone.update(state, text, shown && state.settings.sound);
  };
  return { node, update };
}

function apps(store) {
  const cap = el('p', { class: 'cap' });
  const restore = el('button', { type: 'button', class: 'tl', on: { click: () => set(store, { tones: {} }) } });
  const node = section(el('div', { class: 'sect-head' }, cap, restore));
  let lines = new Map();
  let current = null;
  let words = null;
  // The list of apps can arrive after the view was made, when the first look at the records failed.
  const make = (app) => {
    const line = appLine(app, current.apps.indexOf(app), store);
    return { node: line.node, update: () => line.update(current, words) };
  };
  const update = (state, text) => {
    const changed = tonesChanged(state);
    [current, words] = [state, text];
    say(cap, text.apps);
    say(restore, text.resetSounds);
    restore.classList.toggle('gone', !changed);
    restore.disabled = !changed;
    lines = arrange(node, lines, state.apps, (app) => app.id, make, 1);
  };
  return { node, update };
}

/** Bring the setup view to life. Returns the function that redraws it for a state. */
export function mountSetup(root, store) {
  const { content } = scrollBody(root);
  const parts = [general(store), sounds(store), apps(store), foot(store)];
  content.className = 'sbody';
  content.append(...parts.map((part) => part.node));
  // A press anywhere else, or Escape, shuts an open list of sounds.
  const shut = () => store.set((state) => (state.ui.openTone ? withUi(state, { openTone: null }) : state));
  document.addEventListener('click', shut);
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') shut(); });
  return (state, text) => parts.forEach((part) => part.update(state, text));
}
