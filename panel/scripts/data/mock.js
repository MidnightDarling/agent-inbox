// Made-up data in the shape the window hands over when the panel shows the real records. Times are set relative to the moment the panel opens, so the mock never looks stale.

import { initialUi } from '../store.js';

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86400;

const APPS = [
  { id: 'claude', name: 'Claude Code' },
  { id: 'gpt', name: 'GPT' },
  { id: 'ag', name: 'Antigravity' },
  { id: 'kimi', name: 'Kimi' },
  { id: 'zcode', name: 'ZCode' },
  { id: 'hermes', name: 'Hermes' },
  { id: 'grok', name: 'Grok' },
];

const scout = { name: 'scout', route: 'Codex · 订阅', inverse: false };
const muse = { name: 'muse', route: 'OpenRouter · API', inverse: true };
// Two made-up Grok bots: one with a chosen look, one that gets its look from its id.
const reader = { id: 'demo-bot-a', name: '读书搭子', shape: 'cloud', color: 'violet' };
const planner = { id: 'demo-bot-b', name: '行程管家' };

/** [id, app, seconds ago, unread, title, first words, extras] */
const REPLIES = [
  ['c1', 'claude', 20, true, '平台层重构', '两条分支已经接到最新提交上，63 个测试通过。', {
    full: '两条分支已经接到最新提交上，63 个测试通过。Windows 上还没有跑过，等对方确认。',
    steps: [['$', '跑了全部测试', '41s'], ['<', '读了 system_macos.py', '0.9s']],
    thread: 'demo-platform',
  }],
  // Two more replies of the same conversation, to show how a conversation keeps its replies together.
  ['c1b', 'claude', 9 * MINUTE, true, '平台层重构', '托盘图标换成了菜单栏图标，深色和浅色下都看得清。', { thread: 'demo-platform' }],
  ['c1c', 'claude', 50 * MINUTE, false, '平台层重构', '先把和窗口无关的部分拆出来了，一共七个模块。', { thread: 'demo-platform' }],
  ['c2', 'claude', 4 * MINUTE, false, '引导界面效果图', '标志改成由字符组成，点亮时逐行打印成实心。', {
    full: '标志改成由字符组成，点亮时逐行打印成实心。连接时字符会向外荡开一圈，应用的名字在按钮上一格一格解码出来。',
    steps: [['<', '读了引导页画板', '0.8s'], ['$', '渲染了 6 张定格截图', '12s']],
  }],
  ['c3', 'claude', HOUR + 5 * MINUTE, false, '额度调研', 'Claude 的额度在本机就能读到，另外两家还在核实。', {}],
  ['g1', 'gpt', 2 * MINUTE, true, '审查合并请求', '没有发现阻塞问题，有两处建议。', {
    full: '没有发现阻塞问题，有两处建议：一处测试在 Windows 上会因为路径分隔符失败，一处注释和代码对不上。',
    steps: [['?', '搜了改动涉及的调用处', '1.0s']],
  }],
  ['g2', 'gpt', 3 * HOUR, false, '构建脚本', '打包步骤整理成了一条命令。', {}],
  ['a1', 'ag', 26 * MINUTE, true, '表结构检查', '六张表都对得上，没有缺列。', {}],
  ['a2', 'ag', 26 * HOUR, false, '接口草图', '画了三种方案，推荐第二种。', {}],
  ['k1', 'kimi', 27 * HOUR, true, '会议纪要', '整理成五条结论和三件待办。', {}],
  ['z1', 'zcode', 12 * MINUTE, true, '单元测试', '补了四个边界用例，全部通过。', {}],
  ['h1', 'hermes', 8 * MINUTE, true, '每日简报', '今天有三条值得看的更新。', { agent: scout }],
  ['h2', 'hermes', HOUR + 2 * MINUTE, false, '文案初稿', '写了两个版本，第二个更短。', { agent: muse }],
  // A reply from one of Grok's bots is titled with the bot's name, as in the existing panel.
  ['x1', 'grok', 6 * MINUTE, true, reader.name, '第三章读完了，摘了五句想留着的话。', { bot: reader }],
  ['x2', 'grok', 2 * HOUR, false, planner.name, '周六上午的车还有票，要不要先订上？', { bot: planner }],
];

/** Replies that arrive one by one in the demonstration: [app, title, first words, agent, bot]. */
const ARRIVALS = [
  ['gpt', '接口文档', '补全了三个缺失的示例。'],
  ['hermes', '标题备选', '给了五个标题，标出了最顺口的一个。', muse],
  ['kimi', '行程整理', '按天排好了，周三下午留了空。'],
  ['claude', '主面板效果图', '折叠有了过渡，点击有了反馈。'],
  ['ag', '迁移脚本', '先在副本上跑了一遍，没有报错。'],
  ['hermes', '晚间简报', '两条新闻，一条提醒。', scout],
  ['grok', planner.name, '订好了，周六 9:12 发车，靠窗。', null, planner],
];

// One window of an allowance: percent used and how long it has run. A window that is not an
// app's own five-hour, weekly or monthly one carries its own label.
const five = (used, minutesRun, label) => ({ kind: 'five_hour', used, run: minutesRun * MINUTE, span: 5 * HOUR, label });
const week = (used, daysRun, label) => ({ kind: 'seven_day', used, run: daysRun * DAY, span: 7 * DAY, label });
const month = (used, daysRun, label) => ({ kind: 'month', used, run: daysRun * DAY, span: 30 * DAY, label });

const USAGE = {
  claude: { windows: [five(62, 228), week(38, 4.6)], week: [48, 71, 30, 85, 62] },
  gpt: { windows: [five(41, 140), week(73, 1.5)], week: [20, 35, 66, 58, 41] },
  ag: { windows: [five(27, 150), week(44, 3.2), five(12, 150, '第三方 5 小时'), week(20, 3.2, '第三方 本周')], week: [12, 40, 22, 31, 27] },
  kimi: { windows: [five(18, 115), month(9, 12)], week: [5, 0, 14, 9, 18], onRequest: true, age: 3 * MINUTE },
  zcode: { windows: [five(55, 252), week(31, 5.2), month(14, 12, '工具 本月')], week: [30, 62, 44, 70, 55], onRequest: true, age: 8 * MINUTE },
};

const reply = (now, [id, app, age, unread, title, body, extras]) => ({
  id,
  app,
  thread: extras.thread ?? null,
  at: now - age,
  unread,
  title,
  body,
  full: extras.full ?? null,
  steps: (extras.steps ?? []).map(([sign, label, time]) => ({ sign, label, time })),
  agent: extras.agent ?? null,
  bot: extras.bot ?? null,
});

const usage = (now, entry) => ({
  windows: entry.windows.map(({ run, label, ...window }) => ({ ...window, ...(label ? { label } : {}), resetsAt: now + window.span - run })),
  week: { values: entry.week, today: 4 },
  onRequest: entry.onRequest === true,
  updatedAt: entry.age === undefined ? null : now - entry.age,
});

/** The whole state the panel starts from. `now` is in seconds. */
export function snapshot(now) {
  return {
    version: '0.7.5',
    apps: APPS,
    replies: REPLIES.map((row) => reply(now, row)),
    usage: {
      ...Object.fromEntries(Object.entries(USAGE).map(([id, entry]) => [id, usage(now, entry)])),
      hermes: { agents: [{ name: scout.name, route: scout.route }, { name: muse.name, route: muse.route }] },
    },
    usageAllowed: { claude: true, gpt: true, ag: true, kimi: true },
    defaults: { tones: { claude: 'strings', gpt: 'wood', ag: 'water', kimi: 'glass', zcode: 'drum', hermes: 'flute', grok: 'pulse' } },
    settings: { language: 'zh-CN', motion: 'calm', startup: true, sync: true, wake: true, sound: true, volume: 55, tones: {}, hidden: {} },
    ui: initialUi(),
  };
}

/** The reply that arrives at step `index` of the demonstration, or null when it is over. */
export function arrival(index, now) {
  const row = ARRIVALS[index];
  if (!row) return null;
  const [app, title, body, agent, bot] = row;
  return reply(now, [`demo-${index}`, app, 0, true, title, body, { agent, bot }]);
}
