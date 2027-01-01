// The apps the first run offers, and how near each one stands: the everyday three in front, and the others behind them.

export const TIERS = [['claude', 'gpt', 'ag'], ['grok', 'hermes', 'muse']];
/** The name each app is called by on this page. */
export const LABELS = { claude: 'Claude Code', gpt: 'ChatGPT', ag: 'Antigravity', grok: 'Grok', hermes: 'Hermes', muse: 'Muse' };
/** The apps that stand under the name of another, by whose, and then what the two are called together and each beside the other. */
const WITHIN = { duet: 'claude', build: 'grok' };
const FAMILY = { claude: 'Claude', grok: 'Grok' };
export const PLACES = { claude: 'Claude Code', duet: 'Duet', grok: 'Grok Bot', build: 'Grok Build' };
/** How an app's usage is had: from what it leaves on this computer, by asking its vendor's own tool, or both. */
const ROUTES = ['here', 'asks', 'both'];

const text = (value) => (typeof value === 'string' ? value : '');

/**
 * What the window handed over, checked and put in order: each app with its `label`, its `tier` (0 is nearest), whether it is
 * connected, how its usage is had (`usage`, or null) and whether it may ask its vendor (`asking`). An app the
 * window did not offer is not there, and neither is one this page does not know. One that stands under the name of another
 * follows it and names it in `within`; one that is only listed beside that other, with no records here, is `missing`.
 */
export function arrange(given) {
  const offered = (Array.isArray(given) ? given : []).filter((app) => app !== null && typeof app === 'object' && typeof app.id === 'string');
  const find = (id) => offered.find((entry) => entry.id === id);
  const members = (id) => [id, ...Object.keys(WITHIN).filter((other) => WITHIN[other] === id && find(other))];
  return TIERS.flatMap((ids, tier) => ids.filter(find).flatMap(members).map((id, at, all) => {
    const app = find(id);
    const usage = ROUTES.includes(app.usage) ? app.usage : null;
    const asks = usage === 'asks' || usage === 'both';
    const label = FAMILY[id] && all.some((other) => WITHIN[other] === id) ? FAMILY[id] : LABELS[id] ?? PLACES[id];
    return { id, name: text(app.name) || id, label, connected: app.connected === true, usage, asking: asks && app.asking === true, tier, within: WITHIN[id] ?? null, missing: app.missing === true };
  }));
}

/** The apps that stand under the name of the one with `id`, that one first. */
export const inFamily = (apps, id) => apps.filter((app) => (app.within ?? app.id) === id);

/** `apps` with some fields of one of them replaced. */
export const withApp = (apps, id, fields) => apps.map((app) => (app.id === id ? { ...app, ...fields } : app));

export const anyConnected = (apps) => apps.some((app) => app.connected);

/** The line that lets an app ask its vendor, as its leave opens: on, and settled, when the app may already ask. */
export const asksLine = (app) => ({ on: app.asking === true, settled: app.asking === true });

/**
 * That line after a press. Before the app is connected it is a choice that can be taken back. On a connected
 * app switching it on is the leave itself, so from then on it is settled: it stays on, and only disconnecting
 * the app takes it back.
 */
export function pressed(line, connected) {
  if (line.settled) return line;
  return { on: !line.on, settled: connected && !line.on };
}
