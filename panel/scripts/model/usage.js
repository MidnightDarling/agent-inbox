// What the usage view shows, worked out from the state. A card's figures come from the first
// window an app reports; the other windows become pills. Nothing here touches the page.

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
 * figures but is not allowed yet, null for none.
 */
export function kindOf(entry, allowed) {
  if (!entry) return null;
  if (Array.isArray(entry.agents)) return entry.agents.length ? 'agents' : null;
  const figures = Array.isArray(entry.windows) && entry.windows.length > 0;
  if (figures && allowed) return 'quota';
  if (hasLedger(entry)) return 'local';
  // An app whose vendor has to be asked offers the switch before there are any figures.
  return !allowed && (figures || entry.askable === true) ? 'ask' : null;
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

function updated(entry, now, words) {
  if (!Number.isFinite(entry.updatedAt)) return '';
  const age = now - entry.updatedAt;
  return age < 60 ? words.updatedNow : words.updatedAgo(span(age / 3600, words));
}

/** The one warning a card may carry: a window that exceeded its cap, is used up, or will run out before it resets. */
function warning(windows, words) {
  const over = windows.find((window) => window.used > 100);
  if (over) return words.exceeded(over.label);
  const spent = windows.find((window) => window.used >= 100);
  if (spent) return words.usedUp(spent.label);
  const soonest = pace(windows);
  return soonest ? words.runsOut(soonest.window.label, span(soonest.hoursLeft, words)) : '';
}

/** What a window is called: its own label, the name of its kind, or failing both its length. */
function nameOf(window, words) {
  if (typeof window.label === 'string' && window.label) return window.label;
  const length = Object.hasOwn(words.windows, window.kind) ? words.windows[window.kind]
    : window.span > 0 ? span(window.span / 3600, words) : String(window.kind);
  // An app with more than one allowance says which one a window belongs to.
  if (window.group === 'third_party') return words.thirdParty(length);
  return typeof window.group === 'string' && window.group ? `${window.group} ${length}` : length;
}

const isOld = (entry, now) => Number.isFinite(entry.updatedAt) && now - entry.updatedAt > FRESH;

/**
 * The quiet line at the top of a card: when the first window resets, or, for a figure that
 * is not live (it has no reset time, or was recorded a while ago), how old it is.
 */
function note(entry, first, now, words) {
  return !Number.isFinite(first.resetsAt) || isOld(entry, now) ? updated(entry, now, words) : countdown(first.resetsAt - now, words);
}

/** Everything a quota card shows, ready to draw. */
export function quota(entry, now, words, language) {
  const windows = entry.windows.map((window) => ({
    ...window,
    used: shownPercent(window),
    fill: percent(window.used),
    label: nameOf(window, words),
    share: elapsedShare(window, now),
  }));
  const [first, ...others] = windows;
  const chip = warning(windows, words);
  return {
    percent: first.used,
    figure: String(first.used),
    unit: '%',
    // A warning stands where an old figure would say how old it is, so then the window's name says it.
    label: chip && isOld(entry, now) ? `${first.label} · ${updated(entry, now, words)}` : first.label,
    chip,
    reset: note(entry, first, now, words),
    ruler: ruler(first.fill, first.share),
    barLabel: words.used(first.label, first.used),
    others: others.map((window) => ({ label: window.label, percent: window.used, fill: window.fill, aria: words.used(window.label, window.used) })),
    pills: others.length * PILL + 2,
    days: days(entry.days, words, language),
    ledger: hasLedger(entry) ? ledger(entry.ledger, words, language) : null,
    resets: windows.map((window) => ({
      label: window.label,
      clock: Number.isFinite(window.resetsAt) ? clock(window.resetsAt, now, language) : '—',
      degrees: window.share === null ? 0 : Math.round(360 * window.share),
    })),
    onRequest: entry.onRequest === true,
    canAsk: entry.askable === true && entry.onRequest !== true,
    updated: updated(entry, now, words),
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
      if (kind === 'agents') return { ...base, agents: entry.agents };
      if (kind !== 'quota' && kind !== 'local') return base;
      const open = single || (chosen === ALL && openUsage === app.id);
      const { language } = state.settings;
      return { ...base, hero: single, open, ...(kind === 'quota' ? quota(entry, now, words, language) : local(entry, words, language)) };
    })
    .filter((card) => card.kind !== null);
}
