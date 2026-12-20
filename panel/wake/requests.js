// What a page may ask of its window.

/** Resolves with the window's requests once `name`, one of them, can be made. */
export function requests(name) {
  if (window.pywebview?.api?.[name]) return Promise.resolve(window.pywebview.api);
  return new Promise((resolve) => {
    window.addEventListener('pywebviewready', () => resolve(window.pywebview.api), { once: true });
  });
}
