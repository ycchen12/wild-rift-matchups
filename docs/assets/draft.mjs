const byId = (id) => document.getElementById(id);
const sideNames = { allies: '我方隊友', enemies: '敵方英雄' };
const relationLabels = { synergies: '搭配', counters: '克制', counteredBy: '被克制', conflicts: '雙向判定' };

function node(tag, className, ...children) {
  const element = document.createElement(tag);
  element.className = className;
  element.append(...children);
  return element;
}

function picture(folder, slug) {
  const image = node('img', 'draft-image');
  image.alt = '';
  image.src = '../assets/' + folder + '/' + slug + (folder === 'roles' ? '.png' : '.webp');
  return image;
}

function button(className, label, ...children) {
  const element = node('button', className, ...children);
  element.type = 'button';
  element.setAttribute('aria-label', label);
  element.title = label;
  return element;
}

// The URL stores only validated role and champion IDs. Empty slots retain their positions.
function readDraft(champions, roles) {
  const params = new URLSearchParams(location.search);
  const role = params.get('role');
  const state = { role: roles.has(role) ? role : '', allies: Array(4).fill(''), enemies: Array(5).fill('') };
  const picked = new Set();
  if (state.role) {
    for (const side of Object.keys(sideNames)) {
      const ids = (params.get(side) || '').split(',');
      state[side] = state[side].map((_, i) => {
        const slug = ids[i];
        if (!slug || !Object.hasOwn(champions, slug) || picked.has(slug)) return '';
        picked.add(slug);
        return slug;
      });
    }
  }
  return state;
}

function saveDraft(state) {
  const url = new URL(location.href);
  for (const key of ['role', 'allies', 'enemies']) {
    const value = key === 'role' ? state.role : state[key].join(',').replace(/,+$/, '');
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  history.replaceState(null, '', url);
}

// Work on copies until the player confirms both teams. Only the slot that
// opened the dialog may replace an existing pick. Later picks fill vacancies.
export function createDraftEditor(state, side, index) {
  const teams = { allies: [...state.allies], enemies: [...state.enemies] };
  const next = { allies: teams.allies.indexOf(''), enemies: teams.enemies.indexOf('') };
  next[side] = index;

  function canPick(side, slug) {
    const other = side === 'allies' ? 'enemies' : 'allies';
    return !teams[other].includes(slug) && (next[side] !== -1 || teams[side].includes(slug));
  }

  function toggle(side, slug) {
    if (!canPick(side, slug)) return;
    const team = teams[side];
    const selected = team.indexOf(slug);
    if (selected !== -1) {
      team[selected] = '';
      next[side] = selected;
      return;
    }
    const slot = next[side];
    team[slot] = slug;
    const following = team.indexOf('', slot + 1);
    next[side] = following === -1 ? team.indexOf('') : following;
  }

  return { teams, next, canPick, toggle };
}

export function recommendedCount(ranked) {
  return ranked.filter((result) => result.score > 0).length || ranked.length;
}

function signed(score) {
  return (score > 0 ? '+' : '') + score;
}

function scoreText(score) {
  const points = node('span', 'points', signed(score));
  points.dataset.sign = Math.sign(score);
  return points;
}

function reasonRow(champions, kind, target, points) {
  const hero = champions[target];
  const row = node('li', kind, node('span', 'relation', relationLabels[kind]),
    picture('avatars', target), node('span', 'target', hero.zh));
  row.title = hero.name;
  if (points !== undefined) row.append(scoreText(points));
  return row;
}

function inlineMatchups({ slug, reasons }, champions) {
  const panel = node('div', 'inline-matchups');
  const name = champions[slug].zh;
  panel.setAttribute('role', 'group');
  panel.setAttribute('aria-label', name + '的對戰關係');
  if (!reasons.length) panel.append(node('span', 'no-record', '無紀錄'));
  for (const [kind, label] of Object.entries(relationLabels)) {
    const matches = reasons.filter((reason) => reason.kind === kind);
    if (!matches.length) continue;
    const targets = node('ul', '');
    targets.style.setProperty('--target-count', matches.length);
    for (const { target, points } of matches) {
      const icon = picture('avatars', target);
      icon.alt = champions[target].zh;
      const item = node('li', '', icon);
      item.dataset.kind = kind;
      item.dataset.target = target;
      item.title = name + ' ' + label + ' ' + icon.alt + '（' + signed(points) + '）';
      targets.append(item);
    }
    const relation = node('span', 'relation', kind === 'conflicts' ? '雙向' : label);
    panel.append(node('div', kind, relation, targets));
  }
  return panel;
}

function matchupCard({ slug, score, reasons }, champions) {
  const name = node('h4', '', picture('avatars', slug), node('span', '', champions[slug].zh), scoreText(score));
  const card = node('article', 'matchup-hero', name);
  card.dataset.slug = slug;
  card.dataset.score = score;
  if (reasons.length) {
    const list = node('ul', 'reasons');
    for (const { kind, target, points } of reasons) list.append(reasonRow(champions, kind, target, points));
    card.append(list);
  } else {
    card.append(node('p', 'no-matchups', '尚無相關紀錄'));
  }
  return card;
}

function recommendation(result, champions, showScore) {
  const { slug, form, tiers, role, score } = result;
  const hero = champions[slug];
  const link = node('a', 'suggestion-link', picture('avatars', slug));
  link.href = '../champions/' + slug + '/index.html?role=' + role;
  const name = node('h3', '', hero.zh);
  const info = node('div', 'suggestion-info', name, node('span', 'en-name', hero.name));
  if (form) info.append(node('span', 'form-name', form));
  const rank = node('div', 'draft-tiers');
  for (const source of ['fire', 'guides']) {
    const tier = tiers[source];
    const badge = node('strong', '', tier || '—');
    badge.dataset.tier = tier ? tier.toLowerCase().replace('+', '-plus') : 'unrated';
    if (!tier) badge.title = '未評級';
    rank.append(node('span', '', source === 'fire' ? 'Fire ' : 'Guides ', badge));
  }
  link.append(info);
  if (showScore) {
    const points = scoreText(score);
    points.title = '陣容適配分數';
    link.append(points);
  }
  link.append(rank, node('span', 'open-hero', '›'));
  const card = node('article', 'suggestion', link);
  const reasons = node('ul', 'reasons');
  for (const kind of Object.keys(relationLabels)) {
    for (const target of Object.keys(result[kind])) {
      reasons.append(reasonRow(champions, kind, target));
    }
  }
  if (reasons.childElementCount) card.append(reasons);
  return card;
}

export function setupDraft(rankDraft, scoreLineups, championSearch) {
  const data = JSON.parse(byId('draft-data').textContent);
  const { champions } = data;
  const roleSelect = byId('my-role');
  const roles = new Map([...roleSelect.options].map((option) => [option.value, option.label]));
  const roleIcon = byId('my-role-icon');
  const rolePlaceholder = roleIcon.firstElementChild;
  const startRoles = byId('start-roles');
  const rolePrompt = byId('role-prompt');
  const suggestions = document.querySelector('.suggestions');
  const hint = byId('draft-hint');
  const initialHint = hint.textContent;
  const state = readDraft(champions, roles);
  const matchups = byId('team-matchups');
  const matchupButton = byId('open-matchups');
  const picker = byId('picker');
  const grid = byId('picker-grid');
  const search = byId('picker-search');
  // Leave the champion grid visible above the fold on touch devices.
  search.autofocus = matchMedia('(pointer: fine)').matches;
  const filters = [...document.querySelectorAll('[data-picker-role]')];
  const sides = [...document.querySelectorAll('[data-picker-side]')];
  const lineup = byId('picker-lineup');
  const more = byId('show-more');
  let editor;
  let activeSide;
  let originSlot;
  let filterRole = 'all';
  let expanded = false;

  const choices = Object.entries(champions).sort(([, a], [, b]) => a.name.localeCompare(b.name, 'en'))
    .map(([slug, hero]) => {
      const name = hero.zh + ' ' + hero.name;
      const icon = picture('avatars', slug);
      icon.loading = 'lazy';
      const choice = button('choice', name, icon, node('span', '', hero.zh));
      choice.dataset.slug = slug;
      choice.addEventListener('click', () => togglePick(slug));
      grid.append(choice);
      return { choice, slug, hero };
    });

  function filterChoices() {
    const { matches } = championSearch(search.value);
    for (const b of filters) b.setAttribute('aria-pressed', String(filterRole === b.dataset.pickerRole));
    for (const { choice, hero, slug } of choices) {
      choice.hidden = !(filterRole === 'all' || hero.roles.includes(filterRole)) || !matches(slug);
    }
    byId('picker-empty').hidden = !!grid.querySelector('button:not([hidden])');
    grid.scrollTop = 0;
  }

  function drawPicker() {
    const { teams, next } = editor;
    const team = teams[activeSide];
    const slot = next[activeSide];
    picker.dataset.side = activeSide;
    for (const tab of sides) {
      const side = tab.dataset.pickerSide;
      // Without an autofocus target, showModal() picks the first (ally) button.
      tab.autofocus = !search.autofocus && side === activeSide;
      tab.setAttribute('aria-pressed', String(side === activeSide));
      tab.querySelector('span').textContent = teams[side].filter(Boolean).length + ' / ' + teams[side].length;
    }
    lineup.replaceChildren();
    team.forEach((slug, index) => {
      const thumb = slug
        ? button('picker-thumb', '移除' + champions[slug].zh, picture('avatars', slug))
        : node('span', 'picker-thumb', '+');
      if (slug) thumb.addEventListener('click', () => togglePick(slug));
      else thumb.setAttribute('aria-hidden', 'true');
      if (index === slot) thumb.classList.add('next-pick');
      lineup.append(thumb);
    });
    const status = byId('picker-status');
    if (slot === -1) status.textContent = '已選滿';
    else if (team[slot]) status.textContent = '更換' + champions[team[slot]].zh;
    else status.textContent = '可再選 ' + team.filter((slug) => !slug).length + ' 位';
    for (const { choice, slug } of choices) {
      const picked = teams.allies.includes(slug) ? '我方' : teams.enemies.includes(slug) ? '敵方' : '';
      choice.disabled = !editor.canPick(activeSide, slug);
      choice.setAttribute('aria-pressed', String(team.includes(slug)));
      if (picked) choice.dataset.picked = picked;
      else delete choice.dataset.picked;
    }
  }

  function togglePick(slug) {
    editor.toggle(activeSide, slug);
    drawPicker();
    // Preserve the grid position for consecutive taps, but clear a name search.
    if (search.value) {
      search.value = '';
      filterChoices();
      if (search.autofocus) search.focus();
    }
  }

  function selectSide(side) {
    activeSide = side;
    filterRole = 'all';
    search.value = '';
    drawPicker();
    filterChoices();
  }

  function openPicker(side, index) {
    originSlot = { side, index };
    if (!state.role) {
      byId('role-prompt-hint').textContent = '選好後，接著選擇第 ' + (index + 1) + ' 位' + sideNames[side] + '。';
      rolePrompt.showModal();
      return;
    }
    editor = createDraftEditor(state, side, index);
    selectSide(side);
    picker.showModal();
    grid.scrollTop = 0;
  }

  for (const tab of sides) tab.addEventListener('click', () => {
    selectSide(tab.dataset.pickerSide);
    // Safari doesn't always transfer focus when a button is tapped.
    tab.focus({ preventScroll: true });
  });
  search.addEventListener('input', filterChoices);
  search.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing || !championSearch(search.value).query) return;
    const matches = grid.querySelectorAll('button:not([hidden]):enabled');
    if (matches.length === 1) {
      event.preventDefault();
      matches[0].click();
    }
  });
  for (const b of filters) b.addEventListener('click', () => {
    filterRole = b.dataset.pickerRole;
    filterChoices();
  });
  byId('close-role-prompt').addEventListener('click', () => rolePrompt.close());
  byId('close-picker').addEventListener('click', () => picker.close());
  byId('apply-picker').addEventListener('click', (event) => {
    Object.assign(state, editor.teams);
    picker.close();
    refresh(originSlot, event);
  });
  for (const dialog of [rolePrompt, picker, matchups]) dialog.addEventListener('click', (event) => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dialog.close();
  });

  function openMatchups(slug) {
    matchups.querySelector('.is-highlighted')?.classList.remove('is-highlighted');
    matchups.showModal();
    matchups.querySelector('.matchup-scroll').scrollTop = 0;
    if (slug) {
      const card = matchups.querySelector('[data-slug="' + slug + '"]');
      card.classList.add('is-highlighted');
      card.scrollIntoView({ block: 'nearest' });
    }
  }

  matchupButton.addEventListener('click', () => openMatchups());
  byId('close-matchups').addEventListener('click', () => matchups.close());

  function drawLineup(side, report) {
    const group = byId('matchup-' + side);
    const total = byId(side + '-total');
    total.textContent = signed(report.score);
    total.parentElement.hidden = !report.heroes.length;
    group.querySelector('.team-total').textContent = total.textContent;
    const cards = group.querySelector('.team-cards');
    cards.replaceChildren(...report.heroes.map((hero) => matchupCard(hero, champions)));
    if (!report.heroes.length) cards.append(node('p', 'no-matchups', '尚未選擇英雄'));

    const slots = byId(side);
    // Insert allies above the role selector without moving it or losing focus.
    const self = slots.querySelector('.self-slot');
    slots.querySelectorAll('.slot').forEach((slot) => slot.remove());
    const team = state[side];
    byId(side + '-count').textContent = team.filter(Boolean).length + ' / ' + team.length;
    team.forEach((slug, index) => {
      const hero = champions[slug];
      const action = hero ? '更換' + sideNames[side] + ' ' + hero.zh : '加入' + sideNames[side] + ' ' + (index + 1);
      const pick = button('pick', action);
      pick.setAttribute('aria-haspopup', 'dialog');
      pick.dataset.slot = index;
      pick.addEventListener('click', () => {
        // The dialog returns focus to this slot on cancel or Escape.
        pick.focus({ preventScroll: true });
        openPicker(side, index);
      });
      const portrait = node('div', 'pick-portrait', pick);
      const slot = node('div', 'slot', portrait);
      if (hero) {
        pick.append(picture('avatars', slug), node('span', 'picked-name', hero.zh));
        const entry = report.heroes.find((row) => row.slug === slug);
        const { score } = entry;
        const badge = button('pick-score', hero.zh + ' ' + signed(score) + ' 分，查看對戰明細', signed(score));
        badge.dataset.sign = Math.sign(score);
        badge.setAttribute('aria-haspopup', 'dialog');
        badge.addEventListener('click', () => openMatchups(slug));
        const remove = button('remove-pick', '移除' + hero.zh, '×');
        remove.addEventListener('click', (event) => {
          team[index] = '';
          refresh({ side, index }, event);
        });
        portrait.append(badge, remove);
        slot.append(inlineMatchups(entry, champions));
      } else {
        pick.append(node('span', 'add-pick', '+'));
      }
      slots.insertBefore(slot, self);
    });
  }

  function drawResults() {
    const results = byId('draft-results');
    const status = byId('draft-status');
    const title = byId('result-title');
    results.replaceChildren();
    more.hidden = true;
    startRoles.hidden = !!state.role;
    suggestions.hidden = !state.role;
    if (!state.role) return;
    const allies = state.allies.filter(Boolean);
    const enemies = state.enemies.filter(Boolean);
    const active = allies.length + enemies.length > 0;
    const ranked = rankDraft(data, state.role, allies, enemies);
    const count = recommendedCount(ranked);
    const hasRecommendations = ranked[0]?.score > 0;
    title.textContent = roles.get(state.role) + (hasRecommendations ? '推薦' : '英雄');
    if (!active) status.textContent = '目前依評級排序。加入隊友或對手後，會改依陣容推薦。';
    else if (!hasRecommendations) status.textContent = '目前沒有正分英雄，以下列出可選英雄供參考。';
    else status.textContent = '共 ' + count + ' 位符合陣容。';

    const shown = expanded ? ranked : ranked.slice(0, count);
    for (const [i, result] of shown.entries()) {
      if (i === count) results.append(node('h3', 'other-choices', '其他可選英雄'));
      results.append(recommendation(result, champions, active));
    }
    more.hidden = count >= ranked.length;
    more.textContent = expanded ? '收合列表' : '查看全部 ' + ranked.length + ' 位可選英雄';
    more.setAttribute('aria-expanded', String(expanded));
  }

  function refresh(focusSlot, click) {
    expanded = false;
    roleSelect.value = state.role;
    roleIcon.replaceChildren(state.role ? picture('roles', state.role) : rolePlaceholder);
    byId('my-role-label').textContent = roles.get(state.role);
    byId('reset-draft').disabled = !state.role;
    hint.textContent = state.role ? '點位置換路，點 ＋ 連選英雄，點分數看對戰。' : initialHint;
    const report = scoreLineups(data, state.allies, state.enemies);
    matchupButton.disabled = !report.allies.heroes.length && !report.enemies.heroes.length;
    drawLineup('allies', report.allies);
    drawLineup('enemies', report.enemies);
    // Keep keyboard and assistive focus after a redraw, without forcing a slot on tap.
    if (focusSlot && (!click || click.detail === 0)) {
      const { side, index } = focusSlot;
      byId(side).querySelector('[data-slot="' + index + '"]').focus({ preventScroll: true });
    }
    drawResults();
    // Return to the top suggestions after editing a sticky team, without
    // scrolling past the teams when suggestions sit below them on phones.
    const title = byId('result-title');
    if (state.role && title.getBoundingClientRect().top < 0) title.scrollIntoView({ block: 'start' });
    saveDraft(state);
  }

  roleSelect.addEventListener('change', () => {
    state.role = roleSelect.value;
    refresh();
  });
  for (const choice of document.querySelectorAll('[data-start-role]')) {
    choice.addEventListener('click', (event) => {
      state.role = choice.dataset.startRole;
      if (rolePrompt.open) {
        // Only resume a slot when choosing inside its prompt, never after dismissal.
        rolePrompt.close();
        const { side, index } = originSlot;
        refresh(originSlot);
        openPicker(side, index);
      } else {
        refresh({ side: 'allies', index: 0 }, event);
      }
    });
  }
  byId('reset-draft').addEventListener('click', () => {
    state.role = '';
    state.allies.fill('');
    state.enemies.fill('');
    refresh();
    startRoles.querySelector('button').focus();
  });
  more.addEventListener('click', () => {
    expanded = !expanded;
    drawResults();
    if (!expanded) byId('result-title').scrollIntoView({ block: 'start' });
  });
  byId('explain').addEventListener('click', (event) => {
    const rules = byId('score-rules');
    rules.hidden = !rules.hidden;
    event.currentTarget.setAttribute('aria-expanded', String(!rules.hidden));
  });
  refresh();
}
