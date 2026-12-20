// One of our own pieces that is a page: it plays itself, in a frame, and sends word when it rests.

// A page that never says it has come to rest is taken to be resting after this long, in ms.
const AT_MOST = 20000;

/** Puts the piece's page in the place of `node`. Resolves when the page rests, or at once when `signal` stops it. */
export function playPage(node, piece, signal) {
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
    const timer = setTimeout(over, AT_MOST);
    window.addEventListener('message', heard);
    signal.addEventListener('abort', over);
    frame.src = piece.page;
    node.replaceWith(frame);
  });
}
