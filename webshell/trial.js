// Trial only: the exported page is a snapshot with no logic of its own. This turns the dock into
// the one control module (views on the left, window keys on the right) that rests as a small
// handle and opens under the pointer, so it can be tried with a real mouse.
(() => {
  // The rail variant (rail.js) replaces the dock altogether.
  if (new URLSearchParams(location.search).has('rail')) return;
  const bar = document.querySelector('.vbar');
  const pinKey = document.querySelector('.shell [aria-label="置顶"]');
  if (!bar || !pinKey) return;
  const key = bar.querySelector('.vkey');
  const ghost = bar.querySelector('.vghost');
  const views = [...bar.querySelectorAll('.vt')];
  const fold = document.querySelector('.fold');
  const unfolded = fold.style.maxHeight;
  const ask = (name, ...values) => window.pywebview && window.pywebview.api[name](...values);
  // With ?top in the address the module sits in the header instead of under the panel.
  const atTop = new URLSearchParams(location.search).has('top');
  const shell = document.querySelector('.shell');
  document.body.classList.toggle('top-module', atTop);

  // The header's keys move into the dock; the header keeps only the name.
  const group = pinKey.closest('div');
  const [pinIcon, compactIcon, , closeIcon] = [...group.querySelectorAll('button, a')].map(source => source.querySelector('svg'));
  const windowKey = (label, icon) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'vt wk';
    button.setAttribute('aria-label', label);
    button.append(icon.cloneNode(true));
    return button;
  };
  const rule = document.createElement('span');
  rule.className = 'vsep';
  rule.setAttribute('aria-hidden', 'true');
  const pin = windowKey('置顶', pinIcon);
  const compact = windowKey('紧凑', compactIcon);
  const close = windowKey('收起面板', closeIcon);
  bar.append(rule, pin, compact, close);
  group.style.display = 'none';

  const items = [...views, pin, compact, close];
  const state = { selected: Math.max(0, views.findIndex(view => view.classList.contains('on'))), focus: null, open: false, pinned: true, compact: false };
  const RULE = 13;

  // Shut, only the current view's icon shows. Open, the view under the pointer (or the current one) shows its label.
  const widthOf = index => {
    if (!state.open) return index === state.selected ? 36 : 0;
    if (index >= views.length) return 40;
    const labelled = state.focus !== null && state.focus < views.length ? state.focus : state.selected;
    return index === labelled ? 92 : 48;
  };
  const draw = () => {
    const widths = items.map((_, index) => widthOf(index));
    const gap = state.open ? RULE : 0;
    const left = index => widths.slice(0, index).reduce((sum, width) => sum + width, 0) + (index >= views.length ? gap : 0);
    items.forEach((item, index) => {
      item.style.width = widths[index] + 'px';
      item.classList.toggle('gone', !widths[index]);
      item.classList.toggle('wide', widths[index] === 92);
    });
    views.forEach((view, index) => view.classList.toggle('on', index === state.selected));
    key.style.left = 4 + left(state.selected) + 'px';
    key.style.width = widths[state.selected] + 'px';
    const raised = state.open && state.focus !== null && state.focus !== state.selected;
    ghost.style.opacity = raised ? 1 : 0;
    if (raised) {
      ghost.style.left = 4 + left(state.focus) + 'px';
      ghost.style.width = widths[state.focus] + 'px';
    }
    bar.style.width = 20 + widths.reduce((sum, width) => sum + width, 0) + gap + 'px';
    bar.classList.toggle('shut', !state.open);
    shell.classList.toggle('module-open', atTop && state.open);
    bar.classList.toggle('pinned', state.pinned);
    pin.classList.toggle('lit', state.pinned);
    compact.classList.toggle('lit', state.compact);
  };
  const set = change => { Object.assign(state, change); draw(); };

  let closing;
  bar.addEventListener('mouseenter', () => { clearTimeout(closing); set({ open: true }); });
  bar.addEventListener('mouseleave', () => { closing = setTimeout(() => set({ open: false, focus: null }), 420); });
  items.forEach((item, index) => item.addEventListener('mouseenter', () => set({ focus: index })));
  views.forEach((view, index) => view.addEventListener('click', event => {
    event.preventDefault();
    if (!state.open) return set({ open: true });
    const pages = [document.querySelector('.view.vi'), document.querySelector('.view.vu')];
    if (!pages[index]) return;
    pages.forEach((page, at) => page.classList.toggle('on', at === index));
    set({ selected: index });
  }));
  pin.addEventListener('click', () => { set({ pinned: !state.pinned }); ask('pin', state.pinned); });
  compact.addEventListener('click', () => { set({ compact: !state.compact }); fold.style.maxHeight = state.compact ? '0px' : unfolded; });
  close.addEventListener('click', () => ask('close'));
  // Links between canvas boards lead nowhere outside the canvas.
  document.querySelectorAll('a[href$=".dc.html"]').forEach(link => link.addEventListener('click', event => event.preventDefault()));
  // For looking at the open state without a pointer.
  window.trialOpen = focus => set({ open: true, focus });
  draw();
})();
