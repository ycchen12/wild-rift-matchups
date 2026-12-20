const tierOrder = ['S+', 'S', 'A', 'B', 'C'];

function averageTier(tiers) {
  const ranks = Object.values(tiers).map((tier) => tierOrder.indexOf(tier)).filter((rank) => rank >= 0);
  return ranks.length ? ranks.reduce((sum, rank) => sum + rank, 0) / ranks.length : tierOrder.length;
}

function matches(relations, team) {
  return Object.fromEntries(Object.entries(relations)
    .filter(([slug, sources]) => team.has(slug) && sources.length)
    .map(([slug, sources]) => [slug, [...new Set(sources)]]));
}

function evaluate(profile, allies, enemies) {
  const { slug, role, form, tiers } = profile;
  const synergies = matches(profile.synergies, allies);
  const counters = matches(profile.counters, enemies);
  const counteredBy = matches(profile.counteredBy, enemies);
  const conflicts = {};
  for (const target of Object.keys(counters)) {
    if (!Object.hasOwn(counteredBy, target)) continue;
    conflicts[target] = { counters: counters[target], counteredBy: counteredBy[target] };
    delete counters[target];
    delete counteredBy[target];
  }

  const favorable = [...Object.values(synergies), ...Object.values(counters)];
  const score = favorable.length - Object.keys(counteredBy).length;
  return {
    result: { slug, role, form, tiers, score, synergies, counters, counteredBy, conflicts },
    favorable: favorable.length,
    consensus: favorable.filter((sources) => sources.includes('fire') && sources.includes('guides')).length,
    tier: averageTier(tiers),
  };
}

export function rankDraft(data, role, allies, enemies) {
  const team = new Set(allies);
  const opponents = new Set(enemies);
  const ranked = data.profiles
    .filter((p) => p.role === role && !team.has(p.slug) && !opponents.has(p.slug))
    .map((p) => evaluate(p, team, opponents))
    .sort((a, b) => b.result.score - a.result.score
      || b.favorable - a.favorable
      || b.consensus - a.consensus
      || a.tier - b.tier
      || data.champions[a.result.slug].name.localeCompare(data.champions[b.result.slug].name, 'en'));

  // Sort forms independently so only the strongest form represents each champion.
  const best = new Map();
  for (const { result } of ranked) {
    if (!best.has(result.slug)) best.set(result.slug, result);
  }
  return [...best.values()];
}
