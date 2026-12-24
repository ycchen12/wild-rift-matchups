import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { createChampionSearch, recentTerms } from '../docs/assets/champion-search.mjs';

const read = path => JSON.parse(readFileSync(new URL(path, import.meta.url), 'utf8'));
const { champions } = read('../data/matchups.json');
const aliases = read('../data/champion-aliases.json');
const simplified = read('../data/champion-names-zh-Hans.json');
const roster = Object.fromEntries(champions.map(({ slug, name, zh }) =>
  [slug, [name, zh, simplified[slug], ...aliases[slug]]]));
const search = createChampionSearch(roster);
const results = input => Object.keys(roster).filter(search(input).matches).sort();

test('every champion is searchable by name, slug and each listed alias', () => {
  assert.deepEqual(Object.keys(aliases).sort(), Object.keys(roster).sort());
  assert.deepEqual(Object.keys(simplified).sort(), Object.keys(roster).sort());
  for (const [slug, terms] of Object.entries(roster)) {
    assert.ok(Array.isArray(aliases[slug]) && aliases[slug].length, slug);
    for (const term of [slug, ...terms]) {
      const { query, matches } = search(term);
      assert.ok(query && matches(slug), slug + ' / ' + term);
    }
  }
});

test('an exact nickname keeps other champions whose nicknames contain it', () => {
  assert.deepEqual(results('老鼠'), ['kennen', 'twitch']);
  assert.deepEqual(results('電老鼠'), ['kennen']);
  assert.deepEqual(results('电老鼠'), ['kennen']);
  assert.deepEqual(results('刀妹'), ['gwen', 'irelia']);
  assert.deepEqual(results('小法'), ['veigar']);
});

test('Traditional, Simplified, mixed script and regional names search the same roster', () => {
  for (const [slug, terms] of Object.entries({
    veigar: ['小法師', '小法师', '邪惡小法师', '維迦', '维迦'],
    'miss-fortune': ['女槍', '女枪', '厄運小姐', '厄运小姐', '好运姐'],
    'master-yi': ['劍聖', '剑圣', '劍圣', '易大师'],
    yasuo: ['犽宿', '亞索', '亚索', '快樂風男', '快乐风男'],
    blitzcrank: ['機器人', '机器人', '蒸汽機器人'],
    'lee-sin': ['李星', '李青', '盲僧', '盲眼僧侣'],
    jinx: ['吉茵珂絲', '吉茵珂丝', '金克絲', '金克丝'],
  })) {
    for (const term of terms) assert.deepEqual(results(term), [slug], term);
  }
});

test('English abbreviations ignore case, full-width forms, punctuation and spaces', () => {
  for (const [input, slug] of Object.entries({
    ' ｍ．Ｆ ': 'miss-fortune', 'Miss Fortune': 'miss-fortune', 'Kha’Zix': 'khazix',
    'A Sol': 'aurelion-sol', tf: 'twisted-fate', J4: 'jarvan-iv', K6: 'khazix',
    WW: 'warwick', 'Lee-Sin': 'lee-sin', 'Nunu & Willump': 'nunu-amp-willump',
  })) assert.deepEqual(results(input), [slug], input);
});

test('reset returns the full roster and queries never span different aliases', () => {
  assert.equal(results('').length, champions.length);
  assert.equal(search('  - ').query, '');
  assert.deepEqual(results('小法師小法'), []);
  assert.deepEqual(results('unknown champion'), []);
});

test('recent searches keep the newest five distinct terms with their original spelling', () => {
  assert.deepEqual(recentTerms(['  小法師 ', 'MF', '小法师', ' ｍ．Ｆ ', 'J4', '老鼠', '阿璃', '電老鼠']),
    ['小法師', 'MF', 'J4', '老鼠', '阿璃']);
});

test('malformed, empty and oversized history entries are skipped', () => {
  assert.deepEqual(recentTerms(null), []);
  assert.deepEqual(recentTerms('J4'), []);
  assert.deepEqual(recentTerms([false, {}, '  ', '---', 'a'.repeat(65), '李星']), ['李星']);
});
