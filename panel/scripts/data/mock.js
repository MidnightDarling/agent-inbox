// Made-up data in the shape the window hands over when the panel shows the real records. Times are set relative to the moment the panel opens, so the mock never looks stale.
// Its words are in `mock-words.js`, once for each language; here is what the languages share.

import { initialUi } from '../store.js';
import { FIRST, WORDS } from './mock-words.js';
import { ways, working } from './mock-way.js';

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86400;

// The eight apps Howlbox reads, in the order the panel shows them in (panel_prefs.py).
const APPS = [
  { id: 'claude', name: 'Claude Code', family: 'Claude' },
  { id: 'duet', name: 'Claude Duet', label: 'Duet', within: 'claude' },
  { id: 'gpt', name: 'GPT' },
  { id: 'ag', name: 'Antigravity' },
  { id: 'grok', name: 'Grok', family: 'Grok', label: 'Grok Bot' },
  { id: 'hermes', name: 'Hermes' },
  { id: 'muse', name: 'Muse' },
  { id: 'build', name: 'Grok Build', within: 'grok' },
];

// Two made-up Hermes agents, and two made-up Grok bots: one with a chosen look, one that gets its look from its id.
// scout has a face of its own, as an agent of Hermes drawn as a shape; muse has none, and keeps its initial.
const AGENTS = { scout: { name: 'scout', inverse: false, face: { color: '#14b3a2', picture: null } }, muse: { name: 'muse', inverse: true, face: null } };
const BOTS = { reader: { id: 'demo-bot-a', shape: 'cloud', color: 'violet' }, planner: { id: 'demo-bot-b' } };

// Made-up channels of Claude Duet, one with no icon, and a Project of Claude.
const CHANNELS = { garden: { icon: 'sprout', color: 'mineral', project: false }, trips: { icon: 'plane', color: 'ochre', project: false }, plain: { icon: '', color: '', project: false }, atlas: { icon: 'palette', color: 'orange', project: true } };

/** [id, app, seconds ago, unread, extras]. */
const REPLIES = [
  ['c1', 'claude', 20, true, { thread: 'demo-platform' }],
  // Two more replies of the same conversation, to show how a conversation keeps its replies together.
  ['c1b', 'claude', 9 * MINUTE, true, { thread: 'demo-platform' }],
  ['c1c', 'claude', 50 * MINUTE, false, { thread: 'demo-platform' }],
  ['c2', 'claude', 4 * MINUTE, false, {}],
  ['c3', 'claude', HOUR + 5 * MINUTE, false, {}],
  ['d1', 'duet', 5 * MINUTE, true, { channel: 'garden' }],
  // Of a Project it is only told that something was said.
  ['d2', 'duet', 22 * MINUTE, true, { channel: 'atlas', news: true }],
  ['d3', 'duet', 2 * HOUR, false, { channel: 'trips' }],
  ['d4', 'duet', 5 * HOUR, false, { channel: 'plain' }],
  ['g1', 'gpt', 2 * MINUTE, true, {}],
  ['g2', 'gpt', 3 * HOUR, false, {}],
  ['a1', 'ag', 26 * MINUTE, true, {}],
  ['a2', 'ag', 26 * HOUR, false, {}],
  ['h1', 'hermes', 8 * MINUTE, true, { agent: 'scout' }],
  ['h2', 'hermes', HOUR + 2 * MINUTE, false, { agent: 'muse' }],
  // A reply from one of Grok's bots is titled with the bot's name, as in the existing panel.
  ['x1', 'grok', 6 * MINUTE, true, { bot: 'reader' }],
  ['x2', 'grok', 2 * HOUR, false, { bot: 'planner' }],
  // A reply of Muse is titled with the name the user gave theirs.
  ['m1', 'muse', 35 * MINUTE, false, {}],
];

/** Replies that arrive one by one in the demonstration: [app, agent, bot]. */
const ARRIVALS = [
  ['gpt'],
  ['hermes', 'muse'],
  ['claude'],
  ['ag'],
  ['hermes', 'scout'],
  ['grok', null, 'planner'],
];

// One window of an allowance: percent used and how long it has run.
const five = (used, minutesRun) => ({ kind: 'five_hour', used, run: minutesRun * MINUTE, span: 5 * HOUR });
const week = (used, daysRun) => ({ kind: 'seven_day', used, run: daysRun * DAY, span: 7 * DAY });
const month = (used, daysRun) => ({ kind: 'month', used, run: daysRun * DAY, span: 30 * DAY });
/** Limits that belong to a group: the plan Hermes works with, the one model they count, or Claude's models in Antigravity. */
const named = (group, windows) => windows.map((window) => ({ ...window, group }));

// Who took Antigravity's tokens of the last days, and with which model. The sums agree with each other and with the days.
const took = (steps, given, cached, out, more = {}) => ({ steps, in: given * 1e6, cached: cached * 1e6, out: out * 1e6, ...more });
const LEDGER = {
  ...took(339, 37.1, 32.6, 0.72),
  parts: { own: took(201, 23.7, 21.3, 0.46, { conversations: 5 }), others: took(138, 13.4, 11.3, 0.26, { conversations: 7 }) },
  models: [
    took(206, 20.2, 18.28, 0.39, { name: 'gemini-4-neon-xhigh' }),
    took(96, 11.8, 10.2, 0.21, { name: 'gemini-4-carbon-high' }),
    took(31, 3.9, 3.1, 0.09, { name: 'claude-opus-5-5-high' }),
  ],
  compacting: took(6, 1.2, 1.02, 0.03),
};

// The same for Hermes, which tells no conversations from subagents. It keeps one sum for each conversation, so its days are only close.
const HERMES_LEDGER = {
  ...took(223, 15, 12, 0.38),
  parts: null,
  models: [took(148, 9.6, 7.9, 0.21, { name: 'k3.2-flash' }), took(52, 4.3, 3.4, 0.12, { name: 'k3.1-pro' }), took(23, 1.1, 0.7, 0.05, { name: 'deepseek-reasoner' })],
  compacting: null,
  spread: true,
};

// Some figures only the vendor's own tool knows. Those cards show it as asked a moment ago, with the key that asks again.
const TOLD = { onRequest: true, age: 12 };

const USAGE = {
  claude: { windows: [five(62, 228), week(38, 4.6), ...named('Fable', [week(21, 4.6)])], days: [2.1, 9.4, 14.6, 5.4, 1.6, 17.2, 12.8], ...TOLD },
  gpt: { windows: [five(41, 140), week(73, 1.5)], days: [0, 3.2, 6.6, 4.1, 0.4, 5.9, 3.7] },
  ag: { windows: [five(27, 150), week(44, 3.2), ...named('third_party', [five(12, 150), week(20, 3.2)])], days: [0.3, 0.9, 1.4, 0.2, 0, 1.5, 0.92], ledger: LEDGER, ...TOLD },
  grok: { windows: [week(34, 2.6)] },
  hermes: { windows: named('Kimi', [five(31, 118), week(24, 2.2), month(35, 13)]), days: [0.4, 0.7, 0.2, 0.9, 0.1, 0.6, 0.48], ledger: HERMES_LEDGER, ...TOLD },
  muse: { windows: [week(4, 3.8)], ...TOLD },
};

/** The words for `language`, or the first ones written when the panel does not speak it. */
const wordsFor = (language) => WORDS[language] ?? WORDS[FIRST];
const spoken = (language) => (WORDS[language] ? language : FIRST);

const agentOf = (words, key) => (key ? { ...AGENTS[key], route: words.routes[key] } : null);
const botOf = (words, key) => (key ? { ...BOTS[key], name: words.bots[key] } : null);

const channelOf = (words, key) => (key ? { ...CHANNELS[key], folder: words.folders[key] ?? '' } : null);

const reply = (now, words, [id, app, age, unread, extras], [title, body, full = null]) => {
  const bot = botOf(words, extras.bot);
  return {
    id,
    app,
    thread: extras.thread ?? null,
    at: now - age,
    unread,
    title: title ?? bot.name,
    body,
    full,
    agent: agentOf(words, extras.agent),
    bot,
    channel: channelOf(words, extras.channel),
    news: extras.news === true,
  };
};

/** Millions of tokens for each of the last days, today last, in the shape the window hands over. */
const lastDays = (now, millions) => millions.map((million, at) => {
  const day = new Date(now * 1000);
  day.setDate(day.getDate() - (millions.length - 1 - at));
  const date = [day.getFullYear(), day.getMonth() + 1, day.getDate()].map((part) => String(part).padStart(2, '0')).join('-');
  return { date, tokens: Math.round(million * 1e6) };
});

const usage = (now, entry) => ({
  windows: entry.windows.map(({ run, ...window }) => ({ ...window, resetsAt: now + window.span - run })),
  days: entry.days ? lastDays(now, entry.days) : null,
  ...(entry.ledger ? { ledger: entry.ledger } : {}),
  onRequest: entry.onRequest === true,
  updatedAt: entry.age === undefined ? null : now - entry.age,
});

/** The whole state the panel starts from, in `language`. `now` is in seconds. With `newer` a newer version is out. */
export function snapshot(now, language, newer = false) {
  const words = wordsFor(language);
  return {
    version: '2.2.0',
    apps: APPS,
    replies: REPLIES.map((row) => reply(now, words, row, words.replies[row[0]])),
    working: working(now, language),
    ways: ways(language),
    usage: Object.fromEntries(Object.entries(USAGE).map(([id, entry]) => [id, usage(now, entry)])),
    usageAllowed: { claude: true, gpt: true, ag: true, grok: true, hermes: true, muse: true },
    defaults: { tones: { claude: 'hammer', gpt: 'porch', ag: 'cup', hermes: 'pipes', grok: 'moth', muse: 'toes', duet: 'hammer', build: 'moth' } },
    settings: { language: spoken(language), motion: 'calm', recent: '7d', startup: false, sync: true, hideRead: false, keepAsked: true, wake: true, perch: true, clear: 0, updates: true, sound: true, volume: 55, tones: {}, hidden: {} },
    update: newer ? { version: '2.2.0', skipped: false } : null,
    ui: initialUi(),
  };
}

/** The reply that arrives at step `index` of the demonstration, in `language`, or null when it is over. */
export function arrival(index, now, language) {
  const row = ARRIVALS[index];
  if (!row) return null;
  const [app, agent, bot] = row;
  const words = wordsFor(language);
  return reply(now, words, [`demo-${index}`, app, 0, true, { agent, bot }], words.arrivals[index]);
}
