// Small helpers for building the page by hand. Text that came from an app's records is only
// ever set as text, never parsed as markup.

/** Make an element. `props` may hold `class`, `text`, `on` (listeners) and plain attributes. */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key === 'on') for (const [type, listener] of Object.entries(value)) node.addEventListener(type, listener);
    else node.setAttribute(key, value === true ? '' : String(value));
  }
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

/** Make an SVG picture from markup written in this code base. Never pass it text from outside. */
export function picture(markup) {
  const holder = document.createElement('template');
  holder.innerHTML = markup.trim();
  return holder.content.firstElementChild;
}

const SVG = 'http://www.w3.org/2000/svg';

/** Make an SVG element from its name and attributes. */
export function shape(name, attributes) {
  const node = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

/** Set text only when it changed, so an unchanged line is not laid out again. */
export function say(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

/** Set or remove an attribute only when it changed. */
export function mark(node, name, value) {
  const next = value === null || value === undefined || value === false ? null : String(value);
  if (node.getAttribute(name) !== next) {
    if (next === null) node.removeAttribute(name);
    else node.setAttribute(name, next);
  }
}

/** Say whether a control is on, pressed or open: these states are always written out, as "true" or "false". */
export function flag(node, name, on) {
  const next = on ? 'true' : 'false';
  if (node.getAttribute(name) !== next) node.setAttribute(name, next);
}

/** Make `parent` hold exactly `count` children, adding with `make` and dropping from the end. */
export function resize(parent, count, make) {
  while (parent.children.length > count) parent.lastElementChild.remove();
  while (parent.children.length < count) parent.append(make());
}

/** Run a one-shot animation class again from its start. */
export function replay(node, name) {
  node.classList.remove(name);
  void node.offsetWidth;
  node.classList.add(name);
}

/**
 * Bring a parent's children in line with a list, keeping the parts that are still wanted so
 * their transitions carry on. `parts` maps a key to `{ node, update }`; a new map is returned.
 * `lead` is how many children at the start of the parent are not part of the list.
 */
export function arrange(parent, parts, items, keyOf, make, lead = 0) {
  const next = new Map();
  items.forEach((item, index) => {
    const key = keyOf(item);
    const part = parts.get(key) ?? make(item);
    part.update(item);
    const here = parent.children[lead + index];
    if (here !== part.node) parent.insertBefore(part.node, here ?? null);
    next.set(key, part);
  });
  for (const [key, part] of parts) if (!next.has(key)) part.node.remove();
  return next;
}
