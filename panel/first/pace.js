// When each line of the poem is said. Times are in ms from the moment the reciting starts. A line arrives a
// character at a time, at about the pace of speech; the spaces it is set in from the margin are simply there.

/** Characters a second for a line, for the title and for the closing line; then the silences, in ms. */
export const PACE = { line: 46, title: 6, close: 24, open: 700, breath: 110, stanza: 760, apart: 1700 };
/** A line set this far from the margin, alone in its stanza, stands apart: the poem turns on it. */
const FAR = 20;

const indent = (text) => text.length - text.trimStart().length;
/** Whether a stanza is one line of the poem set far from the margin. */
export const isApart = (parts, stanza) => {
  const own = parts.filter((part) => part.stanza === stanza);
  return own.length === 1 && own[0].kind === 'line' && indent(own[0].text) >= FAR;
};

function silence(parts, at, pace) {
  if (at === 0) return pace.open;
  const [part, before] = [parts[at], parts[at - 1]];
  if (!part.first) return pace.breath;
  const turning = part.kind !== before.kind || isApart(parts, part.stanza) || isApart(parts, before.stanza);
  return turning ? pace.apart : pace.stanza;
}

/** For every line, when it starts to arrive (`at`) and how long that takes (`takes`). */
export function score(parts, pace = PACE) {
  const closing = parts.findLastIndex((part) => part.kind === 'line');
  let clock = 0;
  return parts.map((part, at) => {
    const speed = part.kind === 'title' ? pace.title : at === closing ? pace.close : pace.line;
    const takes = Math.round(part.text.trimStart().length / speed * 1000);
    const start = clock + silence(parts, at, pace);
    clock = start + takes;
    return { at: start, takes };
  });
}

/** The moment the last line has been said. */
export const whole = (times) => (times.length ? times.at(-1).at + times.at(-1).takes : 0);

/** How many characters of a line have been said at `time`. */
export function arrived(text, { at, takes }, time) {
  if (time < at) return 0;
  const lead = indent(text);
  const share = takes ? Math.min(1, (time - at) / takes) : 1;
  return lead + Math.floor(share * (text.length - lead));
}

/** The moment the stanza after the one being said at `time` starts, or the end of the poem. */
export function next(parts, times, time) {
  const coming = times.findIndex((entry, at) => entry.at > time && parts[at].first);
  return coming < 0 ? whole(times) : times[coming].at;
}

/**
 * The hold on the poem's last line before the page opens. `rest(ms)` lasts `ms`; `cut(ms)` says the poem was gone
 * past: a hold in progress then ends after `ms` at most, and one that has not begun lasts no longer than that.
 */
export function holding() {
  let [end, most] = [() => {}, Infinity];
  return {
    rest: (ms) => new Promise((resolve) => {
      end = resolve;
      setTimeout(resolve, Math.min(ms, most));
    }),
    cut(ms) {
      most = ms;
      setTimeout(() => end(), ms);
    },
  };
}
