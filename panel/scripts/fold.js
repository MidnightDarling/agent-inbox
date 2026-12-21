// Folding the panel into its compact row and opening it again, and Clawd's coming and going on
// the top edge. The row is only as wide as what it holds, so the panel glides to its new width.

import { replay } from './dom.js';
import { shownApps } from './model/inbox.js';

/**
 * How the panel glides sideways, as its parts do in the styles. Folding starts slowly and then lets go
 * (`--inout` there); opening answers at once (`--out`).
 */
const GLIDE = {
  fold: { duration: 520, easing: 'cubic-bezier(.65, 0, .35, 1)' },
  open: { duration: 450, easing: 'cubic-bezier(.16, 1, .3, 1)' },
};

/** The glide each panel is on, if it has not ended. */
const gliding = new WeakMap();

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

/**
 * How much narrower `panel` will be, in px, once the widths that have just begun to change inside it
 * have changed. The window keys are still as wide as the pointer made them when the panel is folded
 * with one of them, and shrink back to lights while it glides: measured as it stands in that moment
 * the panel is too wide by that much, and would drop to its real width when the glide ends.
 */
function yetToShrink(panel) {
  // Only the window keys: a badge's digits change width too, but a badge lies on its figure and takes no room in the row.
  return panel.getAnimations({ subtree: true })
    .filter((moving) => moving.transitionProperty === 'width' && moving.effect.target.classList.contains('light'))
    .reduce((sum, moving) => {
      const [from, to] = moving.effect.getKeyframes().map((frame) => parseFloat(frame.width));
      return sum + (from - to);
    }, 0);
}

/** Play one of the dock's two small movements; the other, if it is still on the dock, makes way. */
function breathe(dock, movement) {
  dock.classList.remove('settle', 'give');
  replay(dock, movement);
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
 * Fold the app bar and the views away for the compact panel, or open them again. `parts` are the
 * shell, the dock it hangs in, the app bar, the body and the name. When the panel has just been
 * folded or opened it glides from the width it had to the width it has now, unless `still` says
 * that nothing is to move, and once folded it settles. When the folded panel's window keys have
 * just been spread or gathered it gives a little, as a thing does that has taken weight.
 */
export function foldAway(parts, state, before, still = false) {
  const { shell, dock } = parts;
  const turned = Boolean(before) && before.ui.compact !== state.ui.compact;
  const from = turned ? shell.offsetWidth : 0;
  // A glide still under way holds the panel's width: called off only now, so that the new one begins where the panel is,
  // and before the new width is measured, which would otherwise be the width the old glide has just reached.
  if (turned) gliding.get(shell)?.cancel();
  fold(parts, state);
  if (!state.ui.compact) dock.classList.remove('settle', 'give');
  if (!turned) {
    if (before && state.ui.compact && before.ui.keys !== state.ui.keys) breathe(dock, 'give');
    return;
  }
  const to = shell.offsetWidth - (still ? 0 : yetToShrink(shell));
  if (!still && from !== to) gliding.set(shell, shell.animate([{ width: `${from}px` }, { width: `${to}px` }], state.ui.compact ? GLIDE.fold : GLIDE.open));
  if (state.ui.compact) breathe(dock, 'settle');
}
