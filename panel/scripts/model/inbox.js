// What the reply list and the app bar show, worked out from the state. Nothing here touches
// the page, and no state is changed in place.

/** The app bar's first tab: every app at once. */
export const ALL = 'all';
/** How many replies each app shows while every app is on screen. */
export const PEEK = 2;

/** The apps the user has not unticked in the setup view, in their fixed order. */
export const shownApps = (state) => state.apps.filter((app) => !state.settings.hidden[app.id]);

const newestFirst = (a, b) => b.at - a.at;

/** One group per shown app that has replies: all of them when the app is chosen, the newest few otherwise. */
export function groups(state) {
  const { app: chosen, openReply } = state.ui;
  return shownApps(state)
    .map((app) => {
      const mine = state.replies.filter((reply) => reply.app === app.id).sort(newestFirst);
      const rows = (chosen === ALL ? mine.slice(0, PEEK) : mine).map((reply) => {
        const open = reply.id === openReply;
        return { ...reply, open, lit: reply.unread || open, appName: app.name };
      });
      return { app, rows, shown: chosen === ALL || chosen === app.id };
    })
    .filter((group) => group.rows.length > 0);
}

/** The app bar's tabs with their unread counts. `hasUsage` says whether an app has a usage card. */
export function tabs(state, hasUsage) {
  const apps = shownApps(state);
  const inUsage = state.ui.view === 'usage';
  const unread = (id) => state.replies.filter((reply) => reply.unread && reply.app === id).length;
  const counts = apps.map((app) => (inUsage ? 0 : unread(app.id)));
  return [
    { id: ALL, name: null, count: counts.reduce((sum, count) => sum + count, 0), off: false },
    ...apps.map((app, at) => ({ id: app.id, name: app.name, count: counts[at], off: inUsage && !hasUsage(app.id) })),
  ];
}

/** The state after a reply was opened or shut. Opening a reply is reading it. */
export function toggleReply(state, id) {
  const opening = state.ui.openReply !== id;
  return {
    ...state,
    replies: opening ? state.replies.map((reply) => (reply.id === id ? { ...reply, unread: false } : reply)) : state.replies,
    ui: { ...state.ui, openReply: opening ? id : null },
  };
}

/** The state after a reply's conversation was opened in its own app: it is read, and its row shuts. */
export function leaveFor(state, id) {
  return {
    ...state,
    replies: state.replies.map((reply) => (reply.id === id ? { ...reply, unread: false } : reply)),
    ui: { ...state.ui, openReply: state.ui.openReply === id ? null : state.ui.openReply },
  };
}

/** The state after a reply arrived. A reply that is already known replaces its earlier copy. */
export function receive(state, reply) {
  return { ...state, replies: [reply, ...state.replies.filter((known) => known.id !== reply.id)] };
}

/** The state after an app was shown or hidden. A hidden app cannot stay the chosen one. */
export function setHidden(state, id, hidden) {
  const chosen = hidden && state.ui.app === id ? ALL : state.ui.app;
  return {
    ...state,
    settings: { ...state.settings, hidden: { ...state.settings.hidden, [id]: hidden } },
    ui: { ...state.ui, app: chosen },
  };
}

/**
 * Where a word sits on the header's drum of `count` words when word `current` is the one
 * showing: 0 is the showing line, -1 the line above, 1 the line below.
 */
export const drumSlot = (index, current, count = 3) => ((((index - current + 1) % count) + count) % count) - 1;
