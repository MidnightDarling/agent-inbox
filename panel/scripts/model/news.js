// What the sign for a newer version shows, worked out from the state.

import { span, spell } from '../dots.js';

/** The word the sign rests on. It is the same in every language the panel speaks. */
const WORD = 'UPDATE';
/** How many dots stay unlit on either side of a word: there the glass fades out. */
const CLEAR = 3;

/**
 * The newer version the sign tells of, or null where there is nothing to tell: none is out, the user skipped it, or
 * switched the looking off. `gone` is the one that was skipped on this page a moment ago: a snapshot made before the
 * window kept that may still arrive.
 */
export const signed = ({ update, settings }, gone = null) => (
  update && settings.updates && !update.skipped && update.version !== gone ? update.version : null
);

/**
 * The strip of dots that runs behind the glass: the word in the middle of one window and, one window further on, the
 * version. `wide` is the window's width in dots and `dots` the lit ones, as [across, down].
 */
export function strip(version) {
  const longest = Math.max(span(WORD), span(version)) + 2 * CLEAR;
  // An even number: the strip runs on by two dots at a time.
  const wide = longest + (longest % 2);
  const dots = [WORD, version].flatMap((word, at) => {
    const from = at * wide + Math.floor((wide - span(word)) / 2);
    return spell(word).map(([across, down]) => [from + across, down]);
  });
  return { wide, dots };
}
