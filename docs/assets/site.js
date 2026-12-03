const normalize = (value) => value.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

function setupTierList(root) {
  const tools = root.querySelector('[data-catalog-tools]');
  const buttons = [...root.querySelectorAll('[data-filter]')];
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
  const parameters = new URLSearchParams(location.search);
  const role = parameters.get('role');
  let selected = buttons.some((button) => button.dataset.filter === role) ? role : 'all';
  search.value = parameters.get('q') ?? '';

  function update() {
    const query = normalize(search.value);
    let visible = 0;
    for (const { element, cards } of rows) {
      let rowCount = 0;
      for (const card of cards) {
        const match = (selected === 'all' || card.role === selected) && card.terms.includes(query);
        card.element.hidden = !match;
        rowCount += Number(match);
      }
      element.hidden = rowCount === 0;
      visible += rowCount;
    }
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button.dataset.filter === selected));
    }
    status.textContent = `${visible} 筆英雄位置紀錄`;
    empty.hidden = visible !== 0;
  }

  function updateLocation() {
    const url = new URL(location.href);
    if (selected === 'all') url.searchParams.delete('role');
    else url.searchParams.set('role', selected);
    if (search.value.trim()) url.searchParams.set('q', search.value.trim());
    else url.searchParams.delete('q');
    history.replaceState(null, '', url);
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      selected = button.dataset.filter;
      update();
      updateLocation();
    });
  }
  search.addEventListener('input', update);
  search.addEventListener('change', updateLocation);
  tools.hidden = false;
  update();
}

function setupChampion(root) {
  const navigation = root.querySelector('[data-position-nav]');
  if (!navigation) return;
  const rows = [...root.querySelectorAll('[data-position]')];
  const buttons = [...navigation.querySelectorAll('[data-position-filter]')];
  const guideLinks = [...root.querySelectorAll('[data-guide-role]')];

  function select(role) {
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button.dataset.positionFilter === role));
    }
    for (const row of rows) {
      row.hidden = role !== 'all' && row.dataset.position !== role;
    }
    for (const link of guideLinks) {
      link.hidden = role !== 'all' && link.dataset.guideRole !== role;
    }
  }

  const role = new URLSearchParams(location.search).get('role');
  select(rows.some((row) => row.dataset.position === role) ? role : 'all');
  navigation.hidden = false;
  navigation.addEventListener('click', (event) => {
    const button = event.target.closest('[data-position-filter]');
    if (!button) return;
    const picked = button.dataset.positionFilter;
    select(picked);
    const url = new URL(location.href);
    if (picked === 'all') url.searchParams.delete('role');
    else url.searchParams.set('role', picked);
    history.replaceState(null, '', url);
  });
}

const tierList = document.querySelector('[data-tier-page]');
if (tierList) setupTierList(tierList);

const champion = document.querySelector('[data-champion-page]');
if (champion) setupChampion(champion);
