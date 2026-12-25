const byId = (id) => document.getElementById(id);
const t = (...labels) => window.riftI18n.t(...labels);
const heroName = hero => window.riftI18n.name(hero);
const sideNames = {
  allies: ['我方隊友', '我方队友', 'ally'],
  enemies: ['敵方英雄', '敌方英雄', 'enemy'],
};
const relationLabels = {
  synergies: ['搭配', '搭配', 'Pairs with'],
  counters: ['克制', '克制', 'Counters'],
  counteredBy: ['被克制', '被克制', 'Weak vs'],
  conflicts: ['雙向判定', '双向判定', 'Mixed'],
};

function removeLabel(hero) {
  return t('移除', '移除', 'Remove ') + heroName(hero);
}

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
  const row = node('li', kind, node('span', 'relation', t(...relationLabels[kind])),
    picture('avatars', target), node('span', 'target', heroName(hero)));
  row.title = hero.name;
  if (points !== undefined) row.append(scoreText(points));
  return row;
}

function inlineMatchups({ slug, reasons }, champions) {
  const panel = node('div', 'inline-matchups');
  const name = heroName(champions[slug]);
  panel.setAttribute('role', 'group');
  panel.setAttribute('aria-label', name + t('的對戰關係', '的对战关系', ' matchups'));
  if (!reasons.length) panel.append(node('span', 'no-record', t('無紀錄', '无记录', 'No data')));
  for (const [kind, labels] of Object.entries(relationLabels)) {
    const matches = reasons.filter((reason) => reason.kind === kind);
    if (!matches.length) continue;
    const label = t(...labels);
    const targets = node('ul', '');
    targets.style.setProperty('--target-count', matches.length);
    for (const { target, points } of matches) {
      const icon = picture('avatars', target);
      icon.alt = heroName(champions[target]);
      const item = node('li', '', icon);
      item.dataset.kind = kind;
      item.dataset.target = target;
      item.title = [name, label, icon.alt].join(' ') + t('（', '（', ' (') + signed(points) + t('）', '）', ')');
      targets.append(item);
    }
    const relation = node('span', 'relation', kind === 'conflicts' ? t('雙向', '双向', 'Mixed') : label);
    panel.append(node('div', kind, relation, targets));
  }
  return panel;
}

function matchupCard({ slug, score, reasons }, champions) {
  const name = node('h4', '', picture('avatars', slug), node('span', '', heroName(champions[slug])), scoreText(score));
  const card = node('article', 'matchup-hero', name);
  card.dataset.slug = slug;
  card.dataset.score = score;
  if (reasons.length) {
    const list = node('ul', 'reasons');
    for (const { kind, target, points } of reasons) list.append(reasonRow(champions, kind, target, points));
    card.append(list);
  } else {
    card.append(node('p', 'no-matchups', t('尚無相關紀錄', '暂无相关记录', 'No matchup data')));
  }
  return card;
}

function recommendation(result, champions, showScore) {
  const { slug, form, tiers, role, score } = result;
  const hero = champions[slug];
  const link = node('a', 'suggestion-link', picture('avatars', slug));
  link.href = '../champions/' + slug + '/index.html?role=' + role;
  const name = heroName(hero);
  const info = node('div', 'suggestion-info', node('h3', '', name));
  if (name !== hero.name) info.append(node('span', 'en-name', hero.name));
  if (form) info.append(node('span', 'form-name', form));
  const rank = node('div', 'draft-tiers');
  for (const source of ['Fire', 'Guides']) {
    const tier = tiers[source.toLowerCase()];
    const badge = node('strong', '', tier || '—');
    badge.dataset.tier = tier ? tier.toLowerCase().replace('+', '-plus') : 'unrated';
    badge.title = source + ' · ' + (tier || t('未評級', '未评级', 'Unrated'));
    badge.setAttribute('role', 'img');
    badge.setAttribute('aria-label', badge.title);
    rank.append(badge);
  }
  link.append(info);
  if (showScore) {
    const points = scoreText(score);
    points.title = t('陣容適配分數', '阵容适配分数', 'Team fit score');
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

export function setupDraft(rankDraft, scoreLineups, championSearch, setupSearchHistory) {
  const data = JSON.parse(byId('draft-data').textContent);
  const { champions } = data;
  const roleSelect = byId('my-role');
  const roles = new Map([...roleSelect.options].map((option) => [option.value, option]));
  const roleIcon = byId('my-role-icon');
  const rolePlaceholder = roleIcon.firstElementChild;
  const startRoles = byId('start-roles');
  const rolePrompt = byId('role-prompt');
  const suggestions = document.querySelector('.suggestions');
  const hint = byId('draft-hint');
  const state = readDraft(champions, roles);
  const matchups = byId('team-matchups');
  const matchupButton = byId('open-matchups');
  const picker = byId('picker');
  const grid = byId('picker-grid');
  const search = byId('picker-search');
  const rememberSearch = setupSearchHistory(search, () => byId('picker-empty').hidden);
  // Leave the champion grid visible above the fold on touch devices.
  search.autofocus = matchMedia('(pointer: fine)').matches;
  const filters = [...document.querySelectorAll('[data-picker-role]')];
  const sides = [...document.querySelectorAll('[data-picker-side]')];
  const roster = picker.querySelector('.picker-roster');
  const more = byId('show-more');
  let editor;
  let activeSide;
  let originSlot;
  let filterRole = 'all';
  let expanded = false;

  const choices = Object.entries(champions).sort(([, a], [, b]) => a.name.localeCompare(b.name, 'en'))
    .map(([slug, hero]) => {
      const icon = picture('avatars', slug);
      icon.loading = 'lazy';
      const choice = button('choice', hero.name, icon, node('span', ''));
      choice.dataset.slug = slug;
      choice.addEventListener('click', () => togglePick(slug));
      grid.append(choice);
      return { choice, slug, hero };
    });

  function labelChoices() {
    for (const { choice, hero } of choices) {
      const name = heroName(hero);
      choice.lastElementChild.textContent = name;
      choice.title = name === hero.name ? name : name + ' ' + hero.name;
      choice.setAttribute('aria-label', choice.title);
    }
  }
  labelChoices();

  function filterChoices() {
    const { matches } = championSearch(search.value);
    for (const b of filters) b.setAttribute('aria-pressed', String(filterRole === b.dataset.pickerRole));
    for (const { choice, hero, slug } of choices) {
      choice.hidden = !(filterRole === 'all' || hero.roles.includes(filterRole)) || !matches(slug);
    }
    byId('picker-empty').hidden = !!grid.querySelector('button:not([hidden])');
    grid.scrollTop = 0;
  }

  // The role menu starts with a placeholder, then the five lanes in board order.
  // Insert picks around the player so editable indices and the focused select stay intact.
  function addPickSlot(slots, pick, index, self) {
    if (self && (!state.role || index < roles.get(state.role).index - 1)) self.before(pick);
    else slots.append(pick);
  }

  function pickerLineup(tab) {
    const side = tab.dataset.pickerSide;
    const active = side === activeSide;
    const team = editor.teams[side];
    const slot = editor.next[side];
    const count = team.filter(Boolean).length;
    tab.autofocus = !search.autofocus && active;
    tab.setAttribute('aria-pressed', String(active));
    tab.querySelector('span').textContent = count + ' / ' + team.length;

    // The other team's entire row switches sides. Only the active row can remove picks.
    const slots = node('span', 'picker-slots');
    const status = node('span', 'picker-status');
    const lineup = node(active ? 'div' : 'button', 'picker-lineup', slots, status);
    lineup.id = tab.getAttribute('aria-controls');
    if (active) {
      lineup.setAttribute('role', 'group');
      lineup.setAttribute('aria-labelledby', tab.id);
      status.setAttribute('role', 'status');
    } else {
      lineup.type = 'button';
      lineup.setAttribute('aria-labelledby', tab.id + ' ' + lineup.id);
      lineup.addEventListener('click', () => tab.click());
    }
    // The player's role is a visual reference, separate from the four editable picks.
    let self = null;
    if (side === 'allies') {
      const me = t('我', '我', 'You');
      self = node('span', 'picker-self', picture('roles', state.role), me);
      self.title = me + ' · ' + roles.get(state.role).label;
      self.setAttribute('role', 'img');
      self.setAttribute('aria-label', self.title);
      slots.append(self);
    }
    team.forEach((slug, index) => {
      let thumb;
      if (!slug) {
        thumb = node('span', 'picker-thumb', '+');
        thumb.setAttribute('aria-hidden', 'true');
      } else if (active) {
        thumb = button('picker-thumb', removeLabel(champions[slug]), picture('avatars', slug));
        thumb.addEventListener('click', () => togglePick(slug));
      } else {
        const image = picture('avatars', slug);
        image.alt = heroName(champions[slug]);
        thumb = node('span', 'picker-thumb', image);
        thumb.title = image.alt;
      }
      if (active && index === slot) thumb.classList.add('next-pick');
      addPickSlot(slots, thumb, index, self);
    });
    if (active && team[slot]) status.textContent = t('更換', '更换', 'Replace ') + heroName(champions[team[slot]]);
    else if (count === team.length) status.textContent = t('已選滿', '已选满', 'Team full');
    else {
      const left = team.length - count;
      status.textContent = t(`可再選 ${left} 位`, `可再选 ${left} 位`, `${left} left`);
    }
    return lineup;
  }

  function drawPicker() {
    const { teams } = editor;
    picker.dataset.side = activeSide;
    roster.replaceChildren(...sides.map(pickerLineup));
    for (const { choice, slug } of choices) {
      const picked = teams.allies.includes(slug) ? t('我方已選', '我方已选', 'Ally pick')
        : teams.enemies.includes(slug) ? t('敵方已選', '敌方已选', 'Enemy pick') : '';
      choice.disabled = !editor.canPick(activeSide, slug);
      choice.setAttribute('aria-pressed', String(teams[activeSide].includes(slug)));
      if (picked) choice.dataset.picked = picked;
      else delete choice.dataset.picked;
    }
  }

  function togglePick(slug) {
    editor.toggle(activeSide, slug);
    drawPicker();
    drawTeams(editor.teams);
    // Preserve the grid position for consecutive taps, but clear a name search.
    if (search.value) {
      rememberSearch();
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

  function updateRolePrompt() {
    const { side, index } = originSlot;
    const sideName = t(...sideNames[side]);
    const number = index + 1;
    byId('role-prompt-hint').textContent = t(
      `選好後，接著選擇第 ${number} 位${sideName}。`,
      `选好后，接着选择第 ${number} 位${sideName}。`,
      `Next, pick a champion for ${sideName} slot ${number}.`);
  }

  function openPicker(side, index) {
    originSlot = { side, index, scrollY: window.scrollY };
    if (!state.role) {
      updateRolePrompt();
      rolePrompt.showModal();
      return;
    }
    editor = createDraftEditor(state, side, index);
    selectSide(side);
    picker.showModal();
    grid.scrollTop = 0;
  }

  function focusPick({ side, index }) {
    byId(side).querySelector('[data-slot="' + index + '"]').focus({ preventScroll: true });
  }

  function cancelPicker() {
    picker.close();
    // A preview replaces the original slot and may shorten the page.
    drawTeams(state);
    focusPick(originSlot);
    window.scrollTo({ top: originSlot.scrollY, behavior: 'instant' });
  }

  for (const tab of sides) tab.addEventListener('click', () => {
    selectSide(tab.dataset.pickerSide);
    // Safari doesn't always transfer focus when a button is tapped.
    tab.focus({ preventScroll: true });
  });
  search.addEventListener('input', filterChoices);
  // After a mouse pick, Enter should finish instead of toggling the same champion again.
  picker.addEventListener('click', (event) => {
    if (picker.open && search.autofocus && event.detail > 0 && event.target.closest('button')) {
      search.focus({ preventScroll: true });
    }
  });
  picker.addEventListener('keydown', (event) => {
    if (event.target !== search && event.target !== picker) return;
    if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (!event.repeat) byId('apply-picker').click();
  });
  for (const b of filters) b.addEventListener('click', () => {
    filterRole = b.dataset.pickerRole;
    filterChoices();
  });
  byId('close-role-prompt').addEventListener('click', () => rolePrompt.close());
  byId('close-picker').addEventListener('click', cancelPicker);
  picker.addEventListener('cancel', (event) => {
    event.preventDefault();
    cancelPicker();
  });
  byId('apply-picker').addEventListener('click', (event) => {
    Object.assign(state, editor.teams);
    picker.close();
    refresh(originSlot, event);
  });
  for (const dialog of [rolePrompt, picker, matchups]) dialog.addEventListener('click', (event) => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) {
      if (dialog === picker) cancelPicker();
      else dialog.close();
    }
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

  function drawLineup(side, team, report) {
    const group = byId('matchup-' + side);
    const total = byId(side + '-total');
    total.textContent = signed(report.score);
    total.parentElement.hidden = !report.heroes.length;
    group.querySelector('.team-total').textContent = total.textContent;
    const cards = group.querySelector('.team-cards');
    cards.replaceChildren(...report.heroes.map((hero) => matchupCard(hero, champions)));
    if (!report.heroes.length) cards.append(node('p', 'no-matchups',
      t('尚未選擇英雄', '尚未选择英雄', 'No champions picked')));

    const slots = byId(side);
    const self = slots.querySelector('.self-slot');
    slots.querySelectorAll('.slot').forEach((slot) => slot.remove());
    byId(side + '-count').textContent = team.filter(Boolean).length + ' / ' + team.length;
    const sideName = t(...sideNames[side]);
    team.forEach((slug, index) => {
      const name = slug && heroName(champions[slug]);
      const action = slug ? t('更換', '更换', 'Replace ') + sideName + ' ' + name
        : t('加入', '加入', 'Add ') + sideName + ' ' + (index + 1);
      const pick = button('pick', action);
      pick.setAttribute('aria-haspopup', 'dialog');
      pick.dataset.slot = index;
      // A held Enter must not reopen the picker when focus returns to this slot.
      pick.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && event.repeat) event.preventDefault();
      });
      pick.addEventListener('click', () => {
        // Keep the slot focused if the role prompt is dismissed.
        pick.focus({ preventScroll: true });
        openPicker(side, index);
      });
      const portrait = node('div', 'pick-portrait', pick);
      const slot = node('div', 'slot', portrait);
      if (slug) {
        pick.append(picture('avatars', slug), node('span', 'picked-name', name));
        const entry = report.heroes.find((row) => row.slug === slug);
        const { score } = entry;
        const badge = button('pick-score', name + ' ' + signed(score) +
          t(' 分，查看對戰明細', ' 分，查看对战明细', ', view matchup details'), signed(score));
        badge.dataset.sign = Math.sign(score);
        badge.setAttribute('aria-haspopup', 'dialog');
        badge.addEventListener('click', () => openMatchups(slug));
        const remove = button('remove-pick', removeLabel(champions[slug]), '×');
        remove.addEventListener('click', (event) => {
          team[index] = '';
          refresh({ side, index }, event);
        });
        portrait.append(badge, remove);
        slot.append(inlineMatchups(entry, champions));
      } else {
        pick.append(node('span', 'add-pick', '+'));
      }
      addPickSlot(slots, slot, index, self);
    });
  }

  function drawResults(teams) {
    const results = byId('draft-results');
    const status = byId('draft-status');
    const title = byId('result-title');
    results.replaceChildren();
    more.hidden = true;
    startRoles.hidden = !!state.role;
    suggestions.hidden = !state.role;
    if (!state.role) {
      title.textContent = t('推薦英雄', '推荐英雄', 'Recommended champions');
      status.textContent = '';
      more.textContent = '';
      return;
    }
    const allies = teams.allies.filter(Boolean);
    const enemies = teams.enemies.filter(Boolean);
    const active = allies.length + enemies.length > 0;
    const ranked = rankDraft(data, state.role, allies, enemies);
    const count = recommendedCount(ranked);
    const hasRecommendations = ranked[0]?.score > 0;
    title.textContent = roles.get(state.role).label +
      (hasRecommendations ? t('推薦', '推荐', ' picks') : t('英雄', '英雄', ' champions'));
    if (!active) status.textContent = t('目前依評級排序。加入隊友或對手後，會改依陣容推薦。',
      '目前按评级排序。加入队友或对手后，会改按阵容推荐。', 'Sorted by tier. Add allies or enemies to rank picks by team fit.');
    else if (!hasRecommendations) status.textContent = t('目前沒有正分英雄，以下列出可選英雄供參考。',
      '目前没有正分英雄，以下列出可选英雄供参考。', 'No positive scores yet. Showing all available champions.');
    else status.textContent = t(`共 ${count} 位符合陣容。`, `共 ${count} 位符合阵容。`,
      count === 1 ? '1 champion fits this draft.' : `${count} champions fit this draft.`);

    const shown = expanded ? ranked : ranked.slice(0, count);
    for (const [i, result] of shown.entries()) {
      if (i === count) results.append(node('h3', 'other-choices', t('其他可選英雄', '其他可选英雄', 'Other champions')));
      results.append(recommendation(result, champions, active));
    }
    more.hidden = count >= ranked.length;
    more.textContent = expanded ? t('收合列表', '收起列表', 'Show fewer')
      : t(`查看全部 ${ranked.length} 位可選英雄`, `查看全部 ${ranked.length} 位可选英雄`, `Show all ${ranked.length} champions`);
    more.setAttribute('aria-expanded', String(expanded));
  }

  function drawTeams(teams) {
    const report = scoreLineups(data, teams.allies, teams.enemies);
    matchupButton.disabled = !report.allies.heroes.length && !report.enemies.heroes.length;
    drawLineup('allies', teams.allies, report.allies);
    drawLineup('enemies', teams.enemies, report.enemies);
    drawResults(teams);
  }

  function drawDraft() {
    roleSelect.value = state.role;
    roleIcon.replaceChildren(state.role ? picture('roles', state.role) : rolePlaceholder);
    byId('my-role-label').textContent = roles.get(state.role).label;
    byId('reset-draft').disabled = !state.role;
    hint.textContent = state.role
      ? t('點位置換路，點 ＋ 連選英雄，點分數看對戰。', '点位置换路，点 ＋ 连选英雄，点分数看对战。',
        'Tap your role to change it, + to pick champions, or a score to see matchups.')
      : t('先選自己的分路，再加入隊友和對手。', '先选自己的分路，再加入队友和对手。',
        'Choose your role first, then add allies and enemies.');
    drawTeams(picker.open ? editor.teams : state);
  }

  // Relabel in place without resetting the draft, search, filters or expanded list.
  document.addEventListener('rift-languagechange', () => {
    labelChoices();
    if (picker.open) drawPicker();
    if (rolePrompt.open) updateRolePrompt();
    drawDraft();
  });

  function refresh(focusSlot, click) {
    expanded = false;
    drawDraft();
    // Keep keyboard and assistive focus after a redraw, without forcing a slot on tap.
    if (focusSlot && (!click || click.detail === 0)) focusPick(focusSlot);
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
    drawResults(state);
    if (!expanded) byId('result-title').scrollIntoView({ block: 'start' });
  });
  byId('explain').addEventListener('click', (event) => {
    const rules = byId('score-rules');
    rules.hidden = !rules.hidden;
    event.currentTarget.setAttribute('aria-expanded', String(!rules.hidden));
  });
  refresh();
}
