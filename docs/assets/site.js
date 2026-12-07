const normalize = (value) => value.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

function setupRoleFilters(scope, roleAttribute, render, syncParams = () => {}) {
  const options = [...scope.querySelectorAll(`[${roleAttribute}]`)].map((button) => ({
    button,
    role: button.getAttribute(roleAttribute),
  }));
  const requested = new URLSearchParams(location.search).getAll('role');
  let selected = requested.find((role) => role !== 'all' && options.some((option) => option.role === role)) ?? 'all';
  const matchesRole = (role) => selected === 'all' || selected === role;
  const refresh = () => render(matchesRole);

  function updateLocation() {
    const url = new URL(location.href);
    if (selected === 'all') url.searchParams.delete('role');
    else url.searchParams.set('role', selected);
    syncParams(url.searchParams);
    history.replaceState(null, '', url);
  }

  function applySelection() {
    for (const { button, role } of options) {
      button.setAttribute('aria-pressed', String(role === selected));
    }
    refresh();
  }

  for (const { button, role } of options) {
    button.addEventListener('click', () => {
      selected = role;
      applySelection();
      updateLocation();
    });
  }
  applySelection();
  if (requested.length > 1) updateLocation();
  return { refresh, updateLocation };
}

function setupTierList(root) {
  const tools = root.querySelector('[data-catalog-tools]');
  const search = root.querySelector('[data-champion-search]');
  const rows = [...root.querySelectorAll('.tier-row')].map((row) => ({
    element: row,
    cards: [...row.querySelectorAll('.tier-card')].map((card) => ({
      element: card,
      role: card.dataset.role,
      terms: normalize(card.dataset.search),
    })),
  }));
  const status = root.querySelector('[data-count]');
  const empty = root.querySelector('[data-empty]');
  search.value = new URLSearchParams(location.search).get('q') ?? '';

  function update(matchesRole) {
    const query = normalize(search.value);
    let visible = 0;
    for (const { element, cards } of rows) {
      let rowCount = 0;
      for (const card of cards) {
        const match = matchesRole(card.role) && card.terms.includes(query);
        card.element.hidden = !match;
        rowCount += Number(match);
      }
      element.hidden = rowCount === 0;
      visible += rowCount;
    }
    status.textContent = `${visible} 筆英雄位置紀錄`;
    empty.hidden = visible !== 0;
  }

  function syncSearch(parameters) {
    const query = search.value.trim();
    if (query) parameters.set('q', query);
    else parameters.delete('q');
  }

  const { refresh, updateLocation } = setupRoleFilters(tools, 'data-filter', update, syncSearch);
  search.addEventListener('input', refresh);
  search.addEventListener('change', updateLocation);
  tools.hidden = false;
}

function setupChampion(root) {
  const navigation = root.querySelector('[data-position-nav]');
  if (!navigation) return;
  const rows = [...root.querySelectorAll('[data-position]')];
  const guideLinks = [...root.querySelectorAll('[data-guide-role]')];

  setupRoleFilters(navigation, 'data-position-filter', (matchesRole) => {
    for (const row of rows) {
      row.hidden = !matchesRole(row.dataset.position);
    }
    for (const link of guideLinks) {
      link.hidden = !matchesRole(link.dataset.guideRole);
    }
  });
  navigation.hidden = false;
}

const tierList = document.querySelector('[data-tier-page]');
if (tierList) setupTierList(tierList);

const champion = document.querySelector('[data-champion-page]');
if (champion) setupChampion(champion);
