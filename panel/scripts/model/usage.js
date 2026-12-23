// What the usage view shows, worked out from the state. The weeks an app reports have the large
// figures of its card, a line for each; the other windows become pills. Nothing here touches the page.

import { ALL, shownApps } from './inbox.js';
import { hasLedger, ledger } from './ledger.js';
import { clock, countdown, span } from './time.js';

/** Width of a card's ruler, in px: the panel less the card's margins and padding. */
export const TRACK = 344;
/** One tick and the gap after it, in px. */
const STEP = 5;
/** How many ticks fit on the ruler. */
export const TICKS = Math.floor((TRACK + 3) / STEP);
/** Ticks left clear after the head, where the app's figure stands. */
const CLEAR = 5;
/** Height of the dot column for one day, in dots. */
const DOTS = 6;
/** Height of one of the smaller figures beside the large one, with the gap after it, in px. */
const PILL = 19;
/**
 * A recorded figure older than this, in seconds, is no longer shown as if it were live. A vendor
 * is asked every five minutes, so by then two of its answers are missing.
 */
const FRESH = 720;
/** For this long, in seconds, a figure says it was updated just now, and whoever comes to look is content with it. */
const JUST_NOW = 60;
/** From this length on, in seconds, a window is one that people plan by. */
const WEEK = 7 * 86400;
/** How many lines a card fills with shorter windows where it has fewer weeks. */
const LINES = 2;

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

/** A usage figure from outside, as a whole percentage between 0 and 100. */
export const percent = (used) => (Number.isFinite(used) ? clamp(Math.round(used), 0, 100) : 0);
const SPEND_KINDS = new Set(['spend_day', 'spend_week', 'spend_month', 'spend_limit']);
const shownPercent = (window) => (SPEND_KINDS.has(window.kind) && Number.isFinite(window.used) ? Math.max(0, Math.round(window.used)) : percent(window.used));

/** How much of a window's time has run, from 0 to 1, or null when its reset time is not known. */
export function elapsedShare(window, now) {
  if (!Number.isFinite(window.resetsAt) || !(window.span > 0)) return null;
  return clamp((window.span - (window.resetsAt - now)) / window.span, 0, 1);
}

/** Where the parts of the ruler go, in px from its left end. `marker` is null without a known reset time. */
export function ruler(used, share) {
  const head = Math.min(TICKS - CLEAR, Math.round((TICKS * used) / 100));
  return {
    fill: Math.max(0, head * STEP - 3),
    head: head * STEP,
    rest: (head + CLEAR) * STEP,
    marker: share === null ? null : Math.min(TICKS - 1, Math.round(TICKS * share)) * STEP + 1,
  };
}

/**
 * The window that will run out first at the rate it has been used so far, with the hours
 * left, or null when every window will last until it resets. Each window needs `used`,
 * `share` and `span`.
 */
export function pace(windows) {
  const running = windows
    .filter((window) => window.share !== null && window.share > 0 && window.used / 100 > window.share)
    .map((window) => {
      const hoursRun = (window.share * window.span) / 3600;
      return { window, hoursLeft: (100 - window.used) / (window.used / hoursRun) };
    })
    .sort((a, b) => a.hoursLeft - b.hoursLeft);
  return running[0] ?? null;
}

/**
 * Which card an app gets: `agents` for a container app, `quota` for an app allowed to show
 * its figures, `local` for one that has none to show but tells what it did on this computer
 * (that was read with its records, so it needs no further leave), `ask` for one that has
 * figures but is not allowed yet, or that may ask its vendor and has nothing to show for it
 * yet, null for none.
 */
export function kindOf(entry, allowed) {
  if (!entry) return null;
  if (Array.isArray(entry.agents)) return entry.agents.length ? 'agents' : null;
  const figures = Array.isArray(entry.windows) && entry.windows.length > 0;
  if (figures && allowed) return 'quota';
  if (hasLedger(entry)) return 'local';
  // An app whose vendor has to be asked offers the switch before there are any figures.
  // One that may ask keeps its place there until there is an answer.
  return entry.onRequest === true || (!allowed && (figures || entry.askable === true)) ? 'ask' : null;
}

/** When a window was last observed: a figure older than the rest of its card says so itself. */
const seenAt = (entry, window) => window.updatedAt ?? entry.updatedAt;

/** The apps on screen whose vendor is asked again when somebody comes to look: those that may ask, and have no figure or one that is more than a moment old. */
export function outdated(state, now) {
  const oldest = (entry) => Math.min(entry.updatedAt, ...(entry.windows ?? []).map((window) => seenAt(entry, window)));
  return shownApps(state).map((app) => app.id).filter((id) => state.usage[id]?.onRequest === true && !(now - oldest(state.usage[id]) < JUST_NOW));
}

/** Whether an app has something to show in the usage view without asking first. */
export function hasUsage(state, id) {
  const kind = kindOf(state.usage[id], state.usageAllowed[id] === true);
  return kind !== null && kind !== 'ask';
}

/** The state once an app's switch was pressed: its vendor may be asked, and its card, where it has one, says so from now on. */
export function withLeave(state, id) {
  const entry = state.usage[id];
  return {
    ...state,
    usageAllowed: { ...state.usageAllowed, [id]: true },
    usage: entry ? { ...state.usage, [id]: { ...entry, askable: false, onRequest: true } } : state.usage,
  };
}

const DATE = /^\d{4}-\d{2}-\d{2}$/;

/**
 * The tokens of the last days, today last: a column of dots for each day, as high as it stands beside the busiest one,
 * and the sum. Null where the app keeps no such record, or nothing was used.
 */
function days(given, words, language) {
  const known = (Array.isArray(given) ? given : []).filter((day) => DATE.test(day?.date) && Number.isFinite(day.tokens) && day.tokens >= 0);
  const most = Math.max(0, ...known.map((day) => day.tokens));
  if (!most) return null;
  const short = new Intl.NumberFormat(language, { notation: 'compact', maximumFractionDigits: 1 });
  const sum = known.reduce((all, day) => all + day.tokens, 0);
  const columns = known.map(({ date, tokens }, at) => ({
    // Noon, so that the day is the same one in every time zone.
    label: words.dayNames[(new Date(`${date}T12:00:00`).getDay() + 6) % 7],
    dots: tokens ? Math.max(1, Math.round((DOTS * tokens) / most)) : 0,
    amount: words.tokens(short.format(tokens)),
    today: at === known.length - 1,
  }));
  return {
    columns,
    sum,
    total: short.format(sum),
    aria: `${words.lastDays}: ${columns.map((day) => `${day.label} ${day.amount}`).join(', ')}`,
  };
}

/** How long ago a figure was observed, in words. */
function updated(at, now, words) {
  if (!Number.isFinite(at)) return '';
  const age = now - at;
  return age < JUST_NOW ? words.updatedNow : words.updatedAgo(span(age / 3600, words));
}

/** The one warning a card may carry, and its window: one that exceeded its cap, is used up, or will run out before it resets. */
function warning(windows, words) {
  const over = windows.find((window) => window.used > 100);
  if (over) return { window: over, chip: words.exceeded(over.label) };
  const spent = windows.find((window) => window.used >= 100);
  if (spent) return { window: spent, chip: words.usedUp(spent.label) };
  const soonest = pace(windows);
  return soonest ? { window: soonest.window, chip: words.runsOut(soonest.window.label, span(soonest.hoursLeft, words)) } : { window: null, chip: '' };
}

/** What a window counts for beside the others: by its length, but no more than a week does. One of unknown length comes last. */
const weight = (window) => (window.span > 0 ? Math.min(window.span, WEEK) : 0);

/**
 * The windows that get a large figure, and those that stay small. Every week, or longer window, is large, for people plan
 * by it; where there are fewer than two, the longest of the shorter ones joins it. What Antigravity has for Claude's models is small.
 */
function sorted(windows) {
  const ordered = [...windows].sort((a, b) => weight(b) - weight(a));
  const own = ordered.filter((window) => window.group !== 'third_party' && weight(window) > 0);
  const weeks = own.filter((window) => weight(window) === WEEK);
  const large = own.slice(0, Math.max(weeks.length, LINES));
  if (!large.length) large.push(ordered[0]);
  return { large, small: ordered.filter((window) => !large.includes(window)) };
}

/** What a window is called: its own label, the name of its kind, or failing both its length. */
function nameOf(window, words) {
  if (typeof window.label === 'string' && window.label) return window.label;
  const length = Object.hasOwn(words.windows, window.kind) ? words.windows[window.kind]
    : window.span > 0 ? span(window.span / 3600, words) : String(window.kind);
  // An app with more than one allowance says which one a window belongs to.
  if (window.group === 'third_party') return words.ofGroup('Claude', length);
  return typeof window.group === 'string' && window.group ? words.ofGroup(window.group, length) : length;
}

const isOld = (at, now) => Number.isFinite(at) && now - at > FRESH;

/**
 * The quiet words above a large figure: when its window resets, or, for a figure that
 * is not live (it has no reset time, or was recorded a while ago), how old it is.
 */
function note(window, now, words) {
  return !Number.isFinite(window.resetsAt) || isOld(window.at, now) ? updated(window.at, now, words) : countdown(window.resetsAt - now, words);
}

/** Everything a quota card shows, ready to draw. */
export function quota(entry, now, words, language) {
  const { large, small } = sorted(entry.windows.map((window) => ({
    ...window,
    used: shownPercent(window),
    fill: percent(window.used),
    label: nameOf(window, words),
    share: elapsedShare(window, now),
    at: seenAt(entry, window),
  })));
  const windows = [...large, ...small];
  const warned = warning(windows, words);
  const withAge = (window) => `${window.label} · ${updated(window.at, now, words)}`;
  const line = (window) => {
    // The warning stands with the window it is about, and with the first where that one has no line of its own.
    const chip = warned.window === window || (window === large[0] && small.includes(warned.window)) ? warned.chip : '';
    return {
      percent: window.used,
      figure: String(window.used),
      unit: '%',
      // A warning stands where an old figure would say how old it is, so then the window's name says it.
      label: chip && isOld(window.at, now) ? withAge(window) : window.label,
      chip,
      reset: note(window, now, words),
      ruler: ruler(window.fill, window.share),
      barLabel: words.used(window.label, window.used),
    };
  };
  const [first, ...more] = large.map(line);
  return {
    ...first,
    more,
    // What is as old as the whole card needs no word of its own.
    others: small.map((window) => ({ ...window, label: window.updatedAt && isOld(window.at, now) ? withAge(window) : window.label }))
      .map(({ label, used, fill }) => ({ label, percent: used, fill, aria: words.used(label, used) })),
    pills: small.length * PILL + 2,
    days: days(entry.days, words, language),
    ledger: hasLedger(entry) ? ledger(entry.ledger, words, language) : null,
    resets: windows.map((window) => ({
      label: window.label,
      clock: Number.isFinite(window.resetsAt) ? clock(window.resetsAt, now, language) : '—',
      degrees: window.share === null ? 0 : Math.round(360 * window.share),
    })),
    onRequest: entry.onRequest === true,
    canAsk: entry.askable === true && entry.onRequest !== true,
    signedOut: entry.signedOut === true,
    tooOld: entry.tooOld === true,
    updated: updated(entry.updatedAt, now, words),
  };
}

/** A number of tokens in two pieces, as a card's large figure has them: the digits, and the unit they are counted in. */
function inPieces(tokens, language) {
  const pieces = new Intl.NumberFormat(language, { notation: 'compact', maximumFractionDigits: 1 }).formatToParts(tokens);
  const text = (wanted) => pieces.filter((piece) => (piece.type === 'compact') === wanted).map((piece) => piece.value).join('').trim();
  return { figure: text(false), unit: text(true) };
}

/**
 * Everything the card of an app without an allowance shows: the tokens of the last days, who took them and how much
 * came from a cache. All of that stands on its face, so its ledger has the models left to tell.
 */
export function local(entry, words, language) {
  const told = ledger(entry.ledger, words, language);
  const week = days(entry.days, words, language) ?? { columns: [], sum: 0, aria: words.lastDays };
  const beside = [...told.kinds, { label: words.cacheHits, percent: told.hits }]
    .map(({ label, percent: of }) => ({ label, percent: of, fill: of, aria: `${label} ${of}%` }));
  return {
    ...inPieces(week.sum, language),
    label: words.lastDaysTokens,
    chip: '',
    reset: words.ledger,
    barLabel: week.aria,
    others: beside,
    pills: beside.length * PILL + 2,
    days: week,
    ledger: { ...told, title: words.models, kinds: [] },
    canAsk: entry.askable === true && entry.onRequest !== true,
    signedOut: entry.signedOut === true,
    tooOld: entry.tooOld === true,
    // Its vendor may be asked, and has not told of an allowance yet.
    waits: entry.onRequest === true,
  };
}

/** One card per shown app that has one. With every app on screen, apps that would have to ask first are left out. */
export function cards(state, now, words) {
  const { app: chosen, openUsage } = state.ui;
  return shownApps(state)
    .map((app) => {
      const entry = state.usage[app.id];
      const kind = kindOf(entry, state.usageAllowed[app.id] === true);
      const single = chosen === app.id;
      const base = { app, kind, shown: chosen === ALL ? kind !== 'ask' : single };
      if (kind === 'ask') return { ...base, waits: entry.onRequest === true, signedOut: entry.signedOut === true, tooOld: entry.tooOld === true };
      if (kind === 'agents') return { ...base, agents: entry.agents };
      if (kind !== 'quota' && kind !== 'local') return base;
      const open = single || (chosen === ALL && openUsage === app.id);
      const { language } = state.settings;
      return { ...base, hero: single, open, ...(kind === 'quota' ? quota(entry, now, words, language) : local(entry, words, language)) };
    })
    .filter((card) => card.kind !== null);
}
