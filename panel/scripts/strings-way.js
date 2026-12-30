// The words for what an agent did on its way to a reply, in each language the panel speaks (strings.js). What an agent called
// a step itself is shown as it wrote it.

const two = (number) => String(number).padStart(2, '0');
const parted = (seconds) => [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), Math.floor(seconds % 60)];

/** How long something took. */
const length = (hour, minute, second, gap) => (seconds) => {
  const [h, m, s] = parted(Math.round(seconds));
  if (h) return `${h}${gap}${hour} ${two(m)}${gap}${minute}`;
  return m ? `${m}${gap}${minute} ${two(s)}${gap}${second}` : `${s}${gap}${second}`;
};

export const zh = {
  tools: '工具调用',
  batch: '整批',
  allTools: '查看本轮全部动作',
  closeTools: '收起全部动作',
  now: '此刻',
  waits: '在等你',
  actions: (count) => `${count} 个动作`,
  took: length('小时', '分', '秒', ' '),
  earlier: (count) => `更早的 ${count} 步`,
  failed: '没有成功',
  skipped: '已跳过',
  canceled: '已取消',
  stopped: '已停止',
  exitFailure: (code) => `失败，退出码 ${code}`,
  did: {
    read: (count, what) => (what ? `读了 ${what}` : `读了 ${count} 个文件`),
    edit: (count, what) => (what ? `改了 ${what}` : `改了 ${count} 处`),
    run: (count, what) => what || `跑了 ${count} 条命令`,
    look: (count) => `找了 ${count} 次`,
    web: (count) => `在网页上做了 ${count} 步`,
    ask: (count, what) => (what ? `请帮手去做：${what}` : `请了 ${count} 个帮手`),
    use: (count, what) => (what ? `用了 ${what}` : `用了 ${count} 次工具`),
    work: (count) => `处理了 ${count} 步`,
    wait: () => '问了你',
  },
  does: {
    read: (count, what) => (what ? `正在读 ${what}` : '正在读文件'),
    edit: (count, what) => (what ? `正在改 ${what}` : '正在改文件'),
    run: (count, what) => what || '正在跑命令',
    look: () => '正在找',
    web: () => '正在看网页',
    ask: (count, what) => (what ? `正在请帮手去做：${what}` : '正在请帮手'),
    use: (count, what) => (what ? `正在用 ${what}` : '正在用工具'),
    work: () => '正在处理',
    wait: () => '有事问你',
  },
};

export const tw = {
  tools: '工具呼叫',
  batch: '整批',
  allTools: '查看本輪全部動作',
  closeTools: '收起全部動作',
  now: '此刻',
  waits: '在等你',
  actions: (count) => `${count} 個動作`,
  took: length('小時', '分', '秒', ' '),
  earlier: (count) => `更早的 ${count} 步`,
  failed: '沒有成功',
  skipped: '已略過',
  canceled: '已取消',
  stopped: '已停止',
  exitFailure: (code) => `失敗，結束代碼 ${code}`,
  did: {
    read: (count, what) => (what ? `讀了 ${what}` : `讀了 ${count} 個檔案`),
    edit: (count, what) => (what ? `改了 ${what}` : `改了 ${count} 處`),
    run: (count, what) => what || `跑了 ${count} 個指令`,
    look: (count) => `找了 ${count} 次`,
    web: (count) => `在網頁上做了 ${count} 步`,
    ask: (count, what) => (what ? `請幫手去做：${what}` : `請了 ${count} 個幫手`),
    use: (count, what) => (what ? `用了 ${what}` : `用了 ${count} 次工具`),
    work: (count) => `處理了 ${count} 步`,
    wait: () => '問了你',
  },
  does: {
    read: (count, what) => (what ? `正在讀 ${what}` : '正在讀檔案'),
    edit: (count, what) => (what ? `正在改 ${what}` : '正在改檔案'),
    run: (count, what) => what || '正在跑指令',
    look: () => '正在找',
    web: () => '正在看網頁',
    ask: (count, what) => (what ? `正在請幫手去做：${what}` : '正在請幫手'),
    use: (count, what) => (what ? `正在用 ${what}` : '正在用工具'),
    work: () => '正在處理',
    wait: () => '有事問你',
  },
};

const many = (count, one, more) => (count === 1 ? `1 ${one}` : `${count} ${more}`);

export const en = {
  tools: 'Tool calls',
  batch: 'Batch',
  allTools: 'Show all actions this turn',
  closeTools: 'Hide all actions',
  now: 'right now',
  waits: 'waits for you',
  actions: (count) => many(count, 'action', 'actions'),
  took: length('h', 'min', 's', ' '),
  earlier: (count) => many(count, 'earlier step', 'earlier steps'),
  failed: 'did not work',
  skipped: 'Skipped',
  canceled: 'Canceled',
  stopped: 'Stopped',
  exitFailure: (code) => `Failed (exit ${code})`,
  did: {
    read: (count, what) => `Read ${what || many(count, 'file', 'files')}`,
    edit: (count, what) => `Changed ${what || many(count, 'place', 'places')}`,
    run: (count, what) => what || `Ran ${many(count, 'command', 'commands')}`,
    look: (count) => `Searched ${count === 1 ? 'once' : `${count} times`}`,
    web: (count) => `Took ${many(count, 'step', 'steps')} on the web`,
    ask: (count, what) => (what ? `Asked a helper: ${what}` : `Asked ${many(count, 'helper', 'helpers')}`),
    use: (count, what) => (what ? `Used ${what}` : `Used tools ${count === 1 ? 'once' : `${count} times`}`),
    work: (count) => `Took ${many(count, 'step', 'steps')}`,
    wait: () => 'Asked you',
  },
  does: {
    read: (count, what) => `Reading ${what || 'files'}`,
    edit: (count, what) => `Changing ${what || 'files'}`,
    run: (count, what) => what || 'Running a command',
    look: () => 'Searching',
    web: () => 'Looking at the web',
    ask: (count, what) => (what ? `Asking a helper: ${what}` : 'Asking a helper'),
    use: (count, what) => `Using ${what || 'a tool'}`,
    work: () => 'Working',
    wait: () => 'Has a question for you',
  },
};

export const de = {
  tools: 'Werkzeugaufrufe',
  batch: 'Gruppe',
  allTools: 'Alle Schritte dieser Runde zeigen',
  closeTools: 'Schritte ausblenden',
  now: 'gerade jetzt',
  waits: 'wartet auf dich',
  actions: (count) => many(count, 'Schritt', 'Schritte'),
  took: length('Std.', 'Min.', 'Sek.', ' '),
  earlier: (count) => many(count, 'früherer Schritt', 'frühere Schritte'),
  failed: 'hat nicht geklappt',
  skipped: 'Übersprungen',
  canceled: 'Abgebrochen',
  stopped: 'Gestoppt',
  exitFailure: (code) => `Fehler (Code ${code})`,
  did: {
    read: (count, what) => `${what || many(count, 'Datei', 'Dateien')} gelesen`,
    edit: (count, what) => `${what || many(count, 'Stelle', 'Stellen')} geändert`,
    run: (count, what) => what || `${many(count, 'Befehl', 'Befehle')} ausgeführt`,
    look: (count) => `${count}-mal gesucht`,
    web: (count) => `${many(count, 'Schritt', 'Schritte')} im Web`,
    ask: (count, what) => (what ? `Hilfe geholt: ${what}` : `${count}-mal Hilfe geholt`),
    use: (count, what) => (what ? `${what} benutzt` : `${count}-mal Werkzeuge benutzt`),
    work: (count) => many(count, 'Schritt', 'Schritte'),
    wait: () => 'Hat dich gefragt',
  },
  does: {
    read: (count, what) => `Liest ${what || 'Dateien'}`,
    edit: (count, what) => `Ändert ${what || 'Dateien'}`,
    run: (count, what) => what || 'Führt einen Befehl aus',
    look: () => 'Sucht',
    web: () => 'Schaut im Web nach',
    ask: (count, what) => (what ? `Holt Hilfe: ${what}` : 'Holt Hilfe'),
    use: (count, what) => `Benutzt ${what || 'ein Werkzeug'}`,
    work: () => 'Arbeitet',
    wait: () => 'Hat eine Frage an dich',
  },
};
