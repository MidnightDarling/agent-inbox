// The apps the first run offers, and how near each one stands: the everyday three in front, two more behind
// them, and the two that are carried along at the back.

export const TIERS = [['claude', 'gpt', 'ag'], ['grok', 'hermes'], ['kimi', 'zcode']];
/** The name each app is called by on this page, as Alice wrote them down. */
export const LABELS = { claude: 'Claude Code', gpt: 'ChatGPT', ag: 'Antigravity', grok: 'Grok', hermes: 'Hermes', kimi: 'Kimi', zcode: 'Zcode' };
/** How an app's usage is had: from what it leaves on this computer, or by asking its vendor's own tool. */
const ROUTES = ['here', 'asks'];

const text = (value) => (typeof value === 'string' ? value : '');

/**
 * What the window handed over, checked and put in order: each app with its `label`, its `tier` (0 is nearest), whether it is
 * connected, how its usage is had (`usage`, or null) and whether it may ask its vendor (`asking`). An app the
 * window did not offer is not there, and neither is one this page does not know.
 */
export function arrange(given) {
  const offered = (Array.isArray(given) ? given : []).filter((app) => app !== null && typeof app === 'object' && typeof app.id === 'string');
  return TIERS.flatMap((ids, tier) => ids.flatMap((id) => {
    const app = offered.find((entry) => entry.id === id);
    if (!app) return [];
    const usage = ROUTES.includes(app.usage) ? app.usage : null;
    return [{ id, name: text(app.name) || id, label: LABELS[id], connected: app.connected === true, usage, asking: usage === 'asks' && app.asking === true, tier }];
  }));
}

/** `apps` with some fields of one of them replaced. */
export const withApp = (apps, id, fields) => apps.map((app) => (app.id === id ? { ...app, ...fields } : app));

export const anyConnected = (apps) => apps.some((app) => app.connected);
