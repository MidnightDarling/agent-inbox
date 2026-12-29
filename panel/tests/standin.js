// A stand-in for the page, with just as much of a document as the first run's sheet and the panel's parts use: elements that
// hold children, classes, attributes and listeners. Nothing is laid out or drawn: a test says where an element is (`box`),
// and lets what it was asked to play run out (`played`).

/** The parts of a selector between one `mark` and the next, not counting those in brackets. */
function parted(selector, mark) {
  const parts = [''];
  let deep = 0;
  for (const sign of selector) {
    deep += Number(sign === '(') - Number(sign === ')');
    if (sign === mark && !deep) parts.push('');
    else parts[parts.length - 1] += sign;
  }
  return parts.map((part) => part.trim()).filter(Boolean);
}

/** One thing a step of a selector can say of a node, by the sign it begins with. Anything else is not known here. */
const SAYS = {
  '.': (node, name) => node.classes.has(name),
  '[': (node, said) => { const [name, value] = said.slice(0, -1).split('='); const held = node.getAttribute(name); return value === undefined ? held !== null : held === value; },
  ':': (node, said) => {
    const [, name, inner] = /^([\w-]+)(?:\((.*)\))?$/.exec(said);
    return { is: () => isNamed(node, inner), not: () => !isNamed(node, inner), 'first-child': () => node.parent?.children[0] === node }[name]();
  },
};
const STEP = /^[\w-]+|\.[\w-]+|\[[^\]]+\]|:[\w-]+(?:\((?:[^()]|\([^()]*\))*\))?/g;
const fits = (node, step) => step.match(STEP).every((said) => (SAYS[said[0]] ? SAYS[said[0]](node, said.slice(1)) : node.tagName === said));

/** Whether a selector names a node: steps each somewhere under the one before, or several such with commas between them. */
function isNamed(node, selector) {
  return parted(selector, ',').some((way) => {
    const steps = parted(way, ' ');
    if (!fits(node, steps.pop())) return false;
    for (let at = node.parent; at && steps.length; at = at.parent) if (fits(at, steps[steps.length - 1])) steps.pop();
    return steps.length === 0;
  });
}

/** An animation that runs until a test ends it with `finish`, or until it is called off. */
function animation(frames, timing) {
  const made = { frames, timing, playState: 'running', currentTime: 0 };
  made.finished = new Promise((resolve, reject) => { Object.assign(made, {
    finish: () => { if (made.playState === 'running') { made.playState = 'finished'; resolve(); } },
    cancel: () => { if (made.playState === 'running') { made.playState = 'idle'; reject(new Error('called off')); } },
  }); });
  // One that is called off and that nobody waits for is no mistake of the test.
  made.finished.catch(() => {});
  return made;
}

class Node {
  constructor(tag, owner) {
    Object.assign(this, { tagName: tag, owner, parent: null, children: [], dataset: {}, textContent: '', hidden: false, disabled: false, offsetHeight: 0, offsetTop: 0, clientHeight: 0 });
    const properties = new Map();
    Object.assign(this, { attributes: new Map(), listeners: new Map(), classes: new Set(), dataset: {}, played: [], style: { properties, setProperty: (name, value) => { properties.set(name, value); } } });
  }

  get className() { return [...this.classes].join(' '); }

  set className(value) { this.classes = new Set(String(value).split(/\s+/).filter(Boolean)); }

  get classList() {
    const classes = this.classes;
    return {
      contains: (name) => classes.has(name),
      // As on the page, several names can be given at once.
      add: (...names) => { for (const name of names) classes.add(name); },
      remove: (...names) => { for (const name of names) classes.delete(name); },
      toggle: (name, on = !classes.has(name)) => (on ? classes.add(name) : classes.delete(name)),
    };
  }

  // As on the page, the class attribute and the classes are one and the same.
  setAttribute(name, value) {
    if (name === 'class') this.className = value;
    else this.attributes.set(name, String(value));
  }

  getAttribute(name) { return name === 'class' ? this.className : this.attributes.get(name) ?? null; }

  removeAttribute(name) { this.attributes.delete(name); }

  get parentElement() { return this.parent; }

  get firstElementChild() { return this.children[0] ?? null; }

  get lastElementChild() { return this.children.at(-1) ?? null; }

  append(...nodes) {
    for (const node of nodes) {
      if (node.parent) node.parent.children = node.parent.children.filter((child) => child !== node);
      node.parent = this;
      this.children = [...this.children, node];
    }
  }

  appendChild(node) {
    this.append(node);
    return node;
  }

  /** Put `node` in front of the child `before`, or at the end where there is none. */
  insertBefore(node, before) {
    node.remove();
    const at = before ? this.children.indexOf(before) : -1;
    node.parent = this;
    this.children = at < 0 ? [...this.children, node] : [...this.children.slice(0, at), node, ...this.children.slice(at)];
    return node;
  }

  /** Put `node` in front of this one. */
  before(node) { this.parent.insertBefore(node, this); }

  /** Put `node` behind this one. */
  after(node) { this.parent.insertBefore(node, this.parent.children[this.parent.children.indexOf(this) + 1] ?? null); }

  prepend(...nodes) {
    const kept = this.children.filter((child) => !nodes.includes(child));
    this.children = [];
    this.append(...nodes);
    this.children = [...this.children, ...kept];
  }

  remove() {
    if (this.parent) this.parent.children = this.parent.children.filter((child) => child !== this);
    this.parent = null;
  }

  replaceChildren(...nodes) {
    for (const child of this.children) child.parent = null;
    this.children = [];
    this.append(...nodes);
  }

  addEventListener(type, listener) { this.listeners.set(type, [...(this.listeners.get(type) ?? []), listener]); }

  /** A press, as the page would have it: a control that is disabled does not answer. */
  click() {
    if (!this.disabled) for (const listener of this.listeners.get('click') ?? []) listener({ target: this, stopPropagation() {}, preventDefault() {} });
  }

  contains(node) {
    for (let at = node; at; at = at.parent) if (at === this) return true;
    return false;
  }

  get isConnected() { return this.owner.body.contains(this); }

  focus() { this.owner.activeElement = this; }

  /** A copy with the same classes, attributes and words, and with copies of what is in it when `deep`. */
  cloneNode(deep = false) {
    const copy = new Node(this.tagName, this.owner);
    copy.className = this.className;
    copy.textContent = this.textContent;
    copy.box = this.box;
    for (const [name, value] of this.attributes) copy.attributes.set(name, value);
    if (deep) copy.append(...this.children.map((child) => child.cloneNode(true)));
    return copy;
  }

  /** Where the element is: what the test put into `box`. */
  getBoundingClientRect() {
    const { left = 0, top = 0, width = 0, height = 0 } = this.box ?? {};
    return { left, top, width, height, right: left + width, bottom: top + height };
  }

  animate(frames, timing) {
    const made = animation(frames, timing);
    this.played.push(made);
    return made;
  }

  matches(selector) { return isNamed(this, selector); }

  /** The nearest of this element and those it stands in that a selector names. */
  closest(selector) { return isNamed(this, selector) ? this : (this.parent?.closest?.(selector) ?? null); }

  /** Every element under this one that a selector names. */
  querySelectorAll(selector) {
    const under = (node) => node.children.flatMap((child) => [child, ...under(child)]);
    return under(this).filter((node) => isNamed(node, selector));
  }

  querySelector(selector) { return this.querySelectorAll(selector)[0] ?? null; }
}

/** A document to stand the sheet in: `body` is what is on the page. */
export function page() {
  const made = { activeElement: null };
  made.createElement = (tag) => {
    const node = new Node(tag, made);
    // Markup written in the code base becomes one element; what it draws is of no matter here.
    if (tag === 'template') Object.defineProperty(node, 'innerHTML', { set() { node.content = { firstElementChild: new Node('svg', made) }; } });
    return node;
  };
  // An SVG element is an element like any other here.
  made.createElementNS = (space, tag) => new Node(tag, made);
  made.createTextNode = (data = '') => Object.assign(new Node('#text', made), { data: String(data) });
  made.documentElement = new Node('html', made);
  made.body = new Node('body', made);
  made.documentElement.append(made.body);
  made.querySelector = (selector) => made.documentElement.querySelector(selector);
  return made;
}
