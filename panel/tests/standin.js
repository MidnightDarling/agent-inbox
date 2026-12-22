// A stand-in for the page, with just as much of a document as the first run's sheet uses: elements that hold
// children, classes, attributes and listeners. Nothing is laid out or drawn.

class Node {
  constructor(tag, owner) {
    Object.assign(this, { tagName: tag, owner, parent: null, children: [], dataset: {}, textContent: '', hidden: false, disabled: false, offsetHeight: 0, clientHeight: 0 });
    const properties = new Map();
    Object.assign(this, { attributes: new Map(), listeners: new Map(), classes: new Set(), dataset: {}, style: { properties, setProperty: (name, value) => { properties.set(name, value); } } });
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

  /** Put `node` in front of the child `before`, or at the end where there is none. */
  insertBefore(node, before) {
    node.remove();
    const at = before ? this.children.indexOf(before) : -1;
    node.parent = this;
    this.children = at < 0 ? [...this.children, node] : [...this.children.slice(0, at), node, ...this.children.slice(at)];
    return node;
  }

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
    if (!this.disabled) for (const listener of this.listeners.get('click') ?? []) listener({ target: this });
  }

  contains(node) {
    for (let at = node; at; at = at.parent) if (at === this) return true;
    return false;
  }

  get isConnected() { return this.owner.body.contains(this); }

  focus() { this.owner.activeElement = this; }

  /** Every element under this one that a selector names: steps of `tag`, `.class` or `.class[name=value]`, each under the one before. */
  querySelectorAll(selector) {
    const under = (node) => node.children.flatMap((child) => [child, ...under(child)]);
    const fits = (step) => {
      const [, tag, name, attribute, value] = /^([\w-]+)?(?:\.([\w-]+))?(?:\[([\w-]+)=([\w-]+)\])?$/.exec(step);
      return (node) => (!tag || node.tagName === tag) && (!name || node.classes.has(name)) && (!attribute || node.getAttribute(attribute) === value);
    };
    const found = selector.split(' ').reduce((within, step) => within.flatMap((node) => under(node).filter(fits(step))), [this]);
    return [...new Set(found)];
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
  made.body = new Node('body', made);
  return made;
}
