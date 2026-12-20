// Keeping the window and the page in step: what is done on the page goes to the window, and the
// snapshots the window hands over are taken in.

import { withSettings } from '../store.js';
import { adopt, records, settings as settingsIn } from './adopt.js';
import { settingsKeeper } from './keeping.js';
import { pendingReads } from './source.js';

/** How long, in ms, the settings rest before they are saved, so a dragged level is saved once. */
const SAVE_REST = 250;

/**
 * Tell `host` of the replies read and the settings changed in `store`. Returns what takes in a
 * snapshot. `whole` is false while the settings are still to come, because the first snapshot
 * could not be had.
 */
export function inStep(store, host, whole) {
  let resting = 0;
  let complete = whole;
  const reads = pendingReads();
  const keeper = settingsKeeper({
    save: async (made) => {
      const kept = await host.save(made);
      return kept ? settingsIn(kept) : false;
    },
    current: () => store.get().settings,
    show: (settings) => store.set((state) => withSettings(state, settings)),
  });
  if (whole) keeper.given(store.get().settings);
  store.subscribe((state, before) => {
    if (state.replies !== before.replies) {
      const unread = new Set(before.replies.filter((reply) => reply.unread).map((reply) => reply.id));
      for (const reply of state.replies) {
        if (reply.unread || !unread.has(reply.id)) continue;
        reads.add(reply.id);
        host.read(reply.id);
      }
    }
    if (complete && state.settings !== before.settings) {
      clearTimeout(resting);
      resting = setTimeout(keeper.keep, SAVE_REST);
    }
  });
  return (raw) => store.set((state) => {
    // What is being done on the page (an open reply, a setting being changed) is left alone.
    const next = complete ? { ...state, ...records(raw) } : { ...adopt(raw), ui: state.ui };
    if (!complete) keeper.given(next.settings);
    complete = true;
    return { ...next, replies: reads.over(next.replies) };
  });
}
