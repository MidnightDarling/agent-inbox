// Installing Howlbox, without a window: this page is as large as the screen and nothing on it can be seen but what the scene
// (scene.js) draws. So whatever goes wrong here, the page has to go: nobody may be left behind one that shows nothing.

import { requests } from '../wake/requests.js';
import { still } from '../wake/still.js';
import { play, share } from './scene.js';
import { TEXTS } from './strings.js';

const part = (id) => document.getElementById(id);

const api = await requests('begin');
/** Ends the page. Until the scene has its own way of leaving, the page simply goes. */
let leave = () => api.done();

// Escape, or a press where nothing is, goes back to the desktop.
document.addEventListener('keydown', ({ key }) => {
  // Where the keys are is shown to whoever uses them.
  document.body.classList.add('keys');
  if (key === 'Escape') leave();
});
document.addEventListener('pointerdown', ({ target }) => {
  if ([part('air'), document.documentElement, document.body].includes(target)) leave();
});

try {
  const given = await api.begin();
  const text = TEXTS[given.language] ?? TEXTS.en;
  for (const name of ['app', 'folder']) {
    part(name).style.setProperty('--side', `${Math.round(156 * share())}px`);
    part(name).querySelector('img').src = given[name];
  }
  part('app').querySelector('span').textContent = 'Howlbox';
  part('folder').querySelector('span').textContent = text.folder;
  part('app').setAttribute('aria-label', text.install);
  part('figure').setAttribute('aria-label', text.open);
  part('why').style.top = `${innerHeight * .86}px`;
  await Promise.all([document.fonts.load('100px Workbench'), document.fonts.load("600 12px 'JetBrains Mono'")]);
  // Asked once: what is on its way when the system comes to ask for stillness is over in a moment.
  leave = play({ api, text, calm: still() });
} catch (error) {
  api.done();
  throw error;
}
