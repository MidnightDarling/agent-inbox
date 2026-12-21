// A mark of the user's own. Ours are in app-marks/. A picture put into marks/ under the same file name takes the
// place of ours for that app. That folder is the user's: git passes over it, so no upgrade writes over what is in
// it. The packaged app is sealed and has no such folder, so there it is always ours that show.

/** The file each app's mark is kept under, in both folders. */
export const FILES = { claude: 'claude.png', gpt: 'gpt.png', kimi: 'kimi.png', ag: 'ag.png', zcode: 'zcode.png', hermes: 'hermes-girl.png', grok: 'grok.png' };

/** The style property that carries an app's own mark; styles/marks.css falls back to ours where it is not set. */
export const property = (id) => `--own-${id}`;

/** Whether a picture can be loaded from an address. */
const there = (address) => new Promise((resolve) => {
  const picture = new Image();
  picture.onload = () => resolve(true);
  picture.onerror = () => resolve(false);
  picture.src = address;
});

/**
 * Put each mark the user supplied in place of ours. `style` is the style the properties are set on, `folder`
 * the address of the user's folder, and `found` says whether there is a picture at an address.
 */
export async function useOwnMarks(style, folder, found = there) {
  await Promise.all(Object.entries(FILES).map(async ([id, file]) => {
    const address = new URL(file, folder).href;
    if (await found(address)) style.setProperty(property(id), `url("${address}")`);
  }));
}
