// Keeping the window and the page in step: what is done on the page goes to the window, and the
// snapshots the window hands over are taken in.

import { goBySettings } from '../model/inbox.js';
import { adopt, records, settings as settingsIn } from './adopt.js';
import { settingsKeeper } from './keeping.js';
import { pendingReads, withOpen } from './source.js';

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
    show: (settings) => store.set((state) => goBySettings(state, settings)),
  });
  if (whole) keeper.given(store.get().settings);
  store.subscribe((state, before) => {
    // Told before the replies read with it: the window's history may drop a read reply, and the open one must still lead to its conversation.
    if (state.ui.openReply !== before.ui.openReply) host.reading(state.ui.openReply);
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
  return (raw) => {
    // What is being done on the page (an open reply, a setting being changed) is left alone.
    store.set((state) => {
      const next = complete ? { ...state, ...records(raw) } : { ...adopt(raw), ui: state.ui };
      // The settings a snapshot brings are taken in further down; which apps it left out, it says itself.
      const { hidden } = raw?.settings ? settingsIn(raw.settings) : next.settings;
      return { ...next, replies: reads.over(withOpen(next, state, hidden)) };
    });
    if (!complete) keeper.given(store.get().settings);
    else if (raw?.settings) keeper.given(settingsIn(raw.settings));
    complete = true;
  };
}
