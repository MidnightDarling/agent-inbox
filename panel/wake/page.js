// One of our own pieces that is a page: it plays itself, in a frame, and sends word when it rests.

// A page that never says it has come to rest is taken to be resting after this long, in ms.
const AT_MOST = 20000;

/** Puts the piece's page in the place of `node`. Resolves when the page rests. */
export function playPage(node, piece) {
  const frame = document.createElement('iframe');
  frame.className = 'page';
  frame.title = piece.title;
  frame.setAttribute('sandbox', 'allow-scripts');
  const rested = new Promise((resolve) => {
    const heard = (event) => {
      if (event.source !== frame.contentWindow || event.data !== 'rested') return;
      window.removeEventListener('message', heard);
      resolve();
    };
    window.addEventListener('message', heard);
  });
  frame.src = piece.page;
  node.replaceWith(frame);
  return Promise.race([rested, new Promise((resolve) => { setTimeout(resolve, AT_MOST); })]);
}
