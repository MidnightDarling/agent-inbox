// The few words the first run itself says, in each language the panel speaks. The poem is shown as it was written.

/** The way on, at the bottom right: past the poem, and then past the apps into the panel. English in every language, as the poem and LISTEN are. */
export const WAY = 'Skip';

export const TEXTS = {
  'zh-CN': {
    enter: '去听牠们',
    apps: '这台电脑上的应用',
    state: (name, on) => `${name}，${on ? '已连接' : '未连接'}`,
    replies: 'Agent 回复',
    usageHere: '显示本机用量',
    read: { grok: { replies: 'Grok Bot 回复', usageHere: '显示 Grok Bot 用量' }, muse: { replies: '主聊天、名字和头像' } },
    places: { grok: 'Grok Bot', build: 'Grok Build (Cursor)', claude: 'Agent 回复', duet: '包含 Duet 和 Projects', needs: '需要 Mac 应用', none: '无记录' },
    usageAsks: '联网显示实时用量',
    usagePlans: {
      hermes: {
        line: '联网显示 Kimi 用量',
      },
      muse: {
        line: '显示 Muse 用量',
        tip: '联网，需登录 muse.ai',
      },
    },
    connect: '连接',
  },
  'zh-TW': {
    enter: '去聽牠們',
    apps: '這台電腦上的 App',
    state: (name, on) => `${name}，${on ? '已連接' : '未連接'}`,
    replies: 'Agent 回覆',
    usageHere: '顯示本機用量',
    read: { grok: { replies: 'Grok Bot 回覆', usageHere: '顯示 Grok Bot 用量' }, muse: { replies: '主要聊天室、名字和頭像' } },
    places: { grok: 'Grok Bot', build: 'Grok Build (Cursor)', claude: 'Agent 回覆', duet: '包含 Duet 和 Projects', needs: '需要 Mac 版 App', none: '沒有紀錄' },
    usageAsks: '連網顯示即時用量',
    usagePlans: {
      hermes: {
        line: '連網顯示 Kimi 用量',
      },
      muse: {
        line: '顯示 Muse 用量',
        tip: '連網，需登入 muse.ai',
      },
    },
    connect: '連接',
  },
  en: {
    enter: 'Hear them',
    apps: 'The apps on this computer',
    state: (name, on) => `${name}, ${on ? 'connected' : 'not connected'}`,
    replies: 'Agent replies',
    usageHere: 'Show local usage',
    read: { grok: { replies: 'Grok Bot replies', usageHere: 'Show Grok Bot usage' }, muse: { replies: 'Main chat, name and picture' } },
    places: { grok: 'Grok Bot', build: 'Grok Build (Cursor)', claude: 'Agent replies', duet: 'Include Duet and Projects', needs: 'Needs its Mac app', none: 'No records' },
    usageAsks: 'Show live usage, online',
    usagePlans: {
      hermes: {
        line: 'Show Kimi usage, online',
      },
      muse: {
        line: 'Show Muse usage',
        tip: 'Online, requires a muse.ai sign-in',
      },
    },
    connect: 'Connect',
  },
  de: {
    enter: 'Hör ihnen zu',
    apps: 'Die Apps auf diesem Computer',
    state: (name, on) => `${name}, ${on ? 'verbunden' : 'nicht verbunden'}`,
    replies: 'Antworten der Agenten',
    usageHere: 'Lokale Nutzung anzeigen',
    read: { grok: { replies: 'Antworten von Grok Bot', usageHere: 'Nutzung von Grok Bot anzeigen' }, muse: { replies: 'Hauptchat, Name und Bild' } },
    places: { grok: 'Grok Bot', build: 'Grok Build (Cursor)', claude: 'Antworten der Agenten', duet: 'Mit Duet und Projekten', needs: 'Benötigt die Mac-App', none: 'Keine Daten' },
    usageAsks: 'Aktuelle Nutzung online anzeigen',
    usagePlans: {
      hermes: {
        line: 'Kimi-Nutzung online anzeigen',
      },
      muse: {
        line: 'Muse-Nutzung anzeigen',
        tip: 'Online, erfordert Anmeldung bei muse.ai',
      },
    },
    connect: 'Verbinden',
  },
};

export const textsFor = (language) => TEXTS[language] ?? TEXTS.en;
