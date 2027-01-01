// What the reply list and the app bar show, worked out from the state. Nothing here touches
// the page, and no state is changed in place.

import { isLive, lineOf } from './way.js';

/** The app bar's first tab: every app at once. */
export const ALL = 'all';
/** How many conversations each app shows while every app is on screen, besides those at work. */
export const PEEK = 2;
/** How many of a conversation's newest replies a chosen app shows, read or not. */
export const SAID = 3;
const DAY = 86400;
/** With every app on screen only conversations that spoke this lately are shown, in seconds. */
const LATELY = DAY;
/** How far back a chosen app's conversations go: the choices the setup view offers, in days. */
export const RANGES = { '1d': 1, '3d': 3, '7d': 7, '30d': 30, all: Infinity };
/** The range until the user picks another. */
export const USUAL_RANGE = '7d';

/** The apps that share a tab and that the user has not unticked in the setup view: the tab's own and those `within` it. */
export const sharing = (state, id) => state.apps.filter((app) => (app.within ?? app.id) === id && !state.settings.hidden[app.id]);

/**
 * The apps that have a tab, in their fixed order: those of which the user has not unticked everyone who shares it. A tab
 * that anyone but its own app is in goes by the name of the family.
 */
export const shownApps = (state) => state.apps
  .filter((app) => !app.within && sharing(state, app.id).length > 0)
  .map((app) => (app.family && sharing(state, app.id).some((one) => one !== app) ? { ...app, name: app.family } : app));

const newestFirst = (a, b) => b.at - a.at;

/**
 * Replies as conversations: the one that spoke last comes first, and inside one the newest
 * reply. A reply that names no conversation is one of its own.
 */
function conversations(replies) {
  const talks = new Map();
  for (const reply of [...replies].sort(newestFirst)) {
    const key = reply.thread || reply;
    talks.set(key, [...(talks.get(key) ?? []), reply]);
  }
  return [...talks.values()];
}

/**
 * The replies of a conversation that get a line: its newest `least`, every one that `calls` for the user (so
 * what the app bar counts can be found), the open one (so that reading it does not take it away), and what is under way.
 */
const spoken = (talk, least, calls, openReply) => talk.filter((reply, at) => at < least || calls(reply) || reply.live || reply.id === openReply);

/**
 * The rows of one conversation: its title line (`kind: 'head'`), which says who is speaking and
 * names the conversation after its newest reply, and under it one line for each reply shown.
 */
function talkRows(talk, least, calls, openReply, appName, ways) {
  const [newest] = talk;
  const said = spoken(talk, least, calls, openReply).map((reply) => {
    const open = reply.id === openReply;
    return { ...reply, kind: 'reply', open, lit: reply.unread || open || reply.live === true, appName, way: reply.way ?? ways[reply.id] ?? null };
  });
  // A model belongs to one turn. Opening an older answer must never relabel the live one.
  const build = newest.app === 'build' ? (said.find((row) => row.live) ?? said.find((row) => row.id === newest.id))?.way : null;
  const head = {
    kind: 'head',
    // A conversation and a reply that names none are told apart, so one cannot take the other's line.
    id: newest.thread ? `head:t:${newest.thread}` : `head:r:${newest.id}`,
    app: newest.app,
    appName,
    thread: newest.thread,
    newest: newest.id,
    at: newest.at,
    live: newest.live === true,
    // Whether the row of the one at work is open.
    watched: said.some((reply) => reply.live && reply.open),
    title: newest.title,
    question: newest.question,
    agent: newest.agent,
    bot: newest.bot,
    channel: newest.channel,
    badge: build?.badge ?? null,
    badgeName: build?.badge ? build.model : '',
    lit: said.some((reply) => reply.lit),
  };
  return [head, ...said];
}

/** The talks that are shown of an app's `talks` while every app is on screen: the last one of each app that shares its tab, and then the newest. */
function few(talks) {
  const firsts = talks.filter(([newest], at) => talks.findIndex(([other]) => other.app === newest.app) === at);
  const picked = new Set([...new Set([...firsts, ...talks])].slice(0, PEEK));
  return (talk) => picked.has(talk);
}

/**
 * The groups from the top. An app with a new reply comes first, then those at work, and of these the one that has been at it the
 * longest; then the others. Else the app that spoke last is first. `since` says when the oldest work of a group began, and is
 * Infinity where nobody is at work; `news` is the time of its newest unread reply. New is what was said since the first of those
 * at work began, for a day at most: what is left unread for longer does not keep the work out of sight.
 */
function placed(groups, now) {
  const from = Math.max(now - LATELY, Math.min(...groups.map((group) => group.since)));
  const rank = ({ news, since }) => (news >= from ? 0 : since < Infinity ? 1 : 2);
  return [...groups].sort((a, b) => rank(a) - rank(b) || (rank(a) === 1 ? a.since - b.since : newestFirst(a, b)));
}

/**
 * One group per shown app that has replies, the app that spoke last first. Its rows are those of
 * its conversations, one conversation after the other. A chosen app shows its conversations of the
 * range picked in the setup view, and of each its newest SAID replies; with every app on screen
 * each shows its newest few of the last day, and of each only the newest reply. A conversation
 * with something unread or open in it is never too old. With what was read hidden, only such conversations are shown, and of
 * each only what is unread or open; a question that was not answered counts as unread there, unless the user
 * chose otherwise. Those at work stand on top and take no place from the others, and the
 * one with the open reply always stays. `now` is in seconds.
 *
 * By its own time, when it began, an app at work would sink with every hour, and one that works for days would be out of sight:
 * see `placed`.
 *
 * While a reply is open the apps stay where they are, as `standing` names them from the top: one that speaks
 * meanwhile would push away what is being read. It takes its place once the reply is shut.
 */
export function groups(state, now, standing = []) {
  const { app: chosen, openReply } = state.ui;
  const held = (group) => (openReply !== null && standing.includes(group.app.id) ? standing.indexOf(group.app.id) : standing.length);
  const { hideRead, keepAsked } = state.settings;
  // With what was read hidden, nothing else would say that a question the user has only looked at still waits.
  const calls = (reply) => reply.unread || (hideRead && keepAsked && reply.unanswered === true);
  const lines = [...state.replies, ...state.working.map((one) => lineOf(one, state.replies))];
  return placed(shownApps(state)
    .map((app) => {
      // An app folded away while another is chosen holds no more than its few: "all" can be thousands of lines.
      const whole = chosen === app.id;
      const since = now - (whole ? RANGES[state.settings.recent] * DAY : LATELY);
      const live = (talk) => talk.some((reply) => reply.live);
      const reads = (talk) => talk.some((reply) => reply.id === openReply);
      const current = (talk) => (!hideRead && talk[0].at >= since) || live(talk) || reads(talk) || talk.some(calls);
      const names = new Map(sharing(state, app.id).map((one) => [one.id, one.name]));
      const mine = conversations(lines.filter((reply) => names.has(reply.app))).filter(current);
      const others = mine.filter((talk) => !live(talk));
      const picked = few(others);
      const talks = [...mine.filter(live), ...(whole ? others : others.filter((talk) => picked(talk) || reads(talk)))];
      // Beside its newest replies a conversation at work has one line more, that of the work.
      const least = (talk) => (hideRead ? 0 : whole ? SAID + Number(live(talk)) : 1);
      const rows = talks.flatMap((talk) => talkRows(talk, least(talk), calls, openReply, names.get(talk[0].app), state.ways));
      return { app, rows, at: mine[0]?.[0].at, shown: whole || chosen === ALL, since: Math.min(...mine.flat().filter((reply) => reply.live).map((reply) => reply.at)), news: Math.max(...mine.flat().filter((reply) => reply.unread).map((reply) => reply.at)) };
    })
    .filter((group) => group.rows.length > 0), now)
    .sort((a, b) => held(a) - held(b));
}

/** How many replies in an app's tab are unread. */
function unread(state, id) {
  const names = new Set(sharing(state, id).map((app) => app.id));
  return state.replies.filter((reply) => reply.unread && names.has(reply.app)).length;
}

/** The app bar's tabs with their unread counts. `hasUsage` says whether an app has a usage card. */
export function tabs(state, hasUsage) {
  const apps = shownApps(state);
  const inUsage = state.ui.view === 'usage';
  const counts = apps.map((app) => (inUsage ? 0 : unread(state, app.id)));
  return [
    { id: ALL, name: null, count: counts.reduce((sum, count) => sum + count, 0), off: false },
    ...apps.map((app, at) => ({ id: app.id, name: app.name, count: counts[at], off: inUsage && !hasUsage(app.id) })),
  ];
}

/**
 * The compact panel's one row: every shown app, in its fixed order, with the number of its unread
 * replies. It says the same whatever view the panel was folded in.
 */
export const tally = (state) => shownApps(state).map((app) => ({ id: app.id, name: app.name, count: unread(state, app.id) }));

/** The replies with `id` read, and with it what its conversation had said before: those lines may not even be on screen. */
function readUpTo(replies, id) {
  const last = replies.find((reply) => reply.id === id);
  if (!last) return replies;
  const earlier = (reply) => Boolean(last.thread) && reply.app === last.app && reply.thread === last.thread && reply.at < last.at;
  return replies.map((reply) => (reply.unread && (reply.id === id || earlier(reply)) ? { ...reply, unread: false } : reply));
}

/**
 * The replies without one that was `kept` only because it was open, unless it is `open` still. The window hands
 * such a reply no longer (data/source.js) and lets go of the way to its conversation as soon as it is shut.
 */
const letGo = (replies, open) => (replies.some((reply) => reply.kept && reply.id !== open) ? replies.filter((reply) => !reply.kept || reply.id === open) : replies);

/** The state after a reply was opened or shut. Opening a reply is reading it. */
export function toggleReply(state, id) {
  const open = state.ui.openReply !== id ? id : null;
  return {
    ...state,
    replies: letGo(open === null ? state.replies : readUpTo(state.replies, id), open),
    ui: { ...state.ui, openReply: open },
  };
}

/** The state after a reply's conversation was opened in its own app: it is read, and its row shuts. */
export function leaveFor(state, id) {
  const open = state.ui.openReply === id ? null : state.ui.openReply;
  return {
    ...state,
    replies: letGo(readUpTo(state.replies, id), open),
    ui: { ...state.ui, openReply: open },
  };
}

/**
 * The ids of the replies that arrived between two states: those the earlier one did not hold and that are newer
 * than all it held of their app. Older ones come in when a longer range is picked, and have not just been said.
 */
export function arrivals(state, before) {
  const known = new Set(before.replies.map((reply) => reply.id));
  const newest = new Map();
  for (const { app, at } of before.replies) newest.set(app, Math.max(at, newest.get(app) ?? -Infinity));
  return new Set(state.replies.filter((reply) => !known.has(reply.id) && reply.at >= (newest.get(reply.app) ?? -Infinity)).map((reply) => reply.id));
}

/** The state after a reply arrived. A reply that is already known replaces its earlier copy. */
export function receive(state, reply) {
  return { ...state, replies: [reply, ...state.replies.filter((known) => known.id !== reply.id)] };
}

/**
 * The reply that can stay open where `hidden` says which apps are: the open one, or none (null) if its app is
 * hidden. A reply that is not among the state's replies is left open: nothing says its app is gone.
 */
export function openUnder(state, hidden) {
  const open = state.replies.find((reply) => reply.id === state.ui.openReply);
  return open && hidden[open.app] ? null : state.ui.openReply;
}

/** The state with those who are at work now. The line of one who no longer is goes, and is not left open. */
export function atWork(state, working) {
  const open = state.ui.openReply;
  const gone = isLive(open) && !working.some((one) => one.id === open);
  return { ...state, working, ui: gone ? { ...state.ui, openReply: null } : state.ui };
}

/** The state with other settings. A tab whose apps are all hidden in them cannot stay the chosen one, nor a reply of it the open one. */
export function goBySettings(state, settings) {
  const stands = !settings.hidden[state.ui.app] || shownApps({ ...state, settings }).some((app) => app.id === state.ui.app);
  const chosen = stands ? state.ui.app : ALL;
  return { ...state, settings, ui: { ...state.ui, app: chosen, openReply: openUnder(state, settings.hidden) } };
}

/** The state after an app was shown or hidden. */
export const setHidden = (state, id, hidden) => goBySettings(state, { ...state.settings, hidden: { ...state.settings.hidden, [id]: hidden } });

/**
 * Where a word sits on the header's drum of `count` words when word `current` is the one
 * showing: 0 is the showing line, -1 the line above, 1 the line below.
 */
export const drumSlot = (index, current, count = 3) => ((((index - current + 1) % count) + count) % count) - 1;
