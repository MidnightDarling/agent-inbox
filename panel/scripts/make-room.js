// A list that changes without jumping. What is displaced glides to its new place, what is dropped fades where it stood, and
// the list's lower edge goes straight from where it is to where it will be. What has its place already does not stir.

import { SOFT, OUT, fade, played, px, still } from './feel.js';
import { sprung } from './physics.js';

/** Lines making room for one another: they arrive, and do not swing. */
const ROOM = { pull: 260, drag: 30 };
/** How the styles open and shut a group (`.fold-y` in tokens.css): the list's lower edge goes along with it. */
const UNFOLD = { duration: 450, easing: 'cubic-bezier(.16, 1, .3, 1)' };
/** An app that has just spoken comes into focus at its new place, once the others have made way. */
const FOCUS = { duration: 360, delay: 140, easing: SOFT, fill: 'backwards' };
/** What a list is made of: title lines and replies. */
const LINES = '.hd, .item';

/** The way each line, group or list is on, or was on last. */
const ways = new WeakMap();
const goes = (node, way) => {
  ways.set(node, way);
  return way;
};

/** Let `node` glide to its place from `by` px beside it. */
const glide = (node, by) => goes(node, played(node, sprung({ from: by, to: 0, ...ROOM }).map((y) => ({ transform: `translateY(${px(y)})` }))));

/** Let the list's lower edge go from `from` to `to`, together with what the styles are opening and shutting (`unfolds`) if they are. */
const drawEdge = (scroll, from, to, unfolds) => goes(scroll, unfolds
  ? scroll.animate([{ height: px(from) }, { height: px(to) }], UNFOLD)
  : played(scroll, sprung({ from, to, ...ROOM }).map((height) => ({ height: px(height) }))));

/** The groups of a list that are on screen, from top to bottom. */
const groups = (content) => [...content.children].filter((group) => !group.classList.contains('shut'));

/** Those groups and their lines as they stand now, a glide under way included, each group before its lines. */
function standing(content) {
  const found = new Map();
  for (const group of groups(content)) {
    found.set(group, { top: group.getBoundingClientRect().top, faint: Number(getComputedStyle(group).opacity) < 0.5 });
    for (const line of group.querySelectorAll(LINES)) {
      const { top, height } = line.getBoundingClientRect();
      found.set(line, { top, height, group });
    }
  }
  return found;
}

/** How high a reply's drawer is once it is open. What it holds has its height all the time. */
function opened(drawer) {
  const last = drawer.firstElementChild.lastElementChild;
  return last ? last.offsetTop + last.offsetHeight : 0;
}

/** How high the list will be once everything in it that the styles are opening or shutting has done so. */
function resting(scroll, content) {
  const drawers = (group) => [...group.querySelectorAll('.dr')].reduce((sum, drawer) => sum + (drawer.parentElement.classList.contains('open') ? opened(drawer) : 0) - drawer.offsetHeight, 0);
  const whole = (group) => [...group.firstElementChild.children].reduce((sum, part) => sum + part.offsetHeight, drawers(group));
  const beside = [...scroll.children].filter((part) => part !== content).reduce((sum, part) => sum + part.offsetHeight, 0);
  return Math.min(parseFloat(getComputedStyle(scroll).maxHeight) || Infinity, groups(content).reduce((sum, group) => sum + whole(group), beside));
}

/** Whether a line that stands at `top` lies within `port`, the part of the list that is seen. */
const inSight = ({ top, height }, port) => top < port.bottom && top + height > port.top;

/** The apps that are put away with fewer lines than they had. What is left of them would jump together: it is not seen, and all of them fades where it stood. */
function emptied(was, now, content) {
  const away = [...was.keys()].filter((node) => !was.get(node).group && !now.has(node));
  const fewer = away.filter((group) => [...was].some(([line, place]) => place.group === group && !content.contains(line)));
  for (const group of fewer) goes(group, group.animate([{ opacity: 0 }, { opacity: 0 }], UNFOLD));
  return fewer;
}

/** Lines that are gone fade where they stood, in the layer beside the list. */
function leaveBehind(lines, scroll, port) {
  const off = scroll.scrollTop - port.top;
  const copies = lines.map(([line, { top }]) => {
    const copy = line.cloneNode(true);
    copy.classList.remove('arrive', 'opens');
    Object.assign(copy.style, { position: 'absolute', top: px(top + off) });
    return copy;
  });
  scroll.querySelector('.ghosts').append(...copies);
  for (const copy of copies) fade(copy, [{ opacity: 1, filter: 'blur(0)' }, { opacity: 0, filter: 'blur(3px)' }], { duration: 170, easing: OUT });
}

/** The glides each group's lines are on. While they are, the group does not cut them off at its own end. */
const loose = new WeakMap();
function loosen(group, glides) {
  loose.set(group, glides);
  group.classList.add('loose');
  Promise.allSettled(glides.map((one) => one.finished)).then(() => { if (loose.get(group) === glides) group.classList.remove('loose'); });
}

/** Bring one group from where it stood to where it stands. `rose` says that it has gone up among those that stayed. Answers what moves. */
function settle(group, was, now, rose, port) {
  if (rose || was.get(group).faint) {
    // The app that has just spoken does not fly to the top: it comes into focus there, once the others have made way. So
    // does one that the next has overtaken before it was in sight, in the place it has now.
    return [goes(group, group.animate([{ opacity: 0, filter: 'blur(5px)', transform: 'translateY(-7px)' }, { opacity: 1, filter: 'blur(0)', transform: 'none' }], FOCUS))];
  }
  const by = was.get(group).top - now.get(group).top;
  // A long list goes on far below the edge: what is out of sight before and after is simply where it is.
  const seen = [...group.querySelectorAll(LINES)].filter((line) => was.has(line) && [was, now].some((then) => inSight(then.get(line), port)));
  const own = seen.map((line) => [line, was.get(line).top - now.get(line).top - by]).filter(([, off]) => Math.abs(off) > 1);
  const glides = own.map(([line, off]) => glide(line, off));
  if (glides.length) loosen(group, glides);
  return Math.abs(by) > 1 ? [glide(group, by), ...glides] : glides;
}

/**
 * Put a list in order with `arrange` so that nothing jumps. `scroll` holds the list, `content`, and beside it a layer named
 * `ghosts`. Answers a promise that is kept once all of it is at rest, or something else has taken over.
 */
export function inOrder(scroll, content, arrange) {
  if (still() || !content.isConnected) {
    arrange();
    return Promise.resolve();
  }
  const tall = () => scroll.getBoundingClientRect().height;
  const [was, high] = [standing(content), tall()];
  arrange();
  // What was on its way goes on from where it is: its way is called off, and a new one begins there.
  for (const node of [scroll, ...content.children, ...was.keys()]) ways.get(node)?.cancel();
  const [now, natural, rest, { top }] = [standing(content), tall(), resting(scroll, content), scroll.getBoundingClientRect()];
  const port = { top, bottom: top + Math.max(high, rest) };
  // Where the styles open one app and shut another the edge has a way of its own: the lists go on below it, and would hurry it.
  const swapped = [...was].some(([node, place]) => !place.group && !now.has(node)) || groups(content).some((group) => !was.has(group));
  const edge = swapped || Math.abs(high - natural) > 1 ? [drawEdge(scroll, high, rest, swapped || Math.abs(rest - natural) > 1)] : [];
  const fewer = emptied(was, now, content);
  leaveBehind([...was].filter(([node, place]) => place.height && inSight(place, port) && (!content.contains(node) || fewer.includes(place.group))), scroll, port);
  // Who has gone up is counted among those that are there before and after: that others were put away is no news of them.
  const stayed = [...was.keys()].filter((node) => now.has(node) && !was.get(node).group);
  const settled = groups(content).filter((group) => was.has(group)).flatMap((group, at) => settle(group, was, now, at < stayed.indexOf(group), port));
  return Promise.allSettled([...edge, ...settled].map((way) => way.finished));
}
