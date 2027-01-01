// The way an agent went to a reply, or is going: what the window hands over of it, taken in with care, and what of it is
// shown in which words. Nothing here touches the page.

const KINDS = ['past', 'here', 'ahead'];
const DOES = ['read', 'edit', 'run', 'look', 'web', 'ask', 'use', 'work', 'wait', 'action'];
/** What the ids of those at work begin with: they are no replies, and no history holds them. */
const LIVE = 'live:';
const BADGES = new Set(['claude', 'gpt', 'gemini', 'grok', 'glm', 'kimi', 'deepseek', 'muse', 'composer']);

const isRecord = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const list = (value) => (Array.isArray(value) ? value.filter(isRecord) : []);
const text = (value) => (typeof value === 'string' ? value : '');
const amount = (value) => (Number.isFinite(value) && value > 0 ? value : 0);
const whole = (value) => Math.round(amount(value));

const step = (raw) => ({ does: DOES.includes(raw.does) ? raw.does : 'use', what: text(raw.what), count: whole(raw.count), more: whole(raw.more), less: whole(raw.less), bad: raw.bad === true, took: amount(raw.took),
  running: typeof raw.running === 'boolean' ? raw.running : null, termination: ['canceled', 'stopped'].includes(raw.termination) ? raw.termination : null,
  exitCode: Number.isSafeInteger(raw.exitCode) ? raw.exitCode : null, batch: raw.batch === true });
const stage = (raw) => ({ ...step(raw), kind: KINDS.includes(raw.kind) ? raw.kind : 'past', said: text(raw.said), skipped: raw.skipped === true, deeds: list(raw.deeds).map(step) });

/** A way as the window tells it, or null where there is none to show. Of some replies only the model and the time are known. */
export function wayOf(raw) {
  if (!isRecord(raw)) return null;
  const stages = list(raw.stages).map(stage);
  if (!stages.length && !text(raw.model)) return null;
  const badge = BADGES.has(raw.badge) ? raw.badge : null;
  return { model: text(raw.model), badge, calls: whole(raw.calls), earlier: whole(raw.earlier), took: Number.isFinite(raw.took) ? amount(raw.took) : null, began: amount(raw.began), waits: raw.waits === true, stages, tools: list(raw.tools).map(step) };
}

/** Which of an app's agents is at work, by its name. Its face comes with its replies (`lineOf`). */
const agentOf = (raw) => (isRecord(raw) && text(raw.name) ? { name: raw.name, route: '', inverse: false, face: null } : null);

/** Those at work, as the window tells of them. */
export const workingOf = (raw) => list(raw)
  .map((one) => ({ id: text(one.id), app: text(one.app), thread: text(one.thread) || null, title: text(one.title), at: one.at, agent: agentOf(one.agent), way: wayOf(one.work) }))
  .filter((one) => one.id.startsWith(LIVE) && one.app && Number.isFinite(one.at) && one.way?.stages.length);

export const isLive = (id) => typeof id === 'string' && id.startsWith(LIVE);

/**
 * One at work in the shape of a reply, so that it has its line in its conversation. It has said nothing yet, and nothing of it is
 * unread. Its time is when it began: by that of its last step it would change its place with every one. The face of its agent, or
 * the head of the bot, is found among the `replies`: a picture is too large to be told again with every step.
 */
export function lineOf({ id, app, thread, title, agent = null, way }, replies = []) {
  const known = agent && replies.find((reply) => reply.app === app && reply.agent?.name === agent.name)?.agent;
  const bot = replies.find((reply) => reply.app === app && reply.bot && reply.thread === thread)?.bot ?? null;
  return { id, app, thread, title, at: way.began, way, live: true, unread: false, body: '', full: null, agent: known || agent, bot, question: way.waits };
}

const called = ({ said, does, count, what }, words, now) => {
  if (said) return said;
  const tense = words[now ? 'does' : 'did'];
  if (does === 'action') return Object.hasOwn(words.verbs, what) ? words.verbs[what][now ? 0 : 1] : tense.use(count, '');
  return tense[does](count, what);
};

/** What stands at the end of a line: that it failed, what it changed, or how long it took. What is under way has taken no time yet. */
function aside({ bad, more, less, took, termination, exitCode }, words, now) {
  const duration = !now && took >= 1 ? words.took(took) : '';
  if (termination || exitCode) return [termination ? words[termination] : words.exitFailure(exitCode), duration].filter(Boolean).join(' · ');
  if (bad) return words.failed;
  if (more || less) return `+${more} \u2212${less}`;
  return duration;
}

/** What the agent is doing now, in a few words. */
export function doing(way, words) {
  if (way.waits) return words.does.wait();
  const at = way.stages.find((one) => one.kind === 'here') ?? way.stages.at(-1);
  if (!at.said && at.deeds.length) {
    const latest = at.deeds.at(-1);
    return called(latest, words, latest.running);
  }
  return called(at, words, true);
}

/** The line that says who went the way, how much was done on it and how long it took. */
export const summed = (way, words) => [way.model, way.calls ? words.actions(way.calls) : '', way.took === null ? '' : words.took(way.took)].filter(Boolean).join(' · ');

/** The newest recorded action may already have finished, or more than one may be running. */
export function toolLine(deed, words, last = false) {
  const now = deed.running ?? last;
  const namedCommand = deed.running && deed.does === 'run' && deed.what;
  const note = namedCommand ? words.now : aside(deed, words, now);
  const sharedTime = deed.batch && !now && !deed.bad && !deed.more && !deed.less && note;
  return { label: called(deed, words, now), note: sharedTime ? words.batch + ' · ' + note : note };
}

/** The lines of a way from the top: `kind` is that of its stage, `deed` for what is done in the stage it is at, or `earlier`. */
export function linesOf(way, words) {
  const stages = way.stages.flatMap((one) => {
    const now = one.kind === 'here';
    const last = one.deeds.length - 1;
    const label = !one.said && one.deeds.length ? words.tools : called(one, words, now);
    const note = one.skipped ? words.skipped : one.kind === 'ahead' ? '' : aside(one, words, now);
    return [{ kind: one.kind, label, note },
      ...one.deeds.map((deed, at) => ({ kind: 'deed', ...toolLine(deed, words, at === last), last: at === last }))];
  });
  return way.earlier ? [{ kind: 'earlier', label: words.earlier(way.earlier), note: '' }, ...stages] : stages;
}

/** How many things were done between two looks at one way. A way that has just begun, or is another one, counts none. */
export const since = (way, before) => (before && before.began === way.began ? Math.max(0, way.calls - before.calls) : 0);
