// The leave of one app, mounted on a stand-in page and joined to the decisions as the first run joins them:
// what its vendor line shows, and what its key sends, when the window answers late.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { mountLeave } from '../first/leave.js';
import { TEXTS } from '../first/strings.js';
import { deciding } from '../first/who.js';
import { page } from './standin.js';

const kept = (connected, asking, saved = true) => ({ connected, asking, saved });
const settled = () => new Promise((resolve) => { setTimeout(resolve, 0); });

/** Antigravity's leave on the page, or that of another `app`, with a window whose answers the test gives one by one. */
function sheetOf(t, app, language = 'en') {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  const [root, within] = [document.createElement('div'), document.createElement('div')];
  document.body.append(within);
  within.append(root);
  const asked = [];
  const ask = (action) => (...values) => new Promise((answer) => { asked.push({ action, values, answer }); });
  const state = { app: { id: 'ag', label: 'Antigravity', usage: 'asks', ...app } };
  const open = () => leave.show(state.app, 0, null);
  const acts = deciding({
    host: { connect: ask('connect'), allow: ask('allow') },
    get: () => state.app,
    set: (id, fields) => { state.app = { ...state.app, ...fields }; },
    choose: (id) => (id === null ? leave.hide() : open()),
    struck: () => {},
    refused: open,
  });
  const leave = mountLeave(root, within, { text: TEXTS[language], connect: acts.connect, disconnect: acts.disconnect, allow: acts.allow });
  const line = () => root.querySelector('.ck[role=switch]');
  const shows = () => [line().getAttribute('aria-checked'), line().disabled];
  return { root, asked, acts, leave, open, line, shows, key: () => root.querySelector('.leave-foot button') };
}

test('a vendor line switched on shows it at once, and stays on when the window kept it', async (t) => {
  const sheet = sheetOf(t, { connected: true, asking: false });
  sheet.open();
  assert.deepEqual(sheet.shows(), ['false', false]);
  sheet.line().click();
  assert.deepEqual(sheet.shows(), ['true', true]);
  sheet.asked[0].answer(kept(true, true));
  await sheet.acts.idle();
  assert.deepEqual(sheet.shows(), ['true', true]);
});

test('a sheet put away and opened again while its switch is being saved shows what was kept', async (t) => {
  const sheet = sheetOf(t, { connected: true, asking: false });
  sheet.open();
  sheet.line().click();
  sheet.leave.hide();
  sheet.open();
  assert.deepEqual(sheet.shows(), ['false', false], 'not yet kept, the line is as the page last knew it');
  sheet.asked[0].answer(kept(true, true));
  await sheet.acts.idle();
  assert.deepEqual(sheet.shows(), ['true', true], 'the same connection, and the leave still stands');
});

test('leave given to a connection that was ended since is not shown on the sheet for the next one, nor sent with it', async (t) => {
  const sheet = sheetOf(t, { connected: true, asking: false });
  sheet.open();
  sheet.line().click();
  sheet.key().click();
  sheet.open();
  assert.equal(sheet.key().textContent, TEXTS.en.connect);
  sheet.asked[0].answer(kept(true, true));
  await settled();
  sheet.asked[1].answer(kept(false, false));
  await sheet.acts.idle();
  assert.deepEqual(sheet.shows(), ['false', false], 'the line is off and can still be switched');
  sheet.key().click();
  assert.deepEqual(sheet.asked.map((call) => [call.action, ...call.values]),
    [['allow', 'ag'], ['connect', 'ag', false, false], ['connect', 'ag', true, false]], 'connecting again asks for no leave that was not chosen for it');
});

test('a switch pressed again on the sheet opened anew is the one whose answer counts', async (t) => {
  const sheet = sheetOf(t, { connected: true, asking: false });
  sheet.open();
  sheet.line().click();
  sheet.leave.hide();
  sheet.open();
  sheet.line().click();
  sheet.asked[0].answer(kept(true, true));
  await settled();
  assert.deepEqual(sheet.shows(), ['true', true]);
  sheet.asked[1].answer(kept(true, false, false));
  await sheet.acts.idle();
  assert.deepEqual(sheet.shows(), ['false', false], 'the newer answer says it was not kept');
});

test('a switch the window could not keep goes off again on the sheet it was pressed in', async (t) => {
  const sheet = sheetOf(t, { connected: true, asking: false });
  sheet.open();
  sheet.line().click();
  sheet.asked[0].answer(false);
  await sheet.acts.idle();
  assert.deepEqual(sheet.shows(), ['false', false]);
});

test('a sheet that is put away gives the focus it held back to the name it was opened from, and takes none that it did not hold', (t) => {
  const sheet = sheetOf(t, { connected: true, asking: false });
  const [name, elsewhere] = [document.createElement('button'), document.createElement('button')];
  document.body.append(name, elsewhere);
  sheet.leave.show({ id: 'ag', label: 'Antigravity', usage: 'asks', connected: true, asking: false }, 0, name);
  assert.equal(document.activeElement, sheet.key(), 'opened, its key has the focus');
  sheet.leave.hide();
  assert.equal(document.activeElement, name);
  sheet.leave.show({ id: 'ag', label: 'Antigravity', usage: 'asks', connected: true, asking: false }, 0, name);
  elsewhere.focus();
  sheet.leave.hide();
  assert.equal(document.activeElement, elsewhere, 'a press somewhere else keeps the focus where it went');
});

test('an app with both local records and a vendor tool shows both lines and lets the vendor line be switched', async (t) => {
  const sheet = sheetOf(t, { id: 'gpt', label: 'ChatGPT', usage: 'both', connected: false, asking: false });
  sheet.open();
  assert.equal(document.body.querySelector('.leave-lines').children.length, 3);
  assert.deepEqual(sheet.shows(), ['false', false]);
  sheet.line().click();
  assert.deepEqual(sheet.shows(), ['true', false]);
});

test('the leave for Claude says that the steps on the way to a reply are read, and that of no other app does', (t) => {
  const STEPS = { 'zh-CN': '步骤', en: 'steps', de: 'Schritte' };
  for (const [language, word] of Object.entries(STEPS)) {
    for (const [id, says] of [['claude', true], ['gpt', false], ['ag', false], ['grok', false], ['hermes', false]]) {
      const sheet = sheetOf(t, { id, label: id, usage: 'here', connected: false, asking: false }, language);
      sheet.open();
      const [replies, usage] = sheet.root.querySelectorAll('.leave-what').map((line) => line.children[1].textContent);
      assert.equal(replies.includes(word), says, `${language}, ${id}: ${replies}`);
      assert.ok(usage, 'its usage has a line as well');
    }
  }
});

test('the leave for Grok names Grok Bot, whose records are read, and does not promise what was said in a terminal', (t) => {
  globalThis.document = page();
  t.after(() => { delete globalThis.document; });
  for (const text of Object.values(TEXTS)) {
    const says = (id) => {
      const [root, within] = [document.createElement('div'), document.createElement('div')];
      document.body.append(within);
      within.append(root);
      mountLeave(root, within, { text, connect: () => {}, disconnect: () => {}, allow: () => {} }).show({ id, label: id, usage: 'both', connected: false, asking: false }, 0, null);
      return root.querySelector('.leave-lines').children.map((row) => row.querySelector('.leave-what').children[1].textContent);
    };
    assert.deepEqual(says('gpt'), [text.replies, text.usageHere, text.usageAsks]);
    const [replies, here, asks] = says('grok');
    assert.deepEqual([replies, here].map((what) => what.includes('Grok Bot')), [true, true]);
    assert.equal(asks, text.usageAsks);
  }
});

test('the line on the sheet of Hermes names the plan that is asked for, and says that others may share it', (t) => {
  const { root, leave } = sheetOf(t, { id: 'hermes', label: 'Hermes' });
  leave.show({ id: 'hermes', label: 'Hermes', usage: 'asks', connected: false, asking: false }, 0, null);
  // A stand-in tells its own text only, so the words of all its parts are put together.
  const words = (node) => [node.textContent, ...node.children.map(words)].join(' ');
  const said = () => words(root.querySelector('.leave-lines'));
  assert.match(said(), /Have hermes ask for the usage of a Kimi plan/);
  assert.doesNotMatch(said(), /vendor's own tool/);
  leave.show({ id: 'ag', label: 'Antigravity', usage: 'asks', connected: false, asking: false }, 0, null);
  assert.match(said(), /Ask its vendor's own tool for the usage/);
  for (const text of Object.values(TEXTS)) assert.match(text.usagePlans.hermes.tip, /Kimi/);
});
