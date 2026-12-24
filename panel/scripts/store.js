// The one place the panel's state lives. A state is never changed in place: every change
// makes a new one, and everything on screen is drawn from the latest.

export function createStore(initial) {
  let state = initial;
  const listeners = new Set();
  return {
    get: () => state,
    /** Replace the state with what `change` returns for it; returning the same state changes nothing. */
    set(change) {
      const next = change(state);
      if (next === state) return;
      const before = state;
      state = next;
      for (const listener of listeners) listener(state, before);
    },
    /** Call `listener(state, before)` after every change. Returns a function that stops it. */
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}

/**
 * What the panel shows when it opens, before anyone has touched it. `refused` is what became of the last press on starting at
 * login where the system did not do it: how the switch then `stays`, and `why`.
 */
export const initialUi = () => ({ view: 'inbox', app: 'all', openReply: null, openUsage: 'claude', openTone: null, compact: false, keys: false, pinned: true, refused: null });

/** A copy of `state` with some of its `ui` fields replaced. */
export const withUi = (state, fields) => ({ ...state, ui: { ...state.ui, ...fields } });

/** A copy of `state` with some of its `settings` fields replaced. */
export const withSettings = (state, fields) => ({ ...state, settings: { ...state.settings, ...fields } });
