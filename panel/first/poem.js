// Reading HOWL.md into its parts. Not a word is changed: a line of the poem is the file's line, spaces and all.
// Only what the file uses to set the text (the sign before the title, the stars around a slanted line, the
// rules between the parts) is taken as setting, and is not shown as text.

const RULE = '---';
const slanted = (line) => line.replace(/^\*(.*)\*$/, '$1');
const blocks = (lines) => lines.join('\n').replace(/^\n+|\n+$/g, '').split(/\n{2,}/).map((block) => block.split('\n'));

/** The poem's title, its dedication, its stanzas as lists of lines, and the lines it is signed with. */
export function read(text) {
  const lines = text.replace(/\n+$/, '').split('\n');
  const rules = lines.flatMap((line, at) => (line === RULE ? [at] : []));
  if (rules.length !== 2) throw new Error('The poem is not set as a head, a body and a signature.');
  const [head, body, foot] = [lines.slice(0, rules[0]), lines.slice(rules[0] + 1, rules[1]), lines.slice(rules[1] + 1)];
  const named = head.filter((line) => line.trim() !== '');
  if (named.length !== 2 || !named[0].startsWith('# ')) throw new Error('The poem has no title and dedication.');
  return {
    title: named[0].slice(2),
    dedication: slanted(named[1]),
    stanzas: blocks(body),
    signature: blocks(foot).map((block) => slanted(block.join('\n'))),
  };
}

/** The file a poem was read from, written out again from its parts: the check that reading lost nothing. */
export function written(poem) {
  const body = poem.stanzas.map((stanza) => stanza.join('\n')).join('\n\n');
  const signed = poem.signature.map((line) => `*${line}*`).join('\n\n');
  return `# ${poem.title}\n\n*${poem.dedication}*\n\n${RULE}\n\n${body}\n\n${RULE}\n\n${signed}\n`;
}

/**
 * Every line the page shows, in the order it is said: `kind` is title, dedication, line or signature, `stanza`
 * counts the groups of lines, and `first` marks the line that opens its group.
 */
export function lines(poem) {
  const said = [{ text: poem.title, kind: 'title' }, { text: poem.dedication, kind: 'dedication' }];
  const groups = [...said.map((line) => [line]), ...poem.stanzas.map((stanza) => stanza.map((text) => ({ text, kind: 'line' }))),
    ...poem.signature.map((text) => [{ text, kind: 'signature' }])];
  return groups.flatMap((group, stanza) => group.map((line, at) => ({ ...line, stanza, first: at === 0 })));
}
