// Keeping the settings. Another panel may have changed them since this page was given them, so
// the page never sends its whole set back: it names only what was changed here, and then shows
// what the window says is kept. What another panel changed comes with a snapshot. Everything
// needed from outside is passed in, so the rules here can be checked on their own.

const SINGLE = ['language', 'motion', 'recent', 'startup', 'sync', 'hideRead', 'keepAsked', 'wake', 'perch', 'clear', 'updates', 'sound', 'volume'];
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
 * there; `after` is told of each save what was sent and whether it was kept, once the page shows
 * what is true. `given` takes the settings a snapshot brought; until the first ones nothing is sent.
 *
 * Snapshots and answers come by different ways, so one made before a save can arrive after its
 * answer. The window numbers the settings (`revision`), and a set older than the known one is
 * left out. While a save is on its way a snapshot's settings wait for the answer.
 */
export function settingsKeeper({ save, current, show, after = () => {} }) {
  let known = null;
  let busy = false;
  let again = false;
  let waiting = null;

  /** Go by `settings` from now on. What was changed on the page since it showed `base` stays there. */
  function goBy(settings, base) {
    known = settings;
    const next = applied(known, changes(base, current()));
    if (!none(changes(current(), next))) show(next);
  }

  function take(settings) {
    if (settings.revision >= known.revision) goBy(settings, known);
  }

  function takeWaiting() {
    const settings = waiting;
    waiting = null;
    if (settings) take(settings);
  }

  async function once() {
    const sent = current();
    const made = changes(known, sent);
    if (none(made)) return;
    const kept = await save(made);
    // What could not be kept is taken back on the page. Left there, it would look as if it had been done, and sent
    // with a later change it could undo what another panel decided meanwhile.
    // What was changed on the page meanwhile is sent in its turn.
    const held = kept !== null && typeof kept === 'object';
    goBy(held ? kept : known, sent);
    // Taken back without a word it would only look as if the press had not landed: whoever shows the page is told.
    after(made, held);
  }

  return {
    given(settings) {
      if (known === null) known = settings;
      else if (!busy) take(settings);
      else if (waiting === null || settings.revision >= waiting.revision) waiting = settings;
    },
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
          takeWaiting();
        }
      } finally {
        busy = false;
      }
    },
  };
}
