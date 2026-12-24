// Keeping the window and the page in step: what is done on the page goes to the window, and the
// snapshots the window hands over are taken in.

import { atWork, goBySettings, openUnder } from '../model/inbox.js';
import { isLive, wayOf, workingOf } from '../model/way.js';
import { withUi } from '../store.js';
import { adopt, records, refusal, settings as settingsIn } from './adopt.js';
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
      if ('startup' in made) {
        const why = refusal(kept);
        store.set((state) => withUi(state, { refused: why && { stays: !made.startup, why } }));
      }
      return kept ? settingsIn(kept) : false;
    },
    current: () => store.get().settings,
    show: (settings) => store.set((state) => goBySettings(state, settings)),
  });
  if (whole) keeper.given(store.get().settings);
  // The window carries out each request on a thread of its own, in no order of theirs. Which reply is open is
  // therefore told one telling after the other, each once the one before has arrived; and what was read with the
  // open reply is told after that: the window's history may drop a read reply, and it keeps the way to the open
  // one's conversation from the moment it is told of it.
  let told = Promise.resolve();
  const after = (tell) => told.then(tell).catch((error) => console.error('The window could not be told of a reply:', error));
  /** Ask for the way to a reply that was just opened. It is held for as long as no other is opened in its place. */
  const askWay = async (id) => {
    const way = wayOf(await host.steps(id));
    store.set((state) => (state.ui.openReply === id ? { ...state, ways: way ? { [id]: way } : {} } : state));
  };
  store.subscribe((state, before) => {
    const open = state.ui.openReply;
    if (open !== before.ui.openReply && open !== null && !isLive(open)) askWay(open).catch((error) => console.error('The way to a reply could not be shown:', error));
    if (open !== before.ui.openReply) told = after(() => host.reading(open));
    if (state.replies !== before.replies) {
      const unread = new Set(before.replies.filter((reply) => reply.unread).map((reply) => reply.id));
      for (const reply of state.replies) {
        if (reply.unread || !unread.has(reply.id)) continue;
        reads.add(reply.id);
        after(() => host.read(reply.id));
      }
    }
    if (complete && state.settings !== before.settings) {
      clearTimeout(resting);
      resting = setTimeout(keeper.keep, SAVE_REST);
    }
  });
  return (raw) => {
    // Somebody at work moves on every few seconds, and then the window tells of nothing else.
    if (raw && raw.working && !raw.replies) {
      store.set((state) => atWork(state, workingOf(raw.working)));
      return;
    }
    // What is being done on the page (an open reply, a setting being changed) is left alone.
    store.set((state) => {
      const next = complete ? { ...state, ...records(raw) } : { ...adopt(raw), ui: state.ui };
      // The settings a snapshot brings are taken in further down; which apps it left out, it says itself.
      const { hidden } = raw?.settings ? settingsIn(raw.settings) : next.settings;
      // A reply of an app the snapshot left out is open no longer: come back with its app, it comes back shut.
      const openReply = openUnder(state, hidden);
      const settled = { ...next, ways: openReply === null ? {} : state.ways, ui: { ...next.ui, openReply } };
      return atWork({ ...settled, replies: reads.over(withOpen(settled, state, hidden)) }, settled.working);
    });
    if (!complete) keeper.given(store.get().settings);
    else if (raw?.settings) keeper.given(settingsIn(raw.settings));
    complete = true;
  };
}
