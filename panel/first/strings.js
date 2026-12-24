// The few words the first run itself says, in each language the panel speaks. The poem is shown as it was written.

export const TEXTS = {
  'zh-CN': {
    skip: '跳过',
    later: '先不连接',
    enter: '去听它们',
    apps: '这台电脑上的应用',
    state: (name, on) => `${name}，${on ? '已连接' : '未连接'}`,
    replies: '读它留在这台电脑上的回复',
    repliesTip: '只在这台电脑上读。不上传，也不碰它的登录信息。',
    usageHere: '读它记在这台电脑上的用量',
    usageHereTip: '同样只读本机的记录，不联网。',
    read: { claude: { replies: '读它留在这台电脑上的回复和步骤' }, grok: { replies: '读 Grok Bot 留在这台电脑上的回复', usageHere: '读 Grok Bot 记在这台电脑上的用量' } },
    usageAsks: '向它厂商自己的工具询问用量',
    usageAsksTip: '这一项会联网：由厂商自己的工具去问，面板每次启动、收到新回复、你来看用量页或点刷新时问一次，平时大约每五分钟一次。不打开就不问；断开应用时一起收回。',
    usagePlans: {
      hermes: {
        line: '请 hermes 去问 Kimi 套餐的用量',
        tip: '这一项会联网：hermes 用它自己存着的密钥去问 Kimi。问到的是整个套餐的用量，和你共用这个套餐的人也算在内。面板每次启动、收到新回复、你来看用量页或点刷新时问一次，平时大约每五分钟一次。不打开就不问；断开应用时一起收回。',
      },
    },
    connect: '连接',
    disconnect: '断开',
  },
  en: {
    skip: 'Skip',
    later: 'Not now',
    enter: 'Hear them',
    apps: 'The apps on this computer',
    state: (name, on) => `${name}, ${on ? 'connected' : 'not connected'}`,
    replies: 'Read the replies it leaves on this computer',
    repliesTip: 'Read on this computer only. Nothing is sent anywhere, and its login is not touched.',
    usageHere: 'Read the usage it records on this computer',
    usageHereTip: 'Also read from this computer only, without the network.',
    read: { claude: { replies: 'Read the replies and steps it leaves on this computer' }, grok: { replies: 'Read the replies Grok Bot leaves on this computer', usageHere: 'Read the usage Grok Bot records on this computer' } },
    usageAsks: 'Ask its vendor\'s own tool for the usage',
    usageAsksTip: 'This line uses the network: the vendor\'s own tool asks when the panel starts, after a new reply, when you look at the usage view or refresh it, and otherwise about every five minutes. Left off, nothing is asked; disconnecting the app takes it back.',
    usagePlans: {
      hermes: {
        line: 'Have hermes ask for the usage of a Kimi plan',
        tip: 'This line uses the network: hermes asks Kimi, with the key it keeps for itself. The figures are those of the whole plan, so they include whoever shares it with you. It asks when the panel starts, after a new reply, when you look at the usage view or refresh it, and otherwise about every five minutes. Left off, nothing is asked; disconnecting the app takes it back.',
      },
    },
    connect: 'Connect',
    disconnect: 'Disconnect',
  },
  de: {
    skip: 'Überspringen',
    later: 'Jetzt nicht',
    enter: 'Ihnen zuhören',
    apps: 'Die Apps auf diesem Computer',
    state: (name, on) => `${name}, ${on ? 'verbunden' : 'nicht verbunden'}`,
    replies: 'Die Antworten lesen, die es auf diesem Computer hinterlässt',
    repliesTip: 'Nur auf diesem Computer gelesen. Nichts wird versendet, die Anmeldung bleibt unberührt.',
    usageHere: 'Die Nutzung lesen, die es auf diesem Computer festhält',
    usageHereTip: 'Ebenfalls nur von diesem Computer gelesen, ohne Netzwerk.',
    read: { claude: { replies: 'Die Antworten und Schritte lesen, die es auf diesem Computer hinterlässt' }, grok: { replies: 'Die Antworten lesen, die Grok Bot auf diesem Computer hinterlässt', usageHere: 'Die Nutzung lesen, die Grok Bot auf diesem Computer festhält' } },
    usageAsks: 'Das eigene Werkzeug des Anbieters nach der Nutzung fragen',
    usageAsksTip: 'Diese Zeile nutzt das Netzwerk: Das Werkzeug des Anbieters fragt beim Start des Panels, nach einer neuen Antwort, wenn du die Nutzungsansicht ansiehst oder aktualisierst, und sonst etwa alle fünf Minuten. Ausgeschaltet wird nichts gefragt; mit dem Trennen der App endet es.',
    usagePlans: {
      hermes: {
        line: 'hermes nach der Nutzung eines Kimi-Plans fragen lassen',
        tip: 'Diese Zeile nutzt das Netzwerk: hermes fragt Kimi, mit dem Schlüssel, den es selbst aufbewahrt. Die Werte gelten für den ganzen Plan, also auch für alle, die ihn mit dir teilen. Gefragt wird beim Start des Panels, nach einer neuen Antwort, wenn du die Nutzungsansicht ansiehst oder aktualisierst, und sonst etwa alle fünf Minuten. Ausgeschaltet wird nichts gefragt; mit dem Trennen der App endet es.',
      },
    },
    connect: 'Verbinden',
    disconnect: 'Trennen',
  },
};

export const textsFor = (language) => TEXTS[language] ?? TEXTS.en;
