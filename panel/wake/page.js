// One of our own pieces that is a page: it plays itself, in a frame, and sends word when it rests.

// A page that never says it has come to rest is taken to be resting after this long, in ms.
const AT_MOST = 20000;
// How long a page that does not move takes to come out of the dark, in ms.
const EMERGE = 4000;

/**
 * Puts the piece's page in the place of `node`. Resolves when the page rests, or at once when `signal` stops it.
 * A still page has nothing to say: it comes out of the dark, or with `calm` is simply there.
 */
export function playPage(node, piece, signal, calm) {
  const frame = document.createElement('iframe');
  frame.className = 'page';
  frame.title = piece.title;
  frame.setAttribute('sandbox', 'allow-scripts');
  return new Promise((resolve) => {
    // However it ends, nothing here may go on holding the frame.
    const over = () => {
      clearTimeout(timer);
      window.removeEventListener('message', heard);
      signal.removeEventListener('abort', over);
      resolve();
    };
    const heard = (event) => { if (event.source === frame.contentWindow && event.data === 'rested') over(); };
    const emerge = calm ? 0 : EMERGE;
    const timer = setTimeout(over, piece.still ? emerge : AT_MOST);
    window.addEventListener('message', heard);
    signal.addEventListener('abort', over);
    frame.src = piece.page;
    node.replaceWith(frame);
    if (piece.still && !calm) frame.animate([{ opacity: 0 }, { opacity: 1 }], { duration: EMERGE, easing: 'ease-in' });
  });
}
