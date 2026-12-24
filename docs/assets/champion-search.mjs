// Fold characters used in champion names and aliases, including mixed-script queries.
// Each pair maps the first character to the second, e.g. 師 → 师.
const variants = new Map(`
  亞亚 佈布 來来 侶侣 俠侠 倫伦 傑杰 兒儿 內内 凱凯 剋克 剎刹 劍剑 叢丛 吶呐 啓启
  啟启 喚唤 圖图 埡垭 執执 墮堕 壓压 夢梦 奧奥 奪夺 姊姐 姍姗 婦妇 婭娅 媽妈
  孫孙 寶宝 屬属 師师 庫库 彈弹 彌弥 彿佛 復复 恆恒 悅悦 惡恶 懲惩 懼惧 戰战
  戲戏 擁拥 敗败 敵敌 斷断 時时 條条 極极 榮荣 槍枪 樂乐 樹树 機机 歐欧 歷历
  殤殇 汎泛 淵渊 溫温 滅灭 滌涤 漢汉 澤泽 烏乌 無无 煉炼 熾炽 燈灯 燭烛 燼烬
  爭争 爺爷 爾尔 獄狱 獅狮 獵猎 獸兽 瑪玛 畫画 異异 發发 盧卢 眾众 砲炮 籟籁
  籠笼 紅红 納纳 紛纷 統统 絲丝 維维 縮缩 總总 羅罗 羈羁 羣群 義义 聖圣 脫脱
  腳脚 臺台 興兴 茲兹 荊荆 萊莱 萬万 蓋盖 蓮莲 薩萨 藍蓝 蘭兰 蘿萝 虛虚 蝟猬
  蟲虫 蠍蝎 蠻蛮 衆众 術术 裏里 裡里 製制 諾诺 護护 貍狸 貓猫 貝贝 費费 賈贾
  賞赏 賽赛 趙赵 車车 輝辉 輪轮 遊游 運运 達达 遠远 醫医 銳锐 鋒锋 鋼钢 錘锤
  錫锡 鎔镕 鎖锁 鎚锤 鎧铠 鏈链 鏡镜 鐘钟 鐮镰 鐵铁 鑄铸 長长 間间 闇暗 關关
  陽阳 隊队 險险 隱隐 隻只 雙双 雛雏 離离 雲云 電电 靈灵 韋韦 頓顿 領领 頭头
  風风 飛飞 馬马 騎骑 騰腾 驅驱 髮发 鬥斗 魘魇 魚鱼 魯鲁 鮫鲛 鱷鳄 鴉鸦 麗丽
  麥麦 黃黄 齊齐 龍龙 龜龟
`.trim().split(/\s+/).map(pair => [...pair]));

function searchKey(text) {
  return text.normalize('NFKC').toLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, '')
    .replace(/\p{Script=Han}/gu, ch => variants.get(ch) ?? ch);
}

export function createChampionSearch(termsBySlug) {
  // Keep term boundaries so a match cannot span two unrelated aliases.
  const index = new Map(Object.entries(termsBySlug).map(([slug, terms]) =>
    [slug, [slug, ...terms].map(searchKey).join(' ')]));
  return (text) => {
    const query = searchKey(text);
    return { query, matches: slug => index.get(slug).includes(query) };
  };
}

const historyKey = 'rift-matchups-recent-searches';

// Keep the latest spelling for equivalent searches, including mixed Chinese scripts.
export function recentTerms(values) {
  const terms = new Map();
  if (!Array.isArray(values)) return [];
  for (const value of values) {
    if (typeof value !== 'string' || value.length > 64) continue;
    const key = searchKey(value);
    if (key && !terms.has(key)) terms.set(key, value.trim());
    if (terms.size === 5) break;
  }
  return [...terms.values()];
}

function readHistory() {
  try {
    return recentTerms(JSON.parse(localStorage.getItem(historyKey)));
  } catch {
    return [];
  }
}

export function setupSearchHistory(input, hasResults) {
  const field = input.closest('.champion-search');
  const panel = field.querySelector('#recent-searches');
  const list = panel.querySelector('.recent-terms');
  let edited = false;

  function remember() {
    if (!edited) return;
    edited = false;
    const term = input.value.trim();
    if (!term || !hasResults() || !searchKey(term)) return;
    try {
      localStorage.setItem(historyKey, JSON.stringify(recentTerms([term, ...readHistory()])));
    } catch {
      // Filtering still works when the browser blocks storage.
    }
  }

  function hide() {
    panel.hidden = true;
  }

  function show() {
    if (input.value || !panel.hidden) return;
    const terms = readHistory();
    if (!terms.length) return;
    list.replaceChildren(...terms.map(term => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = term;
      button.addEventListener('click', () => {
        input.value = term;
        input.dispatchEvent(new Event('input'));
        input.dispatchEvent(new Event('change'));
        input.focus();
      });
      return button;
    }));
    panel.hidden = false;
  }

  // Don't cover the champion grid when the picker automatically focuses its search.
  input.addEventListener('click', show);
  input.addEventListener('focus', () => { if (!input.autofocus) show(); });
  input.addEventListener('input', () => {
    edited = true;
    if (input.value) hide();
    else show();
  });
  input.addEventListener('change', remember);
  window.addEventListener('pagehide', () => {
    remember();
    hide();
  });
  window.addEventListener('storage', event => {
    if (event.key === historyKey || event.key === null) hide();
  });
  field.addEventListener('keydown', event => {
    if (event.isComposing) return;
    if (event.target === input && event.key === 'Enter') remember();
    if (event.target === input && event.key === 'ArrowDown') {
      show();
      if (!panel.hidden) {
        event.preventDefault();
        list.firstElementChild.focus();
      }
    }
    if (event.key === 'Escape' && !panel.hidden) {
      event.preventDefault();
      input.focus();
      hide();
    }
  });
  panel.querySelector('.clear-searches').addEventListener('click', () => {
    try {
      localStorage.removeItem(historyKey);
    } catch {
      // Storage access may have changed since the panel opened.
    }
    input.focus();
    hide();
  });
  document.addEventListener('pointerdown', event => { if (!field.contains(event.target)) hide(); });
  document.addEventListener('focusin', event => { if (!field.contains(event.target)) hide(); });
  field.closest('dialog')?.addEventListener('close', hide);
  return remember;
}
