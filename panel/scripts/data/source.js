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
