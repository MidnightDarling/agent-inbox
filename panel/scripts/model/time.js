// Turning moments and lengths of time into the fewest words. Everything here is given the
// current time instead of asking for it, so the same input always gives the same words.

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86400;

/** How long ago something happened: now, minutes, hours, yesterday, then days. */
export function ago(seconds, words) {
  if (!(seconds >= MINUTE)) return words.justNow;
  if (seconds < HOUR) return words.minutes(Math.floor(seconds / MINUTE));
  if (seconds < DAY) return words.hours(Math.floor(seconds / HOUR));
  if (seconds < 2 * DAY) return words.yesterday;
  return words.days(Math.floor(seconds / DAY));
}

/** A length of time given in hours, rounded to the unit a person would say it in. */
export function span(hours, words) {
  if (hours < 1) return words.minutes(Math.max(1, Math.round(hours * 60)));
  if (hours < 48) return words.hours(Math.round(hours));
  return words.days(Math.round(hours / 24));
}

/** "Resets in ...": hours and minutes within two days, whole days beyond. */
export function countdown(seconds, words) {
  const left = Math.max(0, seconds);
  if (left >= 2 * DAY) return words.resetsInDays(Math.round(left / DAY));
  const minutes = Math.max(1, Math.round(left / MINUTE));
  return words.resetsIn(Math.floor(minutes / 60), minutes % 60);
}

const formatters = new Map();

function formatter(language, options) {
  const key = language + JSON.stringify(options);
  if (!formatters.has(key)) formatters.set(key, new Intl.DateTimeFormat(language, options));
  return formatters.get(key);
}

/**
 * The moment a window resets, as a person would look for it on a clock or a calendar: the
 * time within a day, the weekday and time within six days, the date beyond. Times are in seconds.
 */
export function clock(resetsAt, now, language) {
  const when = new Date(resetsAt * 1000);
  const away = resetsAt - now;
  const time = formatter(language, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(when);
  if (away < DAY) return time;
  // Six days, not seven: the same weekday a week from now would read as today.
  if (away < 6 * DAY) return `${formatter(language, { weekday: 'short' }).format(when)} ${time}`;
  return formatter(language, { month: 'short', day: 'numeric' }).format(when);
}
