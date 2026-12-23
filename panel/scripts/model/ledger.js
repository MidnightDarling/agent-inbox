// What an app did on this computer in the last days, worked out for the usage view: who took the tokens, and with
// which model. These are sums over the app's own records. They are no allowance, and none is told as a share of one.
//
// Every share is one of the tokens by day, which leave out what was read again from a cache: those stand beside it. Only
// what the models read (`in`) counts that, too, for it is what the part from the cache is a part of.

/** The most lines the models get. Where there are more models, the last line sums up the others. */
const LINES = 5;

const isRecord = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const whole = (value) => (Number.isFinite(value) && value > 0 ? value : 0);

/** What some steps took. `given` is all that the models were given to read, `cached` the part of it from their cache. */
function took(raw) {
  const from = isRecord(raw) ? raw : {};
  const given = whole(from.in);
  return { talks: whole(from.conversations), steps: whole(from.steps), given, cached: Math.min(given, whole(from.cached)), out: whole(from.out) };
}

/** The tokens as the days count them. */
const used = (sum) => sum.given - sum.cached + sum.out;
const together = (sums) => sums.reduce((all, sum) => ({ given: all.given + sum.given, cached: all.cached + sum.cached, out: all.out + sum.out }), took(null));
const fromCache = (sum) => (sum.given ? Math.round((100 * sum.cached) / sum.given) : 0);

/** What each of `sums` used of what they all did, in whole percents that make a hundred: what rounding down leaves over goes to those that lost most by it. */
function shares(sums) {
  const sizes = sums.map(used);
  const all = sizes.reduce((sum, size) => sum + size, 0);
  if (!all) return sizes;
  const exact = sizes.map((size) => (100 * size) / all);
  const left = 100 - exact.reduce((sum, percent) => sum + Math.floor(percent), 0);
  const lost = exact.map((percent, at) => [percent % 1, at]).sort(([a], [b]) => b - a).slice(0, left).map(([, at]) => at);
  return exact.map((percent, at) => Math.floor(percent) + (lost.includes(at) ? 1 : 0));
}

/** Whether an app's entry tells what was done on this computer. */
export const hasLedger = (entry) => isRecord(entry?.ledger) && took(entry.ledger).steps > 0;

/**
 * The table: everything together, then each model with its share, the one that used most first, and last what the app
 * took to compact conversations (`compacting`), whose records name no model. A line that is alone is everything.
 */
function lines(all, given, compacting, words, short) {
  const line = (sum) => ({
    name: sum.name, in: short.format(sum.given), out: short.format(sum.out), cached: sum.given ? `${fromCache(sum)}%` : '—', ...(sum.tip ? { tip: sum.tip } : {}),
  });
  const models = (Array.isArray(given) ? given : [])
    .map((raw) => ({ ...took(raw), name: typeof raw?.name === 'string' && raw.name ? raw.name : words.unnamedModel }))
    .filter((model) => model.steps);
  const fit = models.length > LINES ? models.slice(0, LINES - 1) : models;
  const rest = models.slice(fit.length);
  const itself = { ...took(compacting), name: words.compacting, tip: words.compactingTip };
  const shown = [...fit, ...(rest.length ? [{ ...together(rest), name: words.moreModels(rest.length) }] : []), ...(itself.steps ? [itself] : [])];
  const percents = shares(shown);
  return [
    ...(shown.length === 1 ? [] : [{ ...line({ ...all, name: words.allModels }), share: '', sum: true }]),
    ...shown.map((sum, at) => ({ ...line(sum), share: `${percents[at]}%` })),
  ];
}

/** The conversations of the user's and the rest, each with how many they are and what they used. One that did nothing is left out. */
function kinds(parts, words, short) {
  const both = [['own', words.talks], ['others', words.helpers]]
    .map(([name, label]) => ({ ...took(parts?.[name]), label }))
    .filter((part) => part.steps);
  const percents = shares(both);
  return both.map((part, at) => ({ label: `${part.label} ×${part.talks}`, amount: words.tokens(short.format(used(part))), percent: percents[at] }));
}

/**
 * What the ledger shows, ready to draw: its `title` and how much was done (`note`), the two `kinds` of conversations
 * where there are both, the `lines` of the table, how much of what the models read came from their cache (`hits`, in
 * percent), and whether the figures by day are only close (`spread`).
 */
export function ledger(raw, words, language) {
  const all = took(raw);
  const short = new Intl.NumberFormat(language, { notation: 'compact', maximumFractionDigits: 1 });
  const found = kinds(raw.parts, words, short);
  return {
    title: words.ledger,
    // One kind alone needs no comparison: it is named beside the steps.
    note: [...(found.length === 1 ? [found[0].label] : []), words.steps(all.steps, new Intl.NumberFormat(language).format(all.steps))].join(' · '),
    kinds: found.length > 1 ? found : [],
    lines: lines(all, raw.models, raw.compacting, words, short),
    hits: fromCache(all),
    // Where an app keeps one sum for a whole conversation, one that ran over several days had to be shared out among them.
    spread: raw.spread === true,
  };
}
