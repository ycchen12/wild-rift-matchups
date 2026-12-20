const byId = (id) => document.getElementById(id);
const sideNames = { allies: '我方隊友', enemies: '敵方英雄' };
const relationLabels = { synergies: '搭配', counters: '克制', counteredBy: '被克制', conflicts: '雙向判定' };
const sourceNames = (sources) => sources.map((s) => s === 'fire' ? 'Fire' : 'Guides').join(' · ');
const searchKey = (text) => text.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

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
  info.append(rank);
  link.append(info);
  if (showScore) {
    const points = node('span', 'points', (score > 0 ? '+' : '') + score);
    points.dataset.sign = Math.sign(score);
    points.title = '陣容適配分數';
    link.append(points);
  }
  link.append(node('span', 'open-hero', '›'));
  const card = node('article', 'suggestion', link);
  const reasons = node('ul', 'reasons');
  for (const [kind, label] of Object.entries(relationLabels)) {
    for (const [target, sources] of Object.entries(result[kind])) {
      const opponent = champions[target];
      const detail = kind === 'conflicts'
        ? '克制 ' + sourceNames(sources.counters) + ' ／ 被克制 ' + sourceNames(sources.counteredBy)
        : sourceNames(sources);
      const row = node('li', kind, node('span', 'relation', label),
        picture('avatars', target), node('span', 'target', opponent.zh), node('span', 'sources', detail));
      row.title = opponent.name;
      reasons.append(row);
    }
  }
  if (reasons.childElementCount) card.append(reasons);
  return card;
}

export function setupDraft(rankDraft) {
  const data = JSON.parse(byId('draft-data').textContent);
  const { champions } = data;
  const roleSelect = byId('my-role');
  const roles = new Map([...roleSelect.options].map((option) => [option.value, option.label]));
  const roleIcon = byId('my-role-icon');
  const rolePlaceholder = roleIcon.firstElementChild;
  const state = readDraft(champions, roles);
  const picker = byId('picker');
  const grid = byId('picker-grid');
  const search = byId('picker-search');
  // Leave the champion grid visible above the fold on touch devices.
  search.autofocus = matchMedia('(pointer: fine)').matches;
  const filters = [...document.querySelectorAll('[data-picker-role]')];
  const more = byId('show-more');
  let editing;
  let filterRole = 'all';
  let expanded = false;

  const choices = Object.entries(champions).sort(([, a], [, b]) => a.name.localeCompare(b.name, 'en'))
    .map(([slug, hero]) => {
      const name = hero.zh + ' ' + hero.name;
      const icon = picture('avatars', slug);
      icon.loading = 'lazy';
      const choice = button('choice', name, icon, node('span', '', hero.zh));
      choice.dataset.slug = slug;
      choice.addEventListener('click', () => {
        const { side, index } = editing;
        state[side][index] = slug;
        picker.close();
        refresh(side, index);
      });
      grid.append(choice);
      return { choice, slug, hero, key: [hero.zh, hero.name, slug].map(searchKey).join(' ') };
    });

  function filterChoices() {
    const query = searchKey(search.value);
    for (const b of filters) b.setAttribute('aria-pressed', String(filterRole === b.dataset.pickerRole));
    for (const { choice, hero, key } of choices) {
      choice.hidden = !(filterRole === 'all' || hero.roles.includes(filterRole)) || !key.includes(query);
    }
    byId('picker-empty').hidden = !!grid.querySelector('button:not([hidden])');
    grid.scrollTop = 0;
  }

  function openPicker(side, index) {
    editing = { side, index };
    byId('picker-title').textContent = (state[side][index] ? '更換' : '選擇') + sideNames[side];
    filterRole = 'all';
    search.value = '';
    for (const { choice, slug } of choices) {
      const picked = state.allies.includes(slug) ? '我方' : state.enemies.includes(slug) ? '敵方' : '';
      choice.disabled = !!picked;
      choice.dataset.picked = picked;
    }
    filterChoices();
    picker.showModal();
    grid.scrollTop = 0;
  }

  search.addEventListener('input', filterChoices);
  search.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing || !searchKey(search.value)) return;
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
  byId('close-picker').addEventListener('click', () => picker.close());
  picker.addEventListener('click', (event) => {
    if (event.target !== picker) return;
    const box = picker.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) picker.close();
  });

  function drawLineup(side) {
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
      pick.disabled = !state.role;
      pick.dataset.slot = index;
      pick.addEventListener('click', () => openPicker(side, index));
      const slot = node('div', 'slot', pick);
      if (hero) {
        pick.append(picture('avatars', slug), node('span', 'picked-name', hero.zh));
        const remove = button('remove-pick', '移除' + hero.zh, '×');
        remove.addEventListener('click', () => {
          team[index] = '';
          refresh(side, index);
        });
        slot.append(remove);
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
    if (!state.role) {
      title.textContent = '推薦英雄';
      status.textContent = '依 Fire 和 Guides 的紀錄，找出能搭配隊友、克制對手的英雄。';
      return;
    }
    const allies = state.allies.filter(Boolean);
    const enemies = state.enemies.filter(Boolean);
    const active = allies.length + enemies.length > 0;
    const ranked = rankDraft(data, state.role, allies, enemies);
    const positive = ranked.filter((r) => r.score > 0).length;
    const count = Math.min(6, positive || ranked.length);
    title.textContent = roles.get(state.role) + (positive ? '推薦' : '英雄');
    if (!active) status.textContent = '目前依評級排序。加入隊友或對手後，會改依陣容推薦。';
    else if (!positive) status.textContent = '目前沒有正分英雄，以下列出可選英雄供參考。';
    else status.textContent = '共 ' + positive + ' 位符合陣容' +
      (!expanded && positive > count ? '，顯示前 ' + count + ' 位。' : '。');

    const shown = expanded ? ranked : ranked.slice(0, count);
    for (const [i, result] of shown.entries()) {
      if (positive && i === positive) results.append(node('h3', 'other-choices', '其他可選英雄'));
      results.append(recommendation(result, champions, active));
    }
    more.hidden = count >= ranked.length;
    more.textContent = expanded ? '收合列表' : '查看全部 ' + ranked.length + ' 位可選英雄';
    more.setAttribute('aria-expanded', String(expanded));
  }

  function refresh(side, index) {
    expanded = false;
    roleSelect.value = state.role;
    roleIcon.replaceChildren(state.role ? picture('roles', state.role) : rolePlaceholder);
    byId('my-role-label').textContent = roles.get(state.role);
    byId('reset-draft').disabled = !state.role;
    byId('draft-hint').textContent = state.role
      ? '點位置換路，點 ＋ 加入英雄。'
      : '先點左下方「我的位置」選路。';
    drawLineup('allies');
    drawLineup('enemies');
    if (side) byId(side).querySelector('[data-slot="' + index + '"]').focus({ preventScroll: true });
    drawResults();
    // The sticky teams can be edited while the top picks are offscreen.
    if (state.role) byId('result-title').scrollIntoView({ block: 'nearest' });
    saveDraft(state);
  }

  roleSelect.addEventListener('change', () => {
    state.role = roleSelect.value;
    refresh();
  });
  byId('reset-draft').addEventListener('click', () => {
    state.role = '';
    state.allies.fill('');
    state.enemies.fill('');
    refresh();
    roleSelect.focus();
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
