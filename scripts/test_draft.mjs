import test from 'node:test';
import assert from 'node:assert/strict';
import { createDraftEditor, recommendedCount } from '../docs/assets/draft.mjs';
import { rankDraft, scoreLineups } from '../docs/assets/draft-ranking.mjs';

const fire = ['fire'];
const guides = ['guides'];
const both = ['fire', 'guides'];

function profile(slug, options = {}) {
  return { slug, role: 'mid', form: '', tiers: {}, synergies: {}, counters: {}, counteredBy: {}, ...options };
}

function draft(...profiles) {
  const champions = Object.fromEntries(profiles.map(({ slug }) => [slug, { name: slug }]));
  return { champions, profiles };
}

test('editing replaces the clicked slot, skips occupied slots and wraps without committing', () => {
  const state = { role: 'mid', allies: ['', 'a', 'b', ''], enemies: ['x', '', '', '', ''] };
  const { teams, next, toggle } = createDraftEditor(state, 'allies', 1);
  assert.deepEqual(next, { allies: 1, enemies: 1 });
  toggle('allies', 'c');
  assert.deepEqual(teams.allies, ['', 'c', 'b', '']);
  assert.equal(next.allies, 3);
  toggle('allies', 'd');
  assert.equal(next.allies, 0);
  toggle('enemies', 'a');
  assert.deepEqual(teams.enemies, ['x', 'a', '', '', '']);
  assert.deepEqual(state, { role: 'mid', allies: ['', 'a', 'b', ''], enemies: ['x', '', '', '', ''] });
});

test('full teams reject new picks but allow removal and moving a champion across teams', () => {
  const state = { role: 'mid', allies: ['a', 'b', 'c', 'd'], enemies: ['x', 'y', 'z', 'w', ''] };
  const { teams, next, canPick, toggle } = createDraftEditor(state, 'enemies', 4);
  assert.equal(next.allies, -1);
  assert.equal(canPick('enemies', 'b'), false);
  toggle('enemies', 'b');
  assert.equal(teams.enemies[4], '');
  assert.equal(canPick('allies', 'e'), false);
  toggle('allies', 'e');
  assert.deepEqual(teams.allies, ['a', 'b', 'c', 'd']);
  assert.equal(canPick('allies', 'b'), true);
  toggle('allies', 'b');
  assert.equal(next.allies, 1);
  assert.equal(canPick('enemies', 'b'), true);
  toggle('enemies', 'b');
  assert.equal(next.enemies, -1);
  toggle('enemies', 'y');
  toggle('allies', 'y');
  assert.deepEqual(teams, { allies: ['a', 'y', 'c', 'd'], enemies: ['x', '', 'z', 'w', 'b'] });
});

test('recommendations include every positive score or the entire list when none are positive', () => {
  const count = (...scores) => recommendedCount(scores.map((score) => ({ score })));
  assert.equal(count(4, 3, 2, 2, 1, 1, 1, 1, 0, -1), 8);
  assert.equal(count(0, 0, -1), 3);
  assert.equal(count(-1, -2), 2);
  assert.equal(count(), 0);
});

test('excludes picked champions and counts each matching champion once', () => {
  const data = draft(profile('ally'), profile('enemy'), profile('candidate', {
    synergies: { ally: both, enemy: guides },
    counters: { ally: fire, enemy: ['fire', 'fire'], absent: guides },
    counteredBy: { threat: both, absent: fire },
  }));
  const results = rankDraft(data, 'mid', ['ally', 'ally'], ['enemy', 'enemy', 'threat']);
  assert.deepEqual(results, [{
    slug: 'candidate', role: 'mid', form: '', tiers: {}, score: 1,
    synergies: { ally: both }, counters: { enemy: fire }, counteredBy: { threat: both }, conflicts: {},
  }]);
});

test('same-source and cross-source conflicts are neutral and leave the data intact', () => {
  const data = draft(profile('a', {
    counters: { x: fire, y: both }, counteredBy: { x: guides, y: fire, z: fire },
  }));
  const [row] = rankDraft(data, 'mid', [], ['x', 'y', 'z']);
  assert.equal(row.score, -1);
  assert.deepEqual(row.counters, {});
  assert.deepEqual(row.counteredBy, { z: fire });
  assert.deepEqual(row.conflicts, {
    x: { counters: fire, counteredBy: guides }, y: { counters: both, counteredBy: fire },
  });
  assert.deepEqual(data.profiles[0].counters, { x: fire, y: both });
});

test('empty draft ranks by mean available tier, then English name, with unrated last', () => {
  const data = draft(profile('unrated'), profile('lowest', { tiers: { guides: 'C' } }),
    profile('a', { tiers: { fire: 'S+', guides: 'A' } }), profile('b', { tiers: { guides: 'S' } }),
    profile('best', { tiers: { fire: 'S+' } }));
  data.champions.a.name = 'Zed';
  data.champions.b.name = 'Ahri';
  const rows = rankDraft(data, 'mid', [], []);
  assert.deepEqual(rows.map((row) => row.slug), ['best', 'b', 'a', 'lowest', 'unrated']);
  assert.ok(rows.every((row) => row.score === 0));
});

test('equal scores favor the higher average tier even when both sources back a lower-tier pick', () => {
  const duo = (slug, fireTier, guidesTier, sources) => profile(slug, {
    role: 'duo', tiers: { fire: fireTier, guides: guidesTier }, synergies: { morgana: sources },
  });
  const data = draft(
    duo('caitlyn', 'B', 'A', both),
    duo('draven', 'B', 'A', guides),
    duo('jinx', 'A', 'A', fire),
    duo('jhin', 'A', 'A', guides),
    duo('xayah', 'S', 'S', fire),
  );
  const rows = rankDraft(data, 'duo', ['morgana', 'nasus', 'aurora'], []);
  assert.ok(rows.every((row) => row.score === 1));
  assert.deepEqual(rows.map((row) => row.slug), ['xayah', 'jhin', 'jinx', 'caitlyn', 'draven']);
});

test('score outranks tier, then favorable count and agreement break remaining ties', () => {
  const data = draft(
    profile('tier', { counters: { x: fire }, tiers: { fire: 'S+' } }),
    profile('agreement', { synergies: { ally: both } }),
    profile('more', { counters: { x: fire, y: guides }, counteredBy: { z: both } }),
    profile('alpha', { synergies: { ally: fire } }),
    profile('highest', { counters: { x: fire, y: fire } }),
  );
  const rows = rankDraft(data, 'mid', ['ally'], ['x', 'y', 'z']);
  assert.deepEqual(rows.map((row) => row.slug), ['highest', 'tier', 'more', 'agreement', 'alpha']);
});

test('uses only the requested role and the best individual form, never a merged profile', () => {
  const data = draft(
    profile('kayn', { role: 'jungle', form: 'rhaast', counters: { x: fire } }),
    profile('kayn', { role: 'jungle', form: 'shadow-assassin', counters: { y: both } }),
    profile('zed', { role: 'jungle', counteredBy: { x: fire } }),
    profile('zed', { counters: { x: fire, y: guides } }),
  );
  const rows = rankDraft(data, 'jungle', [], ['x', 'y']);
  assert.deepEqual(rows.map(({ slug, form, score }) => [slug, form, score]),
    [['kayn', 'shadow-assassin', 1], ['zed', '', -1]]);
  assert.equal(rankDraft(data, 'jungle', [], ['x'])[0].form, 'rhaast');
  assert.deepEqual(rankDraft(data, 'jungle', ['kayn'], ['zed']), []);
});

test('lineups count one mirrored matchup across roles, forms, sources and inverse evidence', () => {
  const direct = profile('a', { counters: { b: both } });
  const inverse = profile('b', { counteredBy: { a: guides } });
  const forms = ['red', 'blue'].map((form) => profile('a', { form, role: 'jungle', counters: { b: fire } }));
  for (const data of [draft(direct, profile('b')), draft(profile('a'), inverse), draft(direct, inverse, ...forms)]) {
    const { allies, enemies } = scoreLineups(data, ['a'], ['b']);
    assert.deepEqual(allies, { score: 1, heroes: [
      { slug: 'a', score: 1, reasons: [{ kind: 'counters', target: 'b', points: 1 }] },
    ] });
    assert.deepEqual(enemies, { score: -1, heroes: [
      { slug: 'b', score: -1, reasons: [{ kind: 'counteredBy', target: 'a', points: -1 }] },
    ] });
  }
});

test('one-sided synergy rewards both teammates, skips self, opponents and empty slots', () => {
  const data = draft(profile('a', { synergies: { a: fire, b: both, x: guides }, counters: { b: fire } }),
    profile('b'), profile('x'), profile('neutral'));
  const { allies, enemies } = scoreLineups(data, ['', 'b', 'neutral', 'a'], ['x', '']);
  assert.deepEqual(allies, { score: 2, heroes: [
    { slug: 'b', score: 1, reasons: [{ kind: 'synergies', target: 'a', points: 1 }] },
    { slug: 'neutral', score: 0, reasons: [] },
    { slug: 'a', score: 1, reasons: [{ kind: 'synergies', target: 'b', points: 1 }] },
  ] });
  assert.deepEqual(enemies, { score: 0, heroes: [{ slug: 'x', score: 0, reasons: [] }] });
  assert.deepEqual(scoreLineups(data, [], ['', '']).enemies, { score: 0, heroes: [] });
});

test('opposite verdicts across roles give both champions one neutral conflict', () => {
  const data = draft(profile('a', { counters: { b: fire } }),
    profile('a', { role: 'baron', counteredBy: { b: guides } }), profile('b'));
  const { allies, enemies } = scoreLineups(data, ['b'], ['a']);
  for (const [team, target] of [[allies, 'a'], [enemies, 'b']]) {
    assert.equal(team.score, 0);
    assert.equal(team.heroes[0].score, 0);
    assert.deepEqual(team.heroes[0].reasons, [{ kind: 'conflicts', target, points: 0 }]);
  }
});
