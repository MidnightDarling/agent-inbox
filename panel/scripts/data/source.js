// Where the panel's first state comes from, and how what is done on the page is kept while
// the window catches up. Everything the page needs from outside is passed in, so the rules
// here can be checked on their own.

import { adopt } from './adopt.js';

/**
 * The state to start from. `live` says whether it is the real records; `whole` whether it
 * holds everything (false means the settings are still to come with the first snapshot that
 * arrives). Inside its window the panel never shows made-up data unless it was asked to: a
 * snapshot that cannot be had gives an empty panel.
 */
export async function firstState({ hosted, mock, ready, snapshot, madeUp }) {
  if (!hosted || mock) return { state: madeUp(), live: false, whole: true };
  let raw = null;
  try {
    raw = (await ready()) ? await snapshot() : null;
  } catch (error) {
    console.error('The first look at the records failed:', error);
  }
  const given = raw !== null && typeof raw === 'object';
  if (!given) console.error('The window could not hand over the records; the panel starts empty.');
  return { state: adopt(given ? raw : {}), live: true, whole: given };
}

/**
 * What waits for a page that is not ready yet, after `raw` has come as well. A word of the work alone holds no replies: it
 * goes into the snapshot that waits, and does not take its place.
 */
export const whatWaits = (waiting, raw) => (raw?.replies ? raw : { ...waiting, ...raw });

/**
 * Replies read on the page that the window has not yet been seen to mark read. A snapshot
 * made in that moment would bring them back as unread; `over` keeps them read, and forgets
 * each one as soon as a snapshot agrees.
 */
export function pendingReads() {
  let waiting = new Set();
  return {
    add: (id) => { waiting = new Set([...waiting, id]); },
    over(replies) {
      const confirmed = new Set(replies.filter((reply) => !reply.unread).map((reply) => reply.id));
      waiting = new Set([...waiting].filter((id) => !confirmed.has(id)));
      return replies.map((reply) => (reply.unread && waiting.has(reply.id) ? { ...reply, unread: false } : reply));
    },
  };
}

/**
 * The replies of `next`, a state made from a snapshot, with the reply that is open on the page
 * still among them. An older reply may be handed over only because it is unread, and opening it
 * reads it: the next snapshot would take it away under the reader's eyes. It is
 * kept as `before` has it, marked `kept`, for as long as it is open and its app is connected:
 * `hidden` says which apps the snapshot left out. Shut, it leaves the page at once
 * (model/inbox.js): the window keeps the way to its conversation only while it is open. A
 * snapshot that hands it again brings it unmarked.
 */
export function withOpen(next, before, hidden) {
  const id = next.ui.openReply;
  if (id === null || next.replies.some((reply) => reply.id === id)) return next.replies;
  const open = before.replies.find((reply) => reply.id === id);
  const shown = open && next.apps.some((app) => app.id === open.app) && !hidden[open.app];
  return shown ? [...next.replies, { ...open, kept: true }].sort((a, b) => b.at - a.at) : next.replies;
}
