function setupRoleFilters(scope, roleAttribute, render, syncParams = () => {}) {
  const options = [...scope.querySelectorAll(`[${roleAttribute}]`)].map((button) => ({
    button,
    role: button.getAttribute(roleAttribute),
  }));
  const multi = scope.querySelector('[data-role-multi]');
  const available = new Set(options.map((option) => option.role));
  available.delete('all');
  const parameters = new URLSearchParams(location.search);
  let selected = new Set(parameters.getAll('role').filter((role) => available.has(role)));
  multi.checked = parameters.get('multi') === '1' || selected.size > 1;
  const matchesRole = (role) => selected.size === 0 || selected.has(role);
  const refresh = () => render(matchesRole);

  function updateLocation() {
    const url = new URL(location.href);
    url.searchParams.delete('role');
    for (const role of selected) url.searchParams.append('role', role);
    if (multi.checked) url.searchParams.set('multi', '1');
    else url.searchParams.delete('multi');
    syncParams(url.searchParams);
    history.replaceState(null, '', url);
  }

  function applySelection() {
    for (const { button, role } of options) {
      const pressed = role === 'all' ? selected.size === 0 : selected.has(role);
      button.setAttribute('aria-pressed', String(pressed));
    }
    refresh();
  }

  for (const { button, role } of options) {
    button.addEventListener('click', () => {
      if (role === 'all') selected.clear();
      else if (!multi.checked) selected = new Set([role]);
      else if (selected.has(role)) selected.delete(role);
      else selected.add(role);
      applySelection();
      updateLocation();
    });
  }
  multi.addEventListener('change', () => {
    if (!multi.checked) selected = new Set([...selected].slice(-1));
    applySelection();
    updateLocation();
  });
  applySelection();
  return { refresh, updateLocation };
}

export function setupTierList(root, championSearch, setupSearchHistory) {
  const tools = root.querySelector('[data-catalog-tools]');
  const search = root.querySelector('[data-champion-search]');
  const rows = [...root.querySelectorAll('.tier-row')].map((row) => ({
    element: row,
    cards: [...row.querySelectorAll('.tier-card')].map((card) => ({
      element: card,
      role: card.dataset.role,
      slug: card.dataset.slug,
    })),
  }));
  const status = root.querySelector('[data-count]');
  const empty = root.querySelector('[data-empty]');
  search.value = new URLSearchParams(location.search).get('q') ?? '';

  function update(matchesRole) {
    const { matches } = championSearch(search.value);
    let visible = 0;
    for (const { element, cards } of rows) {
      let rowCount = 0;
      for (const card of cards) {
        const match = matchesRole(card.role) && matches(card.slug);
        card.element.hidden = !match;
        rowCount += Number(match);
      }
      element.hidden = rowCount === 0;
      visible += rowCount;
    }
    status.textContent = window.riftI18n.t(`共 ${visible} 筆`, `共 ${visible} 条`,
      `${visible} ${visible === 1 ? 'result' : 'results'}`);
    empty.hidden = visible !== 0;
  }

  function syncSearch(parameters) {
    const query = search.value.trim();
    if (query) parameters.set('q', query);
    else parameters.delete('q');
  }

  const { refresh, updateLocation } = setupRoleFilters(tools, 'data-filter', update, syncSearch);
  setupSearchHistory(search, () => empty.hidden);
  document.addEventListener('rift-languagechange', refresh);
  search.addEventListener('input', refresh);
  search.addEventListener('change', updateLocation);
  tools.hidden = false;
}

function setupChampion(root) {
  const navigation = root.querySelector('[data-position-nav]');
  if (!navigation) return;
  const rows = [...root.querySelectorAll('[data-position]')];
  const tiers = [...root.querySelectorAll('[data-tier-role]')].map((badge) => ({
    role: badge.dataset.tierRole,
    // A Guides link is specific to its role. Fire shares one link across roles.
    element: badge.closest('[data-tier-source="guides"]') ?? badge,
  }));

  setupRoleFilters(navigation, 'data-position-filter', (matchesRole) => {
    for (const row of rows) {
      row.hidden = !matchesRole(row.dataset.position);
    }
    for (const { role, element } of tiers) {
      element.hidden = !matchesRole(role);
    }
  });
  navigation.hidden = false;
}

const champion = document.querySelector('[data-champion-page]');
if (champion) setupChampion(champion);
