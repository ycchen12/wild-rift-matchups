const normalize = (value) => value.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

function setupRoleFilters(scope, roleAttribute, render, syncUrl = () => {}) {
  const options = [...scope.querySelectorAll(`[${roleAttribute}]`)].map((button) => ({
    button,
    role: button.getAttribute(roleAttribute),
  }));
  const multi = scope.querySelector('[data-role-multi]');
  const available = new Set(options.map((option) => option.role));
  available.delete('all');
  let selected;
  const matchesRole = (role) => selected.size === 0 || selected.has(role);
  const refresh = () => render(matchesRole);

  function updateLocation() {
    const url = new URL(location.href);
    url.searchParams.delete('role');
    for (const role of selected) url.searchParams.append('role', role);
    if (multi.checked) url.searchParams.set('multi', '1');
    else url.searchParams.delete('multi');
    syncUrl(url);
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
  function restoreSelection() {
    const parameters = new URLSearchParams(location.search);
    selected = new Set(parameters.getAll('role').filter((role) => available.has(role)));
    multi.checked = parameters.get('multi') === '1' || selected.size > 1;
    applySelection();
  }

  restoreSelection();
  return { refresh, updateLocation, restoreSelection };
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

  function syncSearch(url) {
    const query = search.value.trim();
    if (query) url.searchParams.set('q', query);
    else url.searchParams.delete('q');
  }

  const { refresh, updateLocation } = setupRoleFilters(tools, 'data-filter', update, syncSearch);
  search.addEventListener('input', refresh);
  search.addEventListener('change', updateLocation);
  tools.hidden = false;
}

function setupChampion(root) {
  const navigation = root.querySelector('[data-position-nav]');
  const rows = [...root.querySelectorAll('[data-position]')];
  const guideLinks = [...root.querySelectorAll('[data-guide-role]')];
  const sectionLinks = [...root.querySelectorAll('[data-jump-section]')];
  const formLinks = [...root.querySelectorAll('[data-jump-form]')];
  const jumpGroups = root.querySelectorAll('[data-jump-sections], [data-jump-forms]');
  const positionFor = (hash) => document.getElementById(hash.slice(1))?.closest('[data-position]');

  function updateJumps() {
    const current = positionFor(location.hash);
    const visible = rows.filter((row) => !row.hidden && row !== current);
    if (current && !current.hidden) visible.unshift(current);
    for (const link of sectionLinks) {
      const suffix = `-${link.dataset.jumpSection}`;
      const target = visible.find((row) => document.getElementById(row.id + suffix));
      link.hidden = !target;
      if (target) link.setAttribute('href', `#${target.id}${suffix}`);
    }
    for (const link of formLinks) {
      link.hidden = Boolean(positionFor(link.hash)?.hidden);
    }
    for (const group of jumpGroups) {
      group.hidden = !group.querySelector('a:not([hidden])');
    }
  }

  function update(matchesRole) {
    for (const row of rows) {
      row.hidden = !matchesRole(row.dataset.position);
    }
    for (const link of guideLinks) {
      link.hidden = !matchesRole(link.dataset.guideRole);
    }
    updateJumps();
  }

  if (navigation) {
    const { restoreSelection } = setupRoleFilters(navigation, 'data-position-filter', update, (url) => {
      if (positionFor(url.hash)?.hidden) url.hash = '';
    });
    window.addEventListener('popstate', restoreSelection);
    navigation.hidden = false;
  } else {
    updateJumps();
  }
  window.addEventListener('hashchange', updateJumps);
}

const tierList = document.querySelector('[data-tier-page]');
if (tierList) setupTierList(tierList);

const champion = document.querySelector('[data-champion-page]');
if (champion) setupChampion(champion);
