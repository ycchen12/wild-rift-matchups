// The HTML contains the default Traditional Chinese interface and source headings.
// Leave guide data, search terms, URLs and user input intact.
(() => {
  const root = document.documentElement;
  const control = document.getElementById('language-select');
  const storageKey = 'rift-matchups-language';
  const locales = ['zh-Hant', 'zh-Hans', 'en'];
  const bindings = [];
  // In the generated HTML these labels match the original guide categories,
  // which are also used to verify each group of items, spells and runes.
  const headings = {
    'Skill Order': ['技能加點順序', '技能加点顺序'],
    'Item Build': ['出裝', '出装'],
    'Spells & Runes': ['召喚師技能與符文', '召唤师技能与符文'],
    'Starting Item': ['起手裝', '出门装'],
    Boots: ['鞋子', '鞋子'],
    'Core Items': ['核心裝備', '核心装备'],
    'Core Build': ['核心出裝', '核心出装'],
    'Final Build': ['完整出裝', '完整出装'],
    'Buy Before Rod of Ages': ['時光之杖前先買', '时光之杖前先买'],
    'Situational Items': ['情境裝備', '备选装备'],
    'Summoner Spells': ['召喚師技能', '召唤师技能'],
    'Main Spells': ['主要召喚師技能', '主要召唤师技能'],
    'Situational Spells': ['情境召喚師技能', '备选召唤师技能'],
    Runes: ['符文', '符文'],
    Keystone: ['關鍵符文', '基石符文'],
    Primary: ['主系', '主系'],
    Secondary: ['副系', '副系'],
    'Situational Runes': ['情境符文', '备选符文'],
  };
  for (const heading of document.querySelectorAll('.build-category h4, .build-group h5')) {
    const en = heading.textContent;
    const labels = headings[en];
    if (labels) bindings.push(i => { heading.textContent = labels[i] ?? en; });
  }

  // A label can share its element with an icon, counter or nested control.
  // Retain the original text node and whitespace to keep those children intact.
  for (const key of ['text', 'title', 'aria-label', 'placeholder', 'alt', 'content']) {
    const attr = 'data-hans-' + key;
    for (const el of document.querySelectorAll('[' + attr + ']')) {
      const variants = [el.getAttribute(attr), el.getAttribute('data-en-' + key)];
      if (key === 'text') {
        const node = [...el.childNodes].find(n => n.nodeType === Node.TEXT_NODE && n.data.trim());
        const original = node.data;
        const values = [original, ...variants.map(v => original.replace(original.trim(), () => v))];
        bindings.push(i => { node.data = values[i]; });
      } else {
        const values = [el.getAttribute(key), ...variants];
        bindings.push(i => el.setAttribute(key, values[i]));
      }
    }
  }

  function t(hant, hans, en) {
    return root.lang === 'en' ? en : root.lang === 'zh-Hans' ? hans : hant;
  }

  window.riftI18n = { t, name: hero => t(hero.zh, hero.zhHans, hero.name) };

  function setLanguage(value) {
    const index = Math.max(0, locales.indexOf(value));
    const language = locales[index];
    control.value = language;
    root.lang = language;
    for (const update of bindings) update(index);
    document.dispatchEvent(new Event('rift-languagechange'));
  }

  function restoreLanguage() {
    let saved;
    try {
      saved = localStorage.getItem(storageKey);
    } catch {
      saved = root.lang;
    }
    setLanguage(saved);
  }

  control.addEventListener('change', () => {
    setLanguage(control.value);
    try {
      localStorage.setItem(storageKey, root.lang);
    } catch {
      // The selection still works on this page when storage is unavailable.
    }
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) restoreLanguage();
  });
  restoreLanguage();
  control.parentElement.hidden = false;
})();
