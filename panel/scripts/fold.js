// Folding the panel into its compact row and opening it again, and Clawd's coming and going on
// the top edge. What the panel does on the way from one to the other is in fold-move.js.

import { replay } from './dom.js';
import { begin, carryOut, rest } from './fold-move.js';
import { shownApps } from './model/inbox.js';

/** What a press on the panel changes in what it shows. */
const SHOWN = ['view', 'app', 'keys', 'openReply', 'openUsage', 'openTone'];

/** The last time each panel was folded or opened. */
const latest = new WeakMap();

/** Clawd stands on the open panel's top edge, where the user wants it there: the folded panel is left bare. */
const stands = (state) => state.settings.perch && !state.ui.compact;

/** Clawd stands on the top edge or is away; when that has just changed it climbs up or ducks down. */
export function standOrDuck(perch, state, before) {
  const up = stands(state);
  perch.classList.toggle('away', !up);
  if (!before || stands(before) === up) return;
  perch.classList.remove('climbs', 'ducks');
  replay(perch, up ? 'climbs' : 'ducks');
}

function fold({ shell, bar, fold: body, name }, state) {
  const small = state.ui.compact;
  // With no app connected the row has nothing to tell, and the name stays.
  const tells = small && shownApps(state).length > 0;
  const barShut = small || state.ui.view === 'setup';
  bar.classList.toggle('shut', barShut);
  bar.inert = barShut;
  body.classList.toggle('shut', small);
  body.inert = small;
  shell.classList.toggle('small', small);
  shell.classList.toggle('tells', tells);
  name.inert = tells;
}

/**
 * Fold the app bar and the views away for the compact panel, or open them again. `parts` are the shell, the dock it hangs in,
 * its header (`rail`), the row (`tally`), the app bar, the body and the name. `still` says that nothing is to move. `move`
 * moves the panel from one shape into the other. Whoever presses something while it still turns finds it at rest. When the
 * folded panel's window keys have just been spread or gathered it gives a little, as a thing does that has taken weight.
 */
export function foldAway(parts, state, before, still = false, move = { begin, carryOut, rest }) {
  const { shell, dock } = parts;
  const small = state.ui.compact;
  const turned = Boolean(before) && before.ui.compact !== small;
  if (!small) dock.classList.remove('give');
  if (!turned || still) {
    if (before && !turned && SHOWN.some((name) => state.ui[name] !== before.ui[name])) move.rest(parts);
    fold(parts, state);
    if (!turned && before && small && before.ui.keys !== state.ui.keys) replay(dock, 'give');
    return;
  }
  const begun = move.begin(parts, small);
  // From here to the end the script moves everything, and the styles nothing.
  shell.classList.add('turning');
  fold(parts, state);
  latest.set(shell, begun);
  // The rest of the page is drawn after this: only then is it known what the panel holds in its new shape.
  queueMicrotask(() => { if (latest.get(shell) === begun) move.carryOut(parts, small, begun); });
}
