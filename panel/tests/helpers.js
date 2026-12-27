// A small state for the tests, in the shape the panel starts from.

export const NOW = 1_800_000_000;

export function state(overrides = {}) {
  const base = {
    version: '0.0.0',
    apps: [{ id: 'claude', name: 'Claude Code' }, { id: 'gpt', name: 'GPT' }, { id: 'hermes', name: 'Hermes' }],
    replies: [
      { id: 'c1', app: 'claude', at: NOW - 20, unread: true, title: 'one', body: 'first', full: null, agent: null },
      { id: 'c2', app: 'claude', at: NOW - 300, unread: false, title: 'two', body: 'second', full: null, agent: null },
      { id: 'c3', app: 'claude', at: NOW - 4000, unread: true, title: 'three', body: 'third', full: null, agent: null },
      { id: 'g1', app: 'gpt', at: NOW - 100, unread: true, title: 'four', body: 'fourth', full: null, agent: null },
    ],
    working: [],
    ways: {},
    usage: {
      claude: { windows: [
        { kind: 'five_hour', used: 62, span: 18000, resetsAt: NOW + 72 * 60 },
        { kind: 'seven_day', used: 38, span: 7 * 86400, resetsAt: NOW + 2.4 * 86400 },
      ], days: ['2027-01-09', '2027-01-10', '2027-01-11', '2027-01-12', '2027-01-13', '2027-01-14', '2027-01-15'].map((date, at) => ({ date, tokens: [0, 1000, 2e6, 6e6, 12e6, 40000, 3e6][at] })) },
      gpt: { windows: [
        { kind: 'five_hour', used: 41, span: 18000, resetsAt: NOW + 160 * 60 },
        { kind: 'seven_day', used: 73, span: 7 * 86400, resetsAt: NOW + 5.5 * 86400 },
      ], days: null },
      hermes: { agents: [{ name: 'scout', route: 'Codex' }] },
    },
    usageAllowed: { claude: true },
    defaults: { tones: { claude: 'strings', gpt: 'wood', hermes: 'flute' } },
    settings: { language: 'zh-CN', motion: 'calm', recent: '7d', startup: true, sync: true, hideRead: false, keepAsked: true, wake: true, perch: true, clear: 0, updates: true, sound: true, volume: 55, tones: {}, hidden: {} },
    update: null,
    ui: { view: 'inbox', app: 'all', openReply: null, openUsage: 'claude', openTone: null, compact: false, keys: false, pinned: true, refused: null },
  };
  return { ...base, ...overrides, settings: { ...base.settings, ...overrides.settings }, ui: { ...base.ui, ...overrides.ui } };
}
