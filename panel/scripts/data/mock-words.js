// The words of the made-up data, once for each language the panel speaks. `mock.js` holds what
// the three have in common: who spoke, when, and whether it was read.
//
// replies: by reply id, [title, first words, the whole reply or null, what each step did]
// arrivals: in the order they arrive, [title, first words]; a bot's reply is titled with its name
// bots, routes, windows: the names and labels the made-up data needs

const zh = {
  replies: {
    c1: ['平台层重构', '两条分支已经接到最新提交上，63 个测试通过。',
      '两条分支已经接到最新提交上，63 个测试通过。Windows 上还没有跑过，等对方确认。', ['跑了全部测试', '读了 system_macos.py']],
    c1b: ['平台层重构', '托盘图标换成了菜单栏图标，深色和浅色下都看得清。'],
    c1c: ['平台层重构', '先把和窗口无关的部分拆出来了，一共七个模块。'],
    c2: ['引导界面效果图', '标志改成由字符组成，点亮时逐行打印成实心。',
      '标志改成由字符组成，点亮时逐行打印成实心。连接时字符会向外荡开一圈，应用的名字在按钮上一格一格解码出来。', ['读了引导页画板', '渲染了 6 张定格截图']],
    c3: ['额度调研', 'Claude 的额度在本机就能读到，另外两家还在核实。'],
    g1: ['审查合并请求', '没有发现阻塞问题，有两处建议。',
      '没有发现阻塞问题，有两处建议：一处测试在 Windows 上会因为路径分隔符失败，一处注释和代码对不上。', ['搜了改动涉及的调用处']],
    g2: ['构建脚本', '打包步骤整理成了一条命令。'],
    a1: ['表结构检查', '六张表都对得上，没有缺列。'],
    a2: ['接口草图', '画了三种方案，推荐第二种。'],
    h1: ['每日简报', '今天有三条值得看的更新。'],
    h2: ['文案初稿', '写了两个版本，第二个更短。'],
    x1: [null, '第三章读完了，摘了五句想留着的话。'],
    x2: [null, '周六上午的车还有票，要不要先订上？'],
  },
  arrivals: [
    ['接口文档', '补全了三个缺失的示例。'],
    ['标题备选', '给了五个标题，标出了最顺口的一个。'],
    ['主面板效果图', '折叠有了过渡，点击有了反馈。'],
    ['迁移脚本', '先在副本上跑了一遍，没有报错。'],
    ['晚间简报', '两条新闻，一条提醒。'],
    [null, '订好了，周六 9:12 发车，靠窗。'],
  ],
  bots: { reader: '读书搭子', planner: '行程管家' },
  routes: { scout: 'Codex · 订阅', muse: 'OpenRouter · API' },
  windows: { five: '第三方 5 小时', week: '第三方 本周' },
};

const en = {
  replies: {
    c1: ['Platform layer refactor', 'Both branches are on the latest commit now, and 63 tests pass.',
      'Both branches are on the latest commit now, and 63 tests pass. It has not run on Windows yet; waiting for the other side to confirm.', ['Ran all the tests', 'Read system_macos.py']],
    c1b: ['Platform layer refactor', 'The tray icon is a menu bar icon now, clear in dark and in light.'],
    c1c: ['Platform layer refactor', 'Pulled out what has nothing to do with the window first: seven modules.'],
    c2: ['Onboarding mock-up', 'The marks are made of characters now and print solid line by line when they light.',
      'The marks are made of characters now and print solid line by line when they light. When an app connects, the characters ripple outward once, and its name decodes on the key cell by cell.', ['Read the onboarding board', 'Rendered 6 still frames']],
    c3: ['Usage research', 'Claude’s usage can be read on this computer; the other two are still being checked.'],
    g1: ['Pull request review', 'No blockers, two suggestions.',
      'No blockers, two suggestions: one test will fail on Windows because of the path separator, and one comment does not match the code.', ['Searched the call sites of the change']],
    g2: ['Build script', 'The packaging steps are one command now.'],
    a1: ['Schema check', 'All six tables match, no column missing.'],
    a2: ['Interface sketches', 'Drew three options and recommend the second.'],
    h1: ['Daily briefing', 'Three updates worth reading today.'],
    h2: ['Copy draft', 'Wrote two versions; the second is shorter.'],
    x1: [null, 'Finished chapter three and kept five lines worth keeping.'],
    x2: [null, 'There are still seats on Saturday morning’s train. Shall I book?'],
  },
  arrivals: [
    ['API docs', 'Filled in three missing examples.'],
    ['Title options', 'Five titles, with the one that reads best marked.'],
    ['Main panel mock-up', 'Folding has a transition, clicks have feedback.'],
    ['Migration script', 'Ran it on a copy first: no errors.'],
    ['Evening briefing', 'Two news items, one reminder.'],
    [null, 'Booked: Saturday 9:12, window seat.'],
  ],
  bots: { reader: 'Reading buddy', planner: 'Trip planner' },
  routes: { scout: 'Codex · subscription', muse: 'OpenRouter · API' },
  windows: { five: 'Third-party 5 hours', week: 'Third-party this week' },
};

const de = {
  replies: {
    c1: ['Umbau der Plattformschicht', 'Beide Branches stehen jetzt auf dem neuesten Commit, 63 Tests bestehen.',
      'Beide Branches stehen jetzt auf dem neuesten Commit, 63 Tests bestehen. Unter Windows lief es noch nicht; wir warten auf die Bestätigung der Gegenseite.', ['Alle Tests ausgeführt', 'system_macos.py gelesen']],
    c1b: ['Umbau der Plattformschicht', 'Aus dem Tray-Symbol ist ein Symbol in der Menüleiste geworden, hell wie dunkel gut zu erkennen.'],
    c1c: ['Umbau der Plattformschicht', 'Zuerst alles herausgelöst, was nichts mit dem Fenster zu tun hat: sieben Module.'],
    c2: ['Entwurf der Einrichtung', 'Die Marken bestehen jetzt aus Zeichen und drucken sich beim Aufleuchten Zeile für Zeile voll.',
      'Die Marken bestehen jetzt aus Zeichen und drucken sich beim Aufleuchten Zeile für Zeile voll. Beim Verbinden laufen die Zeichen einmal nach außen, und der Name der App entschlüsselt sich Feld für Feld auf der Taste.', ['Einrichtungs-Board gelesen', '6 Standbilder gerendert']],
    c3: ['Recherche zur Nutzung', 'Die Nutzung von Claude lässt sich auf diesem Computer lesen; die beiden anderen werden noch geprüft.'],
    g1: ['Review des Pull Requests', 'Keine Blocker, zwei Vorschläge.',
      'Keine Blocker, zwei Vorschläge: Ein Test scheitert unter Windows am Pfadtrenner, und ein Kommentar passt nicht zum Code.', ['Aufrufstellen der Änderung durchsucht']],
    g2: ['Build-Skript', 'Die Schritte zum Paketieren sind jetzt ein einziger Befehl.'],
    a1: ['Schema-Prüfung', 'Alle sechs Tabellen stimmen, keine Spalte fehlt.'],
    a2: ['Skizzen der Schnittstelle', 'Drei Varianten gezeichnet, die zweite empfehle ich.'],
    h1: ['Tagesüberblick', 'Heute drei lesenswerte Neuigkeiten.'],
    h2: ['Textentwurf', 'Zwei Fassungen geschrieben, die zweite ist kürzer.'],
    x1: [null, 'Kapitel drei gelesen und fünf Sätze notiert, die ich behalten möchte.'],
    x2: [null, 'Für den Zug am Samstagmorgen gibt es noch Plätze. Soll ich buchen?'],
  },
  arrivals: [
    ['API-Dokumentation', 'Drei fehlende Beispiele ergänzt.'],
    ['Titelvorschläge', 'Fünf Titel, der eingängigste ist markiert.'],
    ['Entwurf des Hauptpanels', 'Das Einklappen hat einen Übergang, Klicks geben Rückmeldung.'],
    ['Migrationsskript', 'Zuerst auf einer Kopie ausgeführt: keine Fehler.'],
    ['Abendüberblick', 'Zwei Nachrichten, eine Erinnerung.'],
    [null, 'Gebucht: Samstag 9:12 Uhr, Fensterplatz.'],
  ],
  bots: { reader: 'Lesefreund', planner: 'Reiseplaner' },
  routes: { scout: 'Codex · Abo', muse: 'OpenRouter · API' },
  windows: { five: 'Drittanbieter 5 Stunden', week: 'Drittanbieter diese Woche' },
};

/** The made-up data was written in Chinese first, and that is what it speaks when no language is asked for. */
export const FIRST = 'zh-CN';

export const WORDS = { 'zh-CN': zh, en, de };
