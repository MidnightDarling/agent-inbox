// Made-up work for looking at the panel by hand (mock.js): two running conversations, and the ways that
// led to two replies. The words an agent chose itself are given for each language; the rest the panel says (strings-way.js).

import { FIRST } from './mock-words.js';

const SAID = {
  'zh-CN': { shop: '修复结账崩溃', plan: ['看错误报告', '重现结账崩溃', '改结账表单', '写更新说明', '开合并请求'], deeds: ['跑全部测试'], render: '渲染 6 张定格截图', look: '在浏览器里看一遍' },
  'zh-TW': { shop: '修復結帳當機', plan: ['看錯誤報告', '重現結帳當機', '改結帳表單', '寫更新說明', '開合併請求'], deeds: ['跑全部測試'], render: '渲染 6 張定格截圖', look: '在瀏覽器裡看一遍' },
  en: { shop: 'Fix the checkout crash', plan: ['Read the bug report', 'Reproduce the crash', 'Mend the checkout form', 'Write the release note', 'Open a pull request'], deeds: ['Run all the tests'], render: 'Render 6 still frames', look: 'Look at it in the browser' },
  de: { shop: 'Absturz an der Kasse beheben', plan: ['Fehlerbericht lesen', 'Absturz nachstellen', 'Kassenformular reparieren', 'Änderung beschreiben', 'Pull Request öffnen'], deeds: ['Alle Tests ausführen'], render: '6 Standbilder rendern', look: 'Im Browser ansehen' },
};

const step = (does, what = '', more = {}) => ({ does, what, count: 1, more: 0, less: 0, bad: false, took: 0, ...more });
const stage = (kind, more) => ({ kind, said: '', deeds: [], ...step('use'), ...more });

const wordsFor = (language) => SAID[language] ?? SAID[FIRST];

/** Who is at work, `more` actions further on than at first. */
export function working(now, language, more = 0) {
  const { shop, plan, deeds, look } = wordsFor(language);
  const tools = [step('action', 'Read', { took: 2, running: false }), step('action', 'Terminal', { running: true })];
  const kinds = ['past', 'past', 'here', 'ahead', 'ahead'];
  const took = [8, 26, 0, 0, 0];
  return [{ id: 'live:demo', app: 'claude', thread: 'demo-shop', title: shop, at: now, way: {
    model: 'Opus 5.6', calls: 33 + more, earlier: 0, took: null, began: now - 68, waits: false,
    stages: plan.map((said, at) => stage(kinds[at], { said, took: took[at], deeds: at === 2 ? [step('read', 'cart.ts', { took: 1 }), step('edit', 'cart.ts', { more: 18, less: 3 }), step('run', deeds[0])] : [] })),
  } }, { id: 'live:demo-build', app: 'build', thread: 'build:example', title: look, at: now - 1, way: {
    model: 'Opus 4.7', badge: 'claude', calls: tools.length, earlier: 0, took: null, began: now - 10, waits: false,
    stages: [stage('here', { does: 'work', deeds: tools })], tools,
  } }];
}

/** The ways to made-up replies, by the reply's id. */
export function ways(language) {
  const { render, look } = wordsFor(language);
  return {
    c1: { model: 'Fable 5.2', calls: 33, earlier: 28, took: 254, began: 1, waits: false, stages: [
      stage('past', { does: 'read', count: 12, took: 14 }), stage('past', { does: 'edit', what: 'system_macos.py', more: 41, less: 17 }), stage('past', { does: 'run', what: wordsFor(language).deeds[0], took: 41 })] },
    c2: { model: 'Fable 5.2', calls: 18, earlier: 0, took: 182, began: 1, waits: false, stages: [
      stage('past', { does: 'read', count: 7, took: 12 }), stage('past', { does: 'edit', what: 'field.js', more: 64, less: 21 }), stage('past', { does: 'run', what: render, bad: true, took: 4 }),
      stage('past', { does: 'run', what: render, took: 12 }), stage('past', { does: 'run', what: look, took: 20 })] },
  };
}
