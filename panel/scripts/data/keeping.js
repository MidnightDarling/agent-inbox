// Keeping the settings. Another panel may have changed them since this page was given them, so
// the page never sends its whole set back: it names only what was changed here, and then shows
// what the window says is kept. Everything needed from outside is passed in, so the rules here
// can be checked on their own.

const SINGLE = ['language', 'motion', 'startup', 'sync', 'wake', 'sound', 'volume'];
/** The settings that hold one value for each app. */
const PER_APP = ['tones', 'hidden'];

/** The entries of `after` that differ from `before`; one that is no longer there is null. */
function entries(before, after) {
  const names = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  return Object.fromEntries(names.filter((name) => before[name] !== after[name]).map((name) => [name, after[name] ?? null]));
}

/** What has to be changed in the settings `before` to make them `after`; empty when nothing has. */
export function changes(before, after) {
  const single = SINGLE.filter((name) => before[name] !== after[name]).map((name) => [name, after[name]]);
  const perApp = PER_APP.map((name) => [name, entries(before[name], after[name])]).filter(([, made]) => Object.keys(made).length > 0);
  return Object.fromEntries([...single, ...perApp]);
}

/** A copy of `settings` with such changes made to it. */
export function applied(settings, made) {
  const perApp = PER_APP.filter((name) => made[name]).map((name) => [name, Object.fromEntries(
    Object.entries({ ...settings[name], ...made[name] }).filter(([, value]) => value !== null),
  )]);
  return { ...settings, ...made, ...Object.fromEntries(perApp) };
}

const none = (made) => Object.keys(made).length === 0;

/**
 * Keeps the settings in step with the window. `save` hands it changes and answers the settings
 * as they are kept now, or false; `current` gives the settings on the page; `show` puts others
 * there. `given` takes the settings the window last gave; until then nothing is sent.
 */
export function settingsKeeper({ save, current, show }) {
  let known = null;
  let busy = false;
  let again = false;

  async function once() {
    const sent = current();
    const made = changes(known, sent);
    if (none(made)) return;
    const kept = await save(made);
    // What could not be kept is taken back on the page. Left there, it would look as if it had been done, and sent
    // with a later change it could undo what another panel decided meanwhile.
    if (kept !== null && typeof kept === 'object') known = kept;
    // What was changed on the page meanwhile stays there, and is sent in its turn.
    const next = applied(known, changes(sent, current()));
    if (!none(changes(current(), next))) show(next);
  }

  return {
    given(settings) { known = settings; },
    /** Send what was changed. One request at a time: two could arrive in the wrong order. */
    async keep() {
      if (known === null) return;
      again = true;
      if (busy) return;
      busy = true;
      try {
        while (again) {
          again = false;
          await once();
        }
      } finally {
        busy = false;
      }
    },
  };
}
