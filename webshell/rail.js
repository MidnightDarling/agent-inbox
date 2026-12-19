// Trial variant, active with ?rail in the address: the header is the control rail. The second word
// of the name is a drum that rolls between the views; the window controls are three small lights.
(() => {
  if (!new URLSearchParams(location.search).has('rail')) return;
  const name = document.querySelector('.shell .wm');
  const pinKey = document.querySelector('.shell [aria-label="置顶"]');
  if (!name || !pinKey) return;
  document.body.classList.add('rail');
  const ask = (action, ...values) => window.pywebview && window.pywebview.api[action](...values);
  const fold = document.querySelector('.fold');
  const unfolded = fold.style.maxHeight;
  const pages = [document.querySelector('.view.vi'), document.querySelector('.view.vu')];
  const WORDS = ['INBOX', 'USAGE', 'SETUP'];
  const LINE = 17;
  const state = { view: 0, pinned: true, compact: false };

  // ---- the drum
  const drum = document.createElement('span');
  drum.className = 'drum';
  drum.setAttribute('role', 'group');
  drum.setAttribute('aria-label', '切换视图');
  const pane = document.createElement('span');
  pane.className = 'dwin';
  const words = WORDS.map(text => {
    const word = document.createElement('button');
    word.type = 'button';
    word.className = 'dw';
    word.textContent = text;
    pane.append(word);
    return word;
  });
  drum.append(pane);
  name.textContent = 'AGENT ';
  name.append(drum);
  const size = () => { drum.style.width = Math.max(...words.map(word => word.offsetWidth)) + 'px'; };
  size();
  if (document.fonts) document.fonts.ready.then(size);

  // Where a word sits on the drum: -1 is the line above the current word, 0 the current one, 1 the line below.
  const slot = index => ((index - state.view + 4) % 3) - 1;
  const put = (word, at) => {
    word.dataset.at = at;
    word.style.transform = `translateY(${at * LINE}px) scaleY(${at ? 0.82 : 1})`;
    word.style.opacity = at ? 0.38 : 1;
    word.setAttribute('aria-pressed', String(!at));
  };
  const roll = () => words.forEach((word, index) => {
    const at = slot(index);
    // A word that would cross the whole window goes round the back of the drum instead: it fades in at its new line.
    if (Math.abs(at - Number(word.dataset.at)) > 1) {
      word.style.transition = 'none';
      word.style.opacity = 0;
      word.style.transform = `translateY(${at * LINE}px) scaleY(0.82)`;
      void word.offsetHeight;
      word.style.transition = '';
    }
    put(word, at);
  });
  const show = view => {
    state.view = (view + 3) % 3;
    pages.forEach((page, index) => page.classList.toggle('on', index === state.view));
    roll();
  };
  words.forEach((word, index) => { put(word, slot(index)); word.addEventListener('click', () => show(index === state.view ? index + 1 : index)); });
  drum.addEventListener('mouseenter', () => drum.classList.add('open'));
  drum.addEventListener('mouseleave', () => drum.classList.remove('open'));
  let rested = 0;
  drum.addEventListener('wheel', event => {
    event.preventDefault();
    if (event.timeStamp - rested < 260 || Math.abs(event.deltaY) < 4) return;
    rested = event.timeStamp;
    show(state.view + (event.deltaY > 0 ? 1 : -1));
  }, { passive: false });

  // ---- the lights, taking the signs of the header keys they replace
  const group = pinKey.closest('div');
  const [pinIcon, compactIcon, , closeIcon] = [...group.querySelectorAll('button, a')].map(source => source.querySelector('svg'));
  const lights = document.createElement('div');
  lights.className = 'lights';
  lights.setAttribute('role', 'group');
  lights.setAttribute('aria-label', '窗口');
  const light = (label, icon, act) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'lt';
    button.setAttribute('aria-label', label);
    button.append(icon.cloneNode(true));
    button.addEventListener('click', act);
    lights.append(button);
    return button;
  };
  const pin = light('置顶', pinIcon, () => { state.pinned = !state.pinned; pin.classList.toggle('lit', state.pinned); ask('pin', state.pinned); });
  const compact = light('紧凑', compactIcon, () => { state.compact = !state.compact; compact.classList.toggle('lit', state.compact); fold.style.maxHeight = state.compact ? '0px' : unfolded; });
  light('收起面板', closeIcon, () => ask('close'));
  pin.classList.add('lit');
  group.style.display = 'none';
  group.parentElement.append(lights);
  document.querySelectorAll('a[href$=".dc.html"]').forEach(link => link.addEventListener('click', event => event.preventDefault()));
  // For looking at the open states without a pointer.
  window.trialOpen = () => { drum.classList.add('open'); lights.classList.add('shown'); };
})();
