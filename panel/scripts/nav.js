// The app bar: one tab for every app at once, then one per app. A chrome key slides to the
// chosen tab; each tab carries the number of unread replies.

import { arrange, el, mark, replay } from './dom.js';
import { leave, roll } from './feel.js';
import { flatMark } from './figures.js';
import { tabs } from './model/inbox.js';
import { hasUsage } from './model/usage.js';
import { withUi } from './store.js';

function tabPart(tab, store, text) {
  const pick = () => store.set((state) => (state.ui.app === tab.id ? state : withUi(state, { app: tab.id })));
  const node = el('button', { type: 'button', class: 'ntab', role: 'tab', on: { click: pick } }, flatMark(tab.id));
  let badge = null;
  let shown = 0;
  const count = (number) => {
    if (number === shown) return;
    if (!number) leave(badge);
    else if (shown) roll(badge, String(number), number > shown);
    // The digits stand in a window of their own, so that they can roll in it.
    else badge = node.appendChild(el('span', { class: 'nb', 'aria-hidden': 'true' }, el('span', { class: 'nw' }, el('span', { class: 'nd', text: String(number) }))));
    shown = number;
  };
  const update = (next) => {
    node.classList.toggle('on', next.on);
    node.classList.toggle('off', next.off);
    mark(node, 'aria-selected', next.on);
    mark(node, 'aria-label', next.name === null ? text().allApps : text().unread(next.name, next.count));
    count(next.count);
  };
  return { node, update };
}

/** Bring the app bar to life. Returns the function that redraws it for a state. */
export function mountNav(nav, store) {
  const halo = el('span', { class: 'phalo', 'aria-hidden': 'true' });
  const key = el('span', { class: 'nkey', 'aria-hidden': 'true' }, el('i', { class: 'pface' }));
  const list = el('div', { class: 'ntabs', role: 'tablist' });
  nav.append(halo, key, list);
  let parts = new Map();
  let words = null;
  let chosen = null;
  let place = 0;
  return (state, text) => {
    words = text;
    const all = tabs(state, (id) => hasUsage(state, id));
    const at = Math.max(0, all.findIndex((tab) => tab.id === state.ui.app));
    mark(list, 'aria-label', text.chooseApp);
    nav.style.setProperty('--n', all.length);
    nav.style.setProperty('--at', at);
    if (chosen !== null && chosen !== state.ui.app) {
      nav.classList.toggle('to-r', at > place);
      nav.classList.toggle('to-l', at <= place);
      replay(key, 'squash');
      replay(halo, 'flare');
    }
    chosen = state.ui.app;
    place = at;
    parts = arrange(list, parts, all.map((tab, index) => ({ ...tab, on: index === at })), (tab) => tab.id, (tab) => tabPart(tab, store, () => words));
  };
}
