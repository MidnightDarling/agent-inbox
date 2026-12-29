// Taking over what the window hands the page. The window reads it from the apps' records, so
// nothing about it is taken on trust: what is not well-formed is left out or given a default.

import { RANGES, USUAL_RANGE } from '../model/inbox.js';
import { initialUi } from '../store.js';
import { workingOf } from '../model/way.js';
import { DEFAULT_LANGUAGE } from '../strings.js';

const MOTIONS = ['calm', 'rich'];
const DEFAULT_VOLUME = 55;

const text = (value) => (typeof value === 'string' ? value : '');
const list = (value) => (Array.isArray(value) ? value : []);
const record = (value) => (value !== null && typeof value === 'object' && !Array.isArray(value) ? value : {});
const isRecord = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
/** The entries of a record whose values pass `fits`. */
const only = (value, fits) => Object.fromEntries(Object.entries(record(value)).filter(([, entry]) => fits(entry)));

const COLOR = /^#[0-9a-f]{6}$/i;
// Only a picture carried inside its own address, of a kind that cannot hold a script.
const PICTURE = /^data:image\/(?:png|jpeg|webp);base64,[A-Za-z0-9+/]+=*$/;

/** An agent's face: its color and its picture, each one null unless it is plainly what it says it is. */
function face(raw) {
  if (!isRecord(raw)) return null;
  const color = typeof raw.color === 'string' && COLOR.test(raw.color) ? raw.color.toLowerCase() : null;
  const picture = typeof raw.picture === 'string' && PICTURE.test(raw.picture) ? raw.picture : null;
  return color || picture ? { color, picture } : null;
}

/** Which agent of a container app said a reply. Its face is found among `faces` by the name the reply gives. */
function agent(raw, faces) {
  if (!isRecord(raw) || typeof raw.name !== 'string') return null;
  const named = typeof raw.face === 'string' && Object.hasOwn(faces, raw.face) ? faces[raw.face] : null;
  return { name: raw.name, route: text(raw.route), inverse: raw.inverse === true, face: named };
}

/** The bot of Grok that said a reply, with its photo where it was given one. The photo is found among `faces`, as an agent's face is. */
function bot(raw, faces) {
  if (!isRecord(raw)) return null;
  const { face: name, ...rest } = raw;
  const photo = typeof name === 'string' && Object.hasOwn(faces, name) ? faces[name].picture : null;
  return photo ? { ...rest, photo } : rest;
}

/** The channel of Claude Duet a reply was said in, or the Project it tells of. */
function channel(raw) {
  if (!isRecord(raw)) return null;
  return { icon: text(raw.icon), color: text(raw.color), folder: text(raw.folder), project: raw.project === true };
}

/**
 * An app. One that stands under the name of another says under whose (`within`) and what it is called beside it (`label`),
 * and that other what they are called together (`family`). One whose records are not here is `missing`.
 */
function app(raw) {
  const { label, family, within } = raw;
  const shares = only({ label, family, within }, (name) => typeof name === 'string' && name !== '');
  return { id: raw.id, name: text(raw.name) || raw.id, ...shares, ...(raw.missing === true ? { missing: true } : {}) };
}

function reply(raw, faces) {
  if (!isRecord(raw) || typeof raw.id !== 'string' || typeof raw.app !== 'string' || !Number.isFinite(raw.at)) return null;
  return {
    id: raw.id,
    app: raw.app,
    // The conversation the reply belongs to, or null when it names none.
    thread: typeof raw.thread === 'string' && raw.thread !== '' ? raw.thread : null,
    at: raw.at,
    unread: raw.unread === true,
    title: text(raw.title),
    body: text(raw.body),
    full: typeof raw.full === 'string' ? raw.full : null,
    agent: agent(raw.agent, faces),
    bot: bot(raw.bot, faces),
    question: raw.question === true,
    // A question that still waits for the user, whether or not it was read.
    unanswered: raw.unanswered === true,
    channel: channel(raw.channel),
    // Word that something was said, where what it was is not on this computer.
    news: raw.news === true,
  };
}

/** How far the panel can be seen through at most, in percent: the same as in panel_prefs.py. */
export const CLEAREST = 10;

/** The settings the window gave, each one that makes no sense at its default. */
export function settings(raw) {
  const given = record(raw);
  const volume = Number.isInteger(given.volume) && given.volume >= 1 && given.volume <= 100 ? given.volume : DEFAULT_VOLUME;
  return {
    language: typeof given.language === 'string' ? given.language : DEFAULT_LANGUAGE,
    motion: MOTIONS.includes(given.motion) ? given.motion : MOTIONS[0],
    recent: Object.hasOwn(RANGES, given.recent) ? given.recent : USUAL_RANGE,
    // null means the window cannot do it yet, and the setup view leaves the line out.
    startup: typeof given.startup === 'boolean' ? given.startup : null,
    sync: typeof given.sync === 'boolean' ? given.sync : true,
    // What was read has its lines in the inbox until the user hides it.
    hideRead: given.hideRead === true,
    // Where that is hidden, a question without an answer stays all the same until the user wants it to go as well.
    keepAsked: given.keepAsked !== false,
    wake: typeof given.wake === 'boolean' ? given.wake : true,
    // The figure on the panel's top edge stands there until the user sends it away.
    perch: typeof given.perch === 'boolean' ? given.perch : true,
    // How far the panel can be seen through, in percent: not at all until the user wants it.
    clear: Number.isInteger(given.clear) && given.clear >= 0 && given.clear <= CLEAREST ? given.clear : 0,
    // Newer versions are looked for until the user switches it off.
    updates: typeof given.updates === 'boolean' ? given.updates : true,
    sound: typeof given.sound === 'boolean' ? given.sound : true,
    volume,
    tones: only(given.tones, (tone) => typeof tone === 'string'),
    hidden: only(given.hidden, (off) => typeof off === 'boolean'),
    // The window numbers the settings it hands over: of two sets, the one with the higher number is the later one.
    revision: Number.isInteger(given.revision) ? given.revision : 0,
  };
}

/**
 * Why the window left starting at login as it was, by a name the panel has words for, or null where it did as it was asked. `kept`
 * is its answer to a save, and false where it could not carry the save out at all.
 */
export function refusal(kept) {
  if (!kept) return 'failed';
  return typeof kept.refused === 'string' ? kept.refused : null;
}

const VERSION = /^\d{1,4}(?:\.\d{1,4}){2}$/;

/** The newer version that is out and whether the user skipped it, or null. */
export function newer(raw) {
  const { version, skipped } = record(raw);
  return typeof version === 'string' && VERSION.test(version) ? { version, skipped: skipped === true } : null;
}

/** The part of a snapshot that changes while the panel runs: the apps, their replies, who is at work, their usage, and a newer version. */
export function records(raw) {
  const given = record(raw);
  // The faces of the agents that spoke come once, beside the replies: a picture is too large to repeat with each one.
  const faces = Object.fromEntries(Object.entries(record(given.faces)).map(([name, raw]) => [name, face(raw)]).filter(([, found]) => found));
  return {
    apps: list(given.apps).filter((raw) => isRecord(raw) && typeof raw.id === 'string').map(app),
    replies: list(given.replies).map((raw) => reply(raw, faces)).filter(Boolean),
    working: workingOf(given.working),
    usage: only(given.usage, isRecord),
    usageAllowed: only(given.usageAllowed, (allowed) => allowed === true),
    update: newer(given.update),
  };
}

/** The whole state the panel starts from, made from the window's first snapshot. */
export function adopt(raw) {
  const given = record(raw);
  const taken = settings(given.settings);
  const live = records(given);
  const connected = live.apps.some((app) => taken.hidden[app.id] === false);
  return {
    ...live,
    // The way to the reply that is open, by the reply's id, once the window has told of it.
    ways: {},
    version: text(given.version) || '0',
    defaults: { tones: only(record(given.defaults).tones, (tone) => typeof tone === 'string') },
    // The sounds the window can play, or null when it did not say: the page then offers all it knows.
    sounds: Array.isArray(given.tones) ? given.tones.filter((tone) => typeof tone === 'string') : null,
    settings: taken,
    // With nothing connected the panel opens on setup, at the page where apps are connected.
    ui: { ...initialUi(), pinned: given.pinned !== false, view: connected ? 'inbox' : 'setup', tab: connected ? 'look' : 'apps' },
  };
}
