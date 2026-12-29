"""Build the static GitHub Pages site using the checked-in champion snapshot."""

from collections import defaultdict
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from draft_data import draft_data


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'docs'
GAME_TITLE = 'League of Legends: Wild Rift'
ASSET_VERSIONS = {
    name: sha256((OUTPUT / 'assets' / name).read_bytes()).hexdigest()[:12]
    for name in ('site.css', 'site.js', 'theme.js', 'draft.css', 'draft.mjs', 'draft-ranking.mjs',
                 'champion-search.mjs', 'language.js', 'favicon.svg', 'favicon.png')
}
ROLES = {'baron': '上路', 'jungle': '打野', 'mid': '中路', 'duo': '雙人路', 'support': '輔助'}
ROLE_NAMES = {
    'baron': ('上路', 'Baron'), 'jungle': ('打野', 'Jungle'), 'mid': ('中路', 'Mid'),
    'duo': ('双人路', 'Dragon'), 'support': ('辅助', 'Support'), 'unknown': ('未标分路', 'Unspecified'),
}
ROLE_SUFFIXES = {
    '（Fire 僅反查）': ('（Fire 仅反查）', ' (Fire reverse lookup only)'),
    '（僅反查）': ('（仅反查）', ' (reverse lookup only)'),
    '（形態未標）': ('（形态未标）', ' (form unspecified)'),
}
DRAFT_ART = {'baron': 'darius', 'jungle': 'lee-sin', 'mid': 'ahri', 'duo': 'jinx', 'support': 'thresh'}
KINDS = {
    'counters': ('Counters', '克制誰', '克制谁'),
    'counteredBy': ('Countered By', '被誰克制', '被谁克制'),
    'synergies': ('Synergizes With', '推薦隊友', '推荐队友'),
}
NOTE_LABELS = {
    'Fire 判定互相剋制': ('Fire 判定互相克制', 'Fire lists both as counters'),
    'Fire 與 Guides 判定相反': ('Fire 与 Guides 判定相反', 'Fire and Guides disagree'),
    '形態不同': ('形态不同', 'Different forms'),
    '位置不同': ('分路不同', 'Different roles'),
}
COUNTER_INVERSES = {'counters': 'counteredBy', 'counteredBy': 'counters'}
MATCHUP_SOURCES = {
    'fire': 'Wild Rift Fire',
    'guides': 'Wild Rift Guides',
}
BUILD_SOURCES = {
    'fire': ('Fire 推薦', 'www.wildriftfire.com'),
    'guides': ('Guides 推薦', 'www.wildriftguides.com'),
}
SITUATIONAL_CLASSES = {'Situational Items': 'build-item-swaps', 'Situational Runes': 'build-rune-swaps'}
KAYN_FORMS = {'shadow-assassin': 'Shadow Assassin', 'rhaast': 'Rhaast'}
TIER_CLASSES = {'S+': 's-plus', 'S': 's', 'A': 'a', 'B': 'b', 'C': 'c', '未評級': 'unrated'}


def load(name):
    return json.loads((ROOT / 'data' / f'{name}.json').read_text(encoding='utf-8'))


def i18n(hans, en, attr='text'):
    """Mark a text node or attribute, leaving the original HTML as the default."""
    return f'data-hans-{attr}="{escape(hans)}" data-en-{attr}="{escape(en)}"'


def translated(text, hans, en):
    return f'<span {i18n(hans, en)}>{escape(text)}</span>'


def avatar(prefix, slug, *, classes='', size=144, lazy=True):
    loading = ' loading="lazy"' if lazy else ''
    return (f'<img class="{classes}" src="{prefix}assets/avatars/{slug}.webp" '
            f'alt="" width="{size}" height="{size}" decoding="async"{loading}>')


def role_symbol(prefix, role, label='', *, decorative=False):
    name = ROLES.get(role)
    if not name:
        return translated(label, *ROLE_NAMES['unknown']) if label else ''
    cn, en = ROLE_NAMES[role]
    suffix = label.removeprefix(name) if label else ''
    cn_suffix, en_suffix = ROLE_SUFFIXES.get(suffix, (suffix, suffix.replace('（', ' (').replace('）', ')').replace('／', ' / ')))
    extra = f'<span class="role-label" {i18n(cn_suffix, en_suffix)}>{escape(suffix)}</span>' if suffix else ''
    alt = '' if decorative else name
    alt_attr = '' if decorative else i18n(cn, en, 'alt')
    return (f'<span class="role-symbol" title="{escape(label or name)}" {i18n(cn + cn_suffix, en + en_suffix, "title")}>'
            f'<img class="role-icon" src="{prefix}assets/roles/{role}.png" alt="{alt}" {alt_attr} '
            f'width="24" height="24">{extra}</span>')


def role_button(prefix, role, class_name, filter_attribute):
    name = ROLES.get(role, '未標位置')
    cn, en = ROLE_NAMES[role]
    return (f'<button class="{class_name}" type="button" {filter_attribute}="{role}" '
            f'{i18n(cn, en, "aria-label")} {i18n(cn, en, "title")} '
            f'aria-pressed="false" aria-label="{name}" title="{name}">'
            f'{role_symbol(prefix, role, name, decorative=True)}</button>')


def role_filter_controls(prefix, roles, class_name, filter_attribute):
    buttons = ''.join(role_button(prefix, role, class_name, filter_attribute) for role in roles)
    return f'''<button class="{class_name}" type="button" {filter_attribute}="all" aria-pressed="true" {i18n('全部', 'All')}>全部</button>{buttons}
          <label class="role-multi" {i18n('多选', 'Multi')}><input type="checkbox" autocomplete="off" data-role-multi>多選</label>'''


def champion_search(*, picker=False):
    attributes = 'id="picker-search" autofocus enterkeyhint="done"' if picker else 'data-champion-search'
    return f'''<div class="champion-search">
          <label class="search-field">
            <span class="search-icon" aria-hidden="true"></span>
            <input type="search" {attributes} autocomplete="off" aria-controls="recent-searches"
                   aria-label="搜尋英雄" placeholder="搜尋中英文名稱或暱稱"
                   {i18n('搜索英雄', 'Search champions', 'aria-label')} {i18n('搜索中英文名称或昵称', 'Name or nickname', 'placeholder')}>
          </label>
          <div id="recent-searches" role="group" aria-labelledby="recent-title" hidden>
            <span id="recent-title" {i18n('最近搜索', 'Recent searches')}>最近搜尋</span>
            <button type="button" class="clear-searches" {i18n('清除记录', 'Clear history')}>清除紀錄</button>
            <div class="recent-terms"></div>
          </div>
        </div>'''


def search_script(champions, prefix):
    aliases = load('champion-aliases')
    if aliases.keys() != champions.keys():
        raise ValueError(f'Check champion search aliases: {aliases.keys() ^ champions.keys()}')
    terms = {slug: [hero['name'], hero['zh'], hero['zhHans'], *aliases[slug]] for slug, hero in champions.items()}
    payload = json.dumps(terms, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return f'''import {{ createChampionSearch, setupSearchHistory }} from '{prefix}assets/champion-search.mjs?v={ASSET_VERSIONS["champion-search.mjs"]}';
      const championSearch = createChampionSearch({payload});'''


def shell(titles, descriptions, prefix, content, *, current=False, draft=False):
    title, cn_title, en_title = (f'{name} · Rift Matchups' for name in titles)
    description, cn_desc, en_desc = (f'{GAME_TITLE} · {text}' for text in descriptions)
    logo = f"{prefix}assets/favicon.svg?v={ASSET_VERSIONS['favicon.svg']}"
    page = ' aria-current="page"' if current else ''
    if draft:
        extra = f'\n  <link rel="stylesheet" href="{prefix}assets/draft.css?v={ASSET_VERSIONS["draft.css"]}">'
        nav = f'<a class="page-switch" href="../index.html" {i18n("英雄列表", "Champions")}>英雄列表</a>'
    else:
        extra = '' if current else f'\n  <script type="module" src="{prefix}assets/site.js?v={ASSET_VERSIONS["site.js"]}"></script>'
        nav = f'''<a class="page-switch draft-link" href="{prefix}draft/index.html" {i18n('模拟选角', 'Draft')}>
        <svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 16 3 3l1 5 10 10M13 20l7-7m-4 3 5 5M14.5 9.5 21 3l-1 5-3 3M10 18l1-1M4 13l7 7m-3-4-5 5"/>
        </svg>模擬選角</a>'''
    return f'''<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{escape(description)}" {i18n(cn_desc, en_desc, 'content')}>
  <meta name="theme-color" content="#ffffff">
  <title {i18n(cn_title, en_title)}>{escape(title)}</title>
  <link rel="icon" href="{prefix}assets/favicon.png?v={ASSET_VERSIONS['favicon.png']}" type="image/png" sizes="64x64">
  <link rel="icon" href="{logo}" type="image/svg+xml" sizes="any">
  <script src="{prefix}assets/theme.js?v={ASSET_VERSIONS['theme.js']}"></script>
  <script src="{prefix}assets/language.js?v={ASSET_VERSIONS['language.js']}" defer></script>
  <link rel="stylesheet" href="{prefix}assets/site.css?v={ASSET_VERSIONS['site.css']}">{extra}
</head>
<body>
  <a class="skip-link" href="#main" {i18n('跳到主要内容', 'Skip to content')}>跳到主要內容</a>
  <header class="site-header">
    <div class="shell header-inner">
      <a class="wordmark" href="{prefix}index.html"{page}><img class="wordmark-mark" src="{logo}" width="25" height="25" alt=""> Rift Matchups</a>
      {nav}
      <label class="language-picker" title="語言" {i18n('语言', 'Language', 'title')} hidden>
        <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M8 2v3M2 5h12m-2.5 0C10.6 10 7.4 13.8 2.5 16M5 8c1.3 2.9 3.5 5 6.2 6.5"/>
          <path d="M12 21 17 9l5 12m-8.3-4h6.6"/>
        </svg>
        <select id="language-select" aria-label="語言" {i18n('语言', 'Language', 'aria-label')} autocomplete="off">
          <option lang="zh-Hant" value="zh-Hant" selected>正體中文</option>
          <option lang="zh-Hans" value="zh-Hans">简体中文</option>
          <option lang="en" value="en">English</option>
        </select>
      </label>
      <button class="theme-toggle" type="button" aria-label="夜間模式" aria-pressed="false" hidden>
        <svg class="theme-moon" aria-hidden="true" viewBox="0 0 24 24">
          <path d="M20.6 15.1A9 9 0 0 1 8.9 3.4a9 9 0 1 0 11.7 11.7Z"/>
        </svg>
        <svg class="theme-sun" aria-hidden="true" viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="4"/>
          <path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4"/>
        </svg>
      </button>
    </div>
  </header>
  {content}
  <footer class="site-footer">
    <div class="shell footer-inner">
      <p>{translated('分路評級、對戰、技能加點、出裝與符文參考', '分路评级、对战、技能加点、出装与符文参考', 'Tiers, matchups, skill orders, builds and runes come from')} <a href="https://www.wildriftfire.com/tier-list">Wild Rift Fire</a> {translated('和', '和', 'and')} <a href="https://www.wildriftguides.com/">Wild Rift Guides</a>{translated('。首頁依 Fire 評級排序。模擬選角分數由本站依隊友搭配與克制關係計算，不代表勝率。', '。首页按 Fire 评级排序。模拟选角分数由本站根据队友搭配与克制关系计算，不代表胜率。', '. The homepage uses Fire tiers. Draft scores reflect synergies and counters. They do not predict win rates.')}</p>
      <p>{translated('英雄頭像與分路圖示取自 Fire 攻略，英雄中文名與橫幅取自', '英雄头像与分路图标取自 Fire 攻略，英雄横幅取自', 'Portraits and role icons come from Fire guides. Banners come from the ')}<a href="https://wildrift.leagueoflegends.com/zh-tw/champions/" {i18n('《英雄联盟手游》官网', 'official Wild Rift site')}>《激鬥峽谷》官網</a>{translated('。', '。', '.')} <a href="https://github.com/ycchen12/wild-rift-matchups" {i18n('GitHub 源码', 'Source on GitHub')}>GitHub 原始碼</a></p>
      <p lang="en">Rift Matchups is an unofficial {escape(GAME_TITLE)} fan site created under Riot Games’ <a href="https://www.riotgames.com/en/legal">Legal Jibber Jabber</a> policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.</p>
    </div>
  </footer>
</body>
</html>
'''


def champion_href(slug, prefix, role=None):
    path = f'{prefix}champions/{slug}/index.html'
    return f'{path}?{urlencode({"role": role})}' if role else path


def champion_names(champion, primary, secondary):
    name = champion['name']
    translations = i18n(champion['zhHans'], name)
    return (f'<span class="{primary}" {translations}>{escape(champion["zh"])}</span> '
            f'<span class="{secondary}" lang="en">{escape(name)}</span>')


def tier_card(champion, role, form=""):
    slug = champion['slug']
    form_label = f'<span class="card-form">{escape(form)}</span>' if form else ''
    form_attr = f' data-form="{escape(form)}"' if form else ''
    return f'''<li class="tier-card" data-role="{role}" data-slug="{slug}"{form_attr}>
      <a class="champion-card" href="{champion_href(slug, '', role)}">
        <span class="card-image">{avatar('', slug)}</span>
        {champion_names(champion, 'card-name', 'card-en')}{form_label}
        <span class="card-role">{role_symbol('', role)}</span>
      </a>
    </li>'''


def tier_row(label, rankings, champions):
    tier_id = TIER_CLASSES[label]
    translations = i18n('未评级', 'Unrated') if tier_id == 'unrated' else ''
    cards = '\n'.join(tier_card(champions[rank['id']], rank['role'].lower(), rank.get('form','')) for rank in rankings)
    return f'''<section class="tier-row" data-tier="{tier_id}" aria-labelledby="tier-{tier_id}">
      <h2 class="tier-label" id="tier-{tier_id}"><span class="tier-label-name" {translations}>{label}</span></h2>
      <ul class="tier-cards">{cards}</ul>
    </section>'''


def draft_feature():
    roles = ''.join(f'''<a class="draft-start" data-draft-role="{role}" href="draft/index.html?role={role}"
         aria-label="模擬選角，選擇{ROLES[role]}" {i18n('模拟选角，选择' + ROLE_NAMES[role][0], 'Draft as ' + ROLE_NAMES[role][1], 'aria-label')}>
        <img class="draft-art" src="assets/banners/{slug}.webp" alt="">
        <span {i18n(*ROLE_NAMES[role])}>{role_symbol('', role, decorative=True)}{ROLES[role]}</span>
      </a>''' for role, slug in DRAFT_ART.items())
    return f'''<nav class="draft-feature" aria-label="模擬選角" {i18n('模拟选角', 'Draft', 'aria-label')}>
      <a class="draft-intro-link" href="draft/index.html">
        <strong {i18n('模拟选角', 'Draft')}>模擬選角
          <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 12h16m-7-7 7 7-7 7"/>
          </svg>
        </strong>
        <span {i18n('选择分路，根据双方阵容推荐英雄', 'Pick a role to get team-based recommendations')}>選擇分路，依雙方陣容推薦英雄</span>
      </a>
      {roles}
    </nav>'''


def fire_preview_section(champions, previews):
    """Explicitly incomplete source guides, never used as ranked draft picks."""
    groups = []
    for record in previews:
        name, url = escape(record['name']), escape(record['sourceUrl'])
        targets = []
        for key, zh, cn, en in (
            ('counteredBy', '被克制', '被克制', 'Countered by'),
            ('synergies', '隊友搭配', '队友搭配', 'Synergies')):
            names = ', '.join(escape(champions[x['slug']]['name']) for x in record[key])
            targets.append(f'<p><strong {i18n(cn,en)}>{zh}</strong>: {names}</p>')
        stats = ' · '.join(escape(x['name']) + ': ' + ', '.join(map(str, x['levels']))
                           for x in record['statUpgrades'])
        groups.append(f"""
        <details class="preview-guide">
          <summary>{name} · Wild Rift Fire · TBD</summary>
          <p {i18n('原站仍标记为 Coming Soon，暂不参与排行榜或模拟选角。','Source marked Coming Soon; excluded from ranked and draft recommendations.')}>原站仍標記為 Coming Soon，暫不參與排行榜或模擬選角。</p>
          <p><a href="{url}" {i18n('查看原攻略', 'View original guide')}>查看原攻略</a> · Patch {escape(record['patch'])}</p>
          {''.join(targets)}
          <p><strong {i18n('属性加点等级','Stat upgrade levels')}>屬性加點等級</strong>: {stats}</p>
          {build_groups(record['items'], 'Items')}
          {build_groups(record['runes'], 'Runes')}
          {build_groups(record['spells'], 'Spells')}
        </details>""")
    return ''.join(groups).strip()


def tier_page(champions, rank_data):
    buckets = defaultdict(list)
    for entry in rank_data['entries']:
        buckets[entry['tier']].append(entry)
    buckets['未評級'] = rank_data['unrated']
    rows = '\n'.join(tier_row(tier, buckets[tier], champions) for tier in TIER_CLASSES if buckets[tier])
    filters = role_filter_controls('', ROLES, 'role-filter', 'data-filter')
    description = i18n(
        '汇总 Wild Rift Fire 和 Wild Rift Guides 的英雄评级。榜单按 Fire 排序，点击英雄即可对比。',
        'Select a champion to compare ratings from Wild Rift Fire and Wild Rift Guides. This list follows Fire’s tiers.',
    )
    content = f'''<main id="main" data-tier-page>
    <div class="shell">{draft_feature()}</div>
    <div class="shell catalog-intro">
      <h1 class="catalog-title" {i18n('英雄评级榜', 'Champion Tier List')}>英雄分級表</h1>
      <p class="catalog-description" {description}>彙整 Wild Rift Fire 與 Wild Rift Guides 的英雄評級。榜單依 Fire 排序，點選英雄即可比較。</p>
    </div>
    <div class="shell catalog">
      <div class="catalog-tools" hidden data-catalog-tools>
        <div class="role-filters" role="group" aria-label="位置篩選" {i18n('分路筛选', 'Filter by role', 'aria-label')}>
          {filters}
        </div>
        {champion_search()}
      </div>
      <p class="listing-info" aria-live="polite" data-count></p>
      <div class="tier-board">{rows}</div>
      {fire_preview_section(champions, load('fire-previews')['guides'])}
      <p class="empty-state" data-empty hidden {i18n('找不到符合条件的英雄。', 'No champions match these filters.')}>找不到符合條件的英雄。</p>
    </div>
    <script type="module">
      import {{ setupTierList }} from './assets/site.js?v={ASSET_VERSIONS['site.js']}';
      {search_script(champions, './')}
      setupTierList(document.querySelector('[data-tier-page]'), championSearch, setupSearchHistory);
    </script>
  </main>'''
    return shell(('英雄分級表', '英雄评级榜', 'Champion Tier List'),
                 ('英雄分級、剋制對手與隊友搭配。', '英雄评级、克制对手与队友搭配。', 'Champion tiers, counters and synergies.'),
                 '', content, current=True)


def draft_page(champions, tiers):
    roles = ''.join(f'<option value="{role}" {i18n(*ROLE_NAMES[role])}>{name}</option>' for role, name in ROLES.items())
    role_choices = ''.join(
        f'<button type="button" data-start-role="{role}" {i18n(*ROLE_NAMES[role])}>{role_symbol("../", role, decorative=True)}{name}</button>'
        for role, name in ROLES.items()
    )
    filters = ''.join(role_button('../', role, 'role-filter', 'data-picker-role') for role in ROLES)
    roster = draft_data(champions, tiers)
    for slug, hero in roster['champions'].items():
        hero['zhHans'] = champions[slug]['zhHans']
    payload = json.dumps(roster, ensure_ascii=False, separators=(',', ':'))
    payload = payload.replace('<', r'\u003c')
    content = f'''<main id="main" class="shell draft-page">
    <div class="draft-intro">
      <div>
        <h1 {i18n('模拟选角', 'Draft')}>模擬選角</h1>
        <p id="draft-hint">先選自己的分路，再加入隊友和對手。</p>
      </div>
      <button id="open-matchups" type="button" {i18n('双方对战', 'Matchups')} aria-haspopup="dialog" aria-controls="team-matchups" disabled>
        <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7h18l-4-4M21 17H3l4 4"/></svg>雙方對戰
      </button>
      <button id="reset-draft" type="button" {i18n('重置', 'Reset')} disabled>
        <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4v6h6M3 10a9 9 0 1 1 1.4 7"/></svg>重設
      </button>
    </div>
    <noscript>請開啟 JavaScript 以使用模擬選角。</noscript>
    <section id="start-roles" aria-labelledby="start-roles-title" hidden>
      <p class="role-step" {i18n('第一步', 'Step 1')}>第一步</p>
      <h2 id="start-roles-title" {i18n('这场你走哪一路？', 'Which role are you playing?')}>這場你走哪一路？</h2>
      <p class="role-guide" {i18n('选好位置就能看推荐，之后可在「我的位置」换路。', 'Choose a role for recommendations. You can change it later under “My role”.')}>選好位置就能看推薦，之後可在「我的位置」換路。</p>
      <div class="role-choices">{role_choices}</div>
    </section>
    <div class="draft-board">
      <section class="lineup allies" aria-label="我方隊友" {i18n('我方队友', 'Allies', 'aria-label')}>
        <h2 {i18n('我方', 'Allies')}>我方 <span id="allies-count"></span><span class="lineup-total" hidden {i18n('合计', 'Total')}>合計 <strong id="allies-total"></strong></span></h2>
        <div class="lineup-slots" id="allies">
          <label class="self-slot">
            <span id="my-role-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
                <circle cx="12" cy="7" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>
              </svg>
            </span>
            <span id="my-role-label" aria-hidden="true">我的位置</span>
            <select id="my-role" aria-label="我的位置" {i18n('我的位置', 'My role', 'aria-label')} autocomplete="off">
              <option value="" disabled selected {i18n('我的位置', 'My role')}>我的位置</option>{roles}
            </select>
          </label>
        </div>
      </section>
      <section class="lineup enemies" aria-label="敵方英雄" {i18n('敌方英雄', 'Enemies', 'aria-label')}>
        <h2 {i18n('敌方', 'Enemies')}>敵方 <span id="enemies-count"></span><span class="lineup-total" hidden {i18n('合计', 'Total')}>合計 <strong id="enemies-total"></strong></span></h2>
        <div class="lineup-slots" id="enemies"></div>
      </section>
    </div>
    <section class="suggestions" aria-labelledby="result-title" hidden>
      <div class="result-heading">
        <h2 id="result-title">推薦英雄</h2>
        <button type="button" id="explain" aria-expanded="false" aria-controls="score-rules" {i18n('计分说明', 'Scoring')}>計分說明</button>
      </div>
      <div id="score-rules" hidden>
        <p {i18n('每位能搭配的队友、能克制的对手各加 1 分，被一位对手克制扣 1 分。两站都推荐也只算一次。双向克制或没有记录都不计分。分数用来比较阵容搭配，不代表胜率。', 'Gain 1 point per ally you synergize with or enemy you counter. Lose 1 point per enemy who counters you. Each matchup counts once across both sources. Conflicting or missing matchups score zero. Scores measure team fit and do not predict win rates.')}>每位能搭配的隊友、能克制的對手各加 1 分，被一位對手克制扣 1 分。兩站都推薦也只算一次。雙向克制或沒有紀錄都不計分。分數用來比較陣容搭配，不代表勝率。</p>
        <p {i18n('只筛选你的分路，其他英雄不限定分路。凯隐两种形态分开计算，显示排名靠前的形态。同分时，Fire 和 Guides 的平均评级较高者优先。若评级也相同，依次比较有利关系数、两站都支持的有利关系数，最后按英文名排序。', 'Only your picks are filtered by role. Both Kayn forms are scored separately and the higher-ranked form is shown. Tied scores favor the higher average tier across Fire and Guides. Remaining ties favor more positive matchups, then more positives backed by both sources, then English name.')}>只篩選你的分路，其他英雄不限定分路。慨影兩種形態分開計算，顯示排序較前的形態。同分時，Fire 與 Guides 的平均評級較高者優先。若評級也相同，依序比較有利關係數、兩站都支持的有利關係數，最後按英文名排序。</p>
      </div>
      <p id="draft-status" role="status"></p>
      <div id="draft-results"></div>
      <button type="button" id="show-more" aria-controls="draft-results" hidden></button>
    </section>
    <dialog id="role-prompt" aria-labelledby="role-prompt-title" aria-describedby="role-prompt-hint">
      <div class="role-prompt-heading">
        <h2 id="role-prompt-title" {i18n('先选择你的分路', 'Choose your role first')}>先選擇你的分路</h2>
        <button type="button" id="close-role-prompt" {i18n('取消', 'Cancel')}>取消</button>
      </div>
      <p class="role-guide" id="role-prompt-hint"></p>
      <div class="role-choices">{role_choices}</div>
    </dialog>
    <dialog id="team-matchups" aria-labelledby="matchups-title">
      <div class="matchup-heading">
        <h2 id="matchups-title" {i18n('双方对战', 'Team matchups')}>雙方對戰</h2>
        <button id="close-matchups" type="button" autofocus {i18n('关闭', 'Close')}>關閉</button>
      </div>
      <div class="matchup-scroll">
        <div class="matchup-teams">
          <section id="matchup-allies" aria-label="我方對戰計分" {i18n('我方对战计分', 'Ally matchup scores', 'aria-label')}>
            <h3 {i18n('我方合计', 'Allies total')}>我方合計 <span class="team-total"></span></h3>
            <div class="team-cards"></div>
          </section>
          <section id="matchup-enemies" aria-label="敵方對戰計分" {i18n('敌方对战计分', 'Enemy matchup scores', 'aria-label')}>
            <h3 {i18n('敌方合计', 'Enemies total')}>敵方合計 <span class="team-total"></span></h3>
            <div class="team-cards"></div>
          </section>
        </div>
        <div class="matchup-notes">
          <p {i18n('各队加总已选英雄的分数。队友搭配两人各 +1，克制对手 +1，被克制 −1。', 'Team totals add up the selected champions’ scores. Both allies gain 1 for synergy. Countering an enemy adds 1 and being countered costs 1.')}>各隊加總已選英雄的分數。隊友搭配兩人各 +1，克制對手 +1，被克制 −1。</p>
          <p {i18n('已选英雄不限定分路或形态，同一对象只计一次。双向判定或无记录计 0 分。分数不代表胜率。', 'Each matchup counts once across all roles and forms. Conflicting or missing matchups score zero. These scores do not predict win rates.')}>已選英雄不限定分路或形態，同一對象只計一次。雙向判定或無紀錄計 0 分。分數不代表勝率。</p>
        </div>
      </div>
    </dialog>
    <dialog id="picker" aria-labelledby="picker-title">
      <div class="picker-heading">
        <h2 id="picker-title" {i18n('选择英雄', 'Pick champions')}>選擇英雄</h2>
        <div class="picker-sides" role="group" aria-label="選擇隊伍" {i18n('选择队伍', 'Choose a team', 'aria-label')}>
          <button type="button" id="picker-tab-allies" data-picker-side="allies" aria-controls="picker-allies" {i18n('我方', 'Allies')}>我方 <span></span></button>
          <button type="button" id="picker-tab-enemies" data-picker-side="enemies" aria-controls="picker-enemies" {i18n('敌方', 'Enemies')}>敵方 <span></span></button>
        </div>
        <button id="close-picker" type="button" aria-label="取消" title="取消"
                {i18n('取消', 'Cancel', 'aria-label')} {i18n('取消', 'Cancel', 'title')}>
          <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2" stroke-linecap="round">
            <path d="M4 4L20 20M20 4L4 20"/>
          </svg>
        </button>
        <div class="picker-roster"></div>
      </div>
      <div class="picker-tools">
        <div class="picker-filters" role="group" aria-label="依位置篩選" {i18n('按分路筛选', 'Filter by role', 'aria-label')}>
          <button type="button" class="role-filter" data-picker-role="all" aria-pressed="true" {i18n('全部', 'All')}>全部</button>{filters}
        </div>
        {champion_search(picker=True)}
      </div>
      <div id="picker-grid">
        <p id="picker-empty" role="status" hidden {i18n('找不到符合的英雄，请更换名称或分路。', 'No matches. Try another name or role.')}>找不到符合的英雄，請更換名稱或分路。</p>
      </div>
      <div class="picker-actions">
        <button id="apply-picker" type="button" aria-keyshortcuts="Enter" {i18n('完成', 'Done')}>完成</button>
      </div>
    </dialog>
    <script id="draft-data" type="application/json">{payload}</script>
    <script type="module">
      import {{ rankDraft, scoreLineups }} from '../assets/draft-ranking.mjs?v={ASSET_VERSIONS['draft-ranking.mjs']}';
      import {{ setupDraft }} from '../assets/draft.mjs?v={ASSET_VERSIONS['draft.mjs']}';
      {search_script(champions, '../')}
      setupDraft(rankDraft, scoreLineups, championSearch, setupSearchHistory);
    </script>
  </main>'''
    return shell(('模擬選角', '模拟选角', 'Draft'),
                 ('選擇位置、隊友及對手，依搭配與剋制關係推薦英雄。', '选择分路、队友及对手，根据搭配与克制关系推荐英雄。',
                  'Choose a role, allies and enemies for draft recommendations based on synergies and counters.'),
                 '../', content, draft=True)


def matchup_card(entry, champions, prefix):
    champion = champions[entry['slug']]
    name, zh = escape(champion['name']), escape(champion['zh'])
    label = role_symbol(prefix, entry['role'], entry.get('label') or '')
    position = f'\n          <span class="match-role">{label}</span>' if label else ''
    sites = defaultdict(list)
    for source in entry.get('sources', ('fire',)):
        site = source.split('-', 1)[0]
        source_name = MATCHUP_SOURCES[source]
        if source in entry.get('reverseSources', ()):
            source_name += '（由對手頁反查）'
        sites[site].append(source_name)
    badges = []
    for site, source_names in sites.items():
        title = '、'.join(source_names)
        cn = title.replace('由對手頁反查', '由对手页面反查')
        en = title.replace('（由對手頁反查）', ' (from the opponent’s page)').replace('、', ', ')
        if site == 'guides':
            title += '。原攻略列出英雄，未標對手或隊友的位置'
            cn += '。原攻略列出英雄，未标注对手或队友的分路'
            en += '. The guide lists the champion without specifying their role.'
        translation = i18n(cn, en, 'title') if title != en else ''
        badges.append(f'<span class="match-source" data-source="{site}" title="{escape(title)}" {translation}>{site}</span>')
    link_role = entry.get('linkRole', entry['role'])
    notes = sorted(entry.get('counterNotes', ()))
    context = entry.get('opponentForm')
    if not context and not position and ('scope', '位置不同') in notes:
        context = ROLES.get(link_role)
    if context:
        label = i18n(*ROLE_NAMES[link_role]) if context in ROLES.values() else ''
        badges.append(f'<span class="match-context" {label}>{escape(context)}</span>')
    for kind, text in notes:
        symbol = {'fire': '↔', 'sources': '⇄', 'scope': '≠'}[kind]
        badges.append(f'<span class="match-note" data-matchup-note="{kind}" {i18n(*NOTE_LABELS[text])}>'
                      f'<span aria-hidden="true">{symbol}</span> {escape(text)}</span>')
    return f'''<li><a class="matchup-card" href="{champion_href(champion['slug'], prefix, link_role)}">
      {avatar(prefix, champion['slug'], classes='match-avatar', size=64)}
      <span class="match-copy">
        <span class="match-heading">
          <span class="match-names" title="{zh} {name}" {i18n(champion['zhHans'] + ' ' + champion['name'], champion['name'], 'title')}>
            {champion_names(champion, 'match-name', 'match-en')}
          </span>{position}
        </span>
        <span class="match-sources">{''.join(badges)}</span>
      </span>
    </a></li>'''


def matchup_panel(position, kind, champions, prefix):
    english, chinese, simplified = KINDS[kind]
    cards = '\n'.join(matchup_card(entry, champions, prefix) for entry in position[kind])
    body = (f'<ul class="matchup-list">{cards}</ul>' if cards else
            f'<p class="no-matchups" {i18n("暂无数据", "No data listed")}>資料未列出</p>')
    return f'''<section class="matchup-panel" data-kind="{kind}">
      <h3 class="panel-heading"><span class="panel-kicker" {i18n(simplified, '')}>{chinese}</span>{english}</h3>
      {body}
    </section>'''


def build_option(entry):
    name = entry['name']
    replaces = entry.get('replaces')
    condition = entry.get('condition')
    if entry.get('group') in SITUATIONAL_CLASSES:
        # Guides may recommend buying an item early without replacing anything.
        if entry.get('buildEarly'):
            condition += ' · Build early'
        icons = '<span aria-hidden="true">→</span>'.join(
            f'<img class="build-icon" src="{escape(image)}" alt="{escape(label)}" title="{escape(label)}" '
            'width="40" height="40" '
            'loading="lazy" decoding="async">'
            for image, label in ((entry.get('replacesImage'), replaces), (entry.get('image'), name)) if image
        )
        comparison = f'<span class="build-replacement-icons">{icons}</span>' if icons else ''
        return (f'<li class="build-option build-option-situation">{comparison}'
                f'<strong>{escape(condition)}</strong></li>')
    if replaces:
        name = f'{replaces} → {name}'
    if condition:
        name = f'{name} · {condition}'
    label = escape(name)
    if image := entry.get('image'):
        return (f'<li class="build-option" title="{label}"><img class="build-icon" '
                f'src="{escape(image)}" alt="{label}" width="40" height="40" '
                'loading="lazy" decoding="async"></li>')
    return f'<li class="build-option">{label}</li>'


def build_groups(entries, default_label, *, first_row=(), first_row_class='build-group-row'):
    if not entries:
        return f'<p class="build-missing" {i18n("未列出", "not listed")}><span lang="en">{default_label}</span> 未列出</p>'

    groups = defaultdict(list)
    for entry in entries:
        groups[entry.get('group') or default_label].append(build_option(entry))
    sections = {}
    for label, options in groups.items():
        layout = f' {SITUATIONAL_CLASSES[label]}' if label in SITUATIONAL_CLASSES else ''
        sections[label] = (
            f'<div class="build-group"><h5>{escape(label)}</h5>'
            f'<ul lang="en" class="build-options{layout}">{"".join(options)}</ul></div>'
        )
    row = ''.join(sections.pop(label, '') for label in first_row)
    if row:
        return '\n'.join([f'<div class="{first_row_class}">{row}</div>', *sections.values()])
    return '\n'.join(sections.values())


def skill_order(skills):
    if sorted(skill['slot'] for skill in skills) != [1, 2, 3]:
        raise ValueError('Expected each basic skill exactly once')
    icons = []
    for skill in skills:
        name = escape(skill['name'])
        image = urlsplit(skill['image'])
        if not name or image.scheme != 'https' or not image.hostname:
            raise ValueError(f'Invalid skill: {skill}')
        icons.append(
            f'<li title="{name}"><img class="build-icon" src="{escape(skill["image"])}" '
            f'alt="{name}" width="40" height="40" loading="lazy" decoding="async">'
            f'<span class="skill-slot">{skill["slot"]}</span></li>'
        )
    return f'''<div class="build-category skill-order">
            <h4>Skill Order</h4>
            <ol aria-label="技能點滿優先順序" {i18n('技能加点优先顺序', 'Skill max order', 'aria-label')}>{"".join(icons)}</ol>
          </div>'''


def build_source_panel(source, recommendations):
    label, _ = BUILD_SOURCES[source]
    guide_label = i18n(MATCHUP_SOURCES[source] + ' 原攻略', 'View guide on ' + MATCHUP_SOURCES[source], 'aria-label')
    rune_row = ('Keystone', 'Primary', 'Secondary') if source == 'guides' else ()
    profiles = []
    for record in recommendations:
        title = record.get('title')
        detail = f'\n          <p class="build-profile-title">{escape(title)}</p>' if title else ''
        source_url = escape(record['sourceUrl'])
        profiles.append(f'''<div class="build-profile">{detail}
          {skill_order(record['skillOrder'])}
          <div class="build-category">
            <div class="build-category-header">
              <h4>Item Build</h4>
              <a class="source-link" href="{source_url}" aria-label="{MATCHUP_SOURCES[source]} 原攻略" {guide_label}><span class="source-link-label" {i18n('原攻略', 'Full guide')}>原攻略</span></a>
            </div>
            {build_groups(record['items'], 'Items', first_row=('Starting Item', 'Boots'))}
          </div>
          <div class="build-category">
            <h4>Spells &amp; Runes</h4>
            {build_groups(record['spells'], 'Summoner Spells')}
            {build_groups(record['runes'], 'Runes', first_row=rune_row, first_row_class='build-rune-row')}
          </div>
        </div>''')
    missing = i18n('此分路暂无推荐配置。', 'No build listed for this role.')
    body = '\n'.join(profiles) or f'<p class="build-missing build-profile" {missing}>此位置未列出配置推薦。</p>'
    return f'''<section class="build-source" data-build-source="{source}">
        <h3 class="build-source-heading" {i18n(source.title() + ' 推荐', source.title() + ' build')}>{label}</h3>
        {body}
      </section>'''


def rated_source(prefix, source, url, ratings, guide_role=None):
    name = MATCHUP_SOURCES[source]
    label = f'<span>Wild Rift </span>{name.removeprefix("Wild Rift ")}'
    if url:
        attributes = ''
        if guide_role:
            attributes = f' data-guide-role="{guide_role}" aria-label="{name} · {ROLES[guide_role]}"'
            cn, en = ROLE_NAMES[guide_role]
            attributes += ' ' + i18n(f'{name} · {cn}', f'{name} · {en}', 'aria-label')
        link = (f'<a class="source-link"{attributes} href="{escape(url)}">'
                f'<span class="source-link-label">{label}</span></a>')
    else:
        link = f'<span class="source-label">{label}</span>'

    badges = []
    for key in ([guide_role] if guide_role else ratings):
        role, form = key if isinstance(key, tuple) else (key, '')
        if not guide_role and not form and any(isinstance(k, tuple) and k[0] == role for k in ratings):
            continue
        tier = ratings[key].get(source, '未評級')
        form_label = f'<span>{escape(form)}</span> ' if form else ''
        form_attr = f' data-form="{escape(form)}"' if form else ''
        icon = role_symbol(prefix, role) if len(ratings) > 1 else ''
        cn, en = ROLE_NAMES[role]
        tooltip = i18n(f'{name} · {cn}评级', f'{name} · {en} tier', 'title')
        grade = i18n('未评级', 'Unrated') if tier == '未評級' else ''
        badges.append(
            f'<span class="source-tier" data-tier-role="{role}"{form_attr} data-tier="{TIER_CLASSES[tier]}" '
            f'title="{name} · {ROLES[role]}評級" {tooltip}>{icon}{form_label}<strong {grade}>{tier}</strong></span>'
        )
    return (f'<span class="detail-source" data-tier-source="{source}">{link}'
            f'<span class="source-grades">{"".join(badges)}</span></span>')


def guide_traits(record):
    panels = []
    for key, title, hans, en in (('strengths', '優勢', '优势', 'Strengths'),
                                 ('weaknesses', '弱點', '弱点', 'Weaknesses')):
        summary = record[key]
        panels.append(f'''<div class="guide-trait" data-trait="{key}">
          <h3 {i18n(hans, en)}>{title}</h3>
          <p {i18n(summary['zh-Hans'], summary['en'])}>{escape(summary['zh-Hant'])}</p>
        </div>''')
    url = escape(record['sourceUrl']) + '#strengths-weaknesses'
    return f'''<div class="guide-traits">
        {"".join(panels)}
        <a class="source-link trait-source" href="{url}">
          <span class="source-link-label" {i18n('Wild Rift Guides 原文', 'Wild Rift Guides')}>Wild Rift Guides 原文</span>
        </a>
      </div>'''


def champion_page(champion, champions, tiers):
    prefix = '../../'
    slug = champion['slug']
    positions = champion['positions']
    options = dict.fromkeys(position['role'] or 'unknown' for position in positions)
    ratings = {role: tiers.get((slug, role), {}) for role in options if role in ROLES}
    for role in options:
        for form in KAYN_FORMS.values():
            if (slug, role, form) in tiers:
                ratings[role, form] = {**ratings.get(role, {}), **tiers[slug, role, form]}
    guide_urls = {position['role']: url for position in positions
                  for source, url in position.get('guideLinks', ()) if source == 'guides'}
    for position in positions:
        for record in position.get('builds', {}).get('guides', ()):
            guide_urls.setdefault(position['role'], record['sourceUrl'])
    # Fire has one champion guide. Each Guides link goes to a specific role.
    source_links = [rated_source(prefix, 'fire', champion['sourceUrl'], ratings)]
    source_links.extend(rated_source(prefix, 'guides', guide_urls.get(role), ratings, role)
                        for role in options if role in ROLES)
    sources_html = '\n            '.join(source_links)
    position_nav = ''
    if len(options) > 1:
        filters = role_filter_controls(prefix, options, 'position-button', 'data-position-filter')
        position_nav = f'''<div class="position-nav" role="group" aria-label="英雄位置篩選" {i18n('英雄分路筛选', 'Filter champion roles', 'aria-label')} hidden data-position-nav>
      {filters}
    </div>'''
    rows = []
    for position in positions:
        position_parts = []
        if all(kind in position for kind in KINDS):
            panels = '\n'.join(matchup_panel(position, kind, champions, prefix) for kind in KINDS)
            position_parts.append(f'<div class="matchup-panels">{panels}</div>')
        if traits := position.get('traits'):
            position_parts.append(guide_traits(traits))
        if recommendations := position.get('builds'):
            panels = '\n'.join(build_source_panel(source, recommendations.get(source, ()))
                               for source in BUILD_SOURCES)
            position_parts.append(f'<div class="build-compare">{panels}</div>')
        position_content = '\n      '.join(position_parts)
        role = position['role']
        heading = role_symbol(prefix, role, position['label'])
        rows.append(f'''<section class="matchup-position" data-position="{position['role'] or 'unknown'}">
      <h2 class="position-heading">{heading}</h2>
      {position_content}
    </section>''')
    portrait = avatar(prefix, slug, classes='detail-portrait', lazy=False)
    content = f'''<main id="main" class="shell detail-page" data-champion-page>
    <div class="detail-hero">
      <img class="detail-banner" src="{prefix}assets/banners/{slug}.webp" alt="" width="1280" height="720" fetchpriority="high" decoding="async">
      <div class="detail-profile">
        {portrait}
        <div class="detail-intro">
          <h1 class="detail-title">{champion_names(champion, 'detail-name', 'detail-subtitle')}</h1>
          <div class="detail-sources" role="group" aria-label="原攻略與評級" {i18n('原攻略与评级', 'Guides and tiers', 'aria-label')}>
            {sources_html}
          </div>
        </div>
      </div>
    </div>
{position_nav}
    {''.join(rows)}
  </main>'''
    return shell((f'{champion["zh"]} {champion["name"]}', f'{champion["zhHans"]} {champion["name"]}', champion['name']),
                 ('優勢、弱點、對戰、推薦隊友、裝備、召喚師技能與符文。', '优势、弱点、对战、推荐队友、装备、召唤师技能与符文。',
                  'Strengths, weaknesses, matchups, synergies, items, summoner spells and runes.'), prefix, content)


def check_data(champions, rank_data, image_sources, patch):
    slugs = set(champions)
    if rank_data['patch'] != patch:
        raise ValueError('Tier list patch does not match the champion data')
    for folder, sources in image_sources.items():
        saved = {path.stem for path in (OUTPUT / 'assets' / folder).glob('*.webp')}
        if slugs != set(sources) or slugs != saved:
            raise ValueError(f'{folder} do not cover the champion data')
    if any(not (OUTPUT / 'assets' / 'roles' / f'{role}.png').is_file() for role in ROLES):
        raise ValueError('Missing role icon assets')
    tier_roles = {(entry['id'], entry['role'].lower()) for entry in rank_data['entries'] + rank_data['unrated']}
    guide_roles = {(champion['slug'], role) for champion in champions.values() for role in champion['roles']}
    if tier_roles != guide_roles:
        raise ValueError('Tier entries and guide roles disagree')
    for champion in champions.values():
        for position in champion['positions']:
            for kind in KINDS:
                for entry in position[kind]:
                    if entry['slug'] not in slugs:
                        raise ValueError(f'Missing matchup target: {entry["slug"]}')


def merge_guides(champions, guides, traits):
    # Kayn's two forms share a guide URL but have different strengths and weaknesses.
    by_guide = {(row['sourceUrl'], row.get('form')): row for row in traits}
    if len(by_guide) != len(traits):
        raise ValueError('Duplicate Wild Rift Guides traits')
    seen_guides = set()
    for guide in guides:
        slug, role = guide['slug'], guide['role']
        source_url = guide['sourceUrl']
        url = urlsplit(source_url)
        if guide.get('community') or url.path.startswith('/community-guides/'):
            continue
        form = guide.get('form')
        guide_key = (source_url, form)
        if (slug not in champions or role not in ROLES or guide_key in seen_guides
                or url.scheme != 'https' or url.netloc != 'www.wildriftguides.com'
                or not url.path.startswith('/champion/') or url.query or url.fragment):
            raise ValueError(f'Invalid Wild Rift Guides position: {slug}/{role}')
        if form is not None and ((slug, role) != ('kayn', 'jungle') or form not in KAYN_FORMS):
            raise ValueError(f'Invalid Wild Rift Guides form: {slug}/{role}/{form}')
        seen_guides.add(guide_key)
        positions = champions[slug]['positions']
        name = ROLES[role]
        labels = (name, f'{name}（僅反查）', f'{name}（Fire 僅反查）', f'{name}（形態未標）')
        if form:
            name = f'{name}（{KAYN_FORMS[form]}）'
            labels = (name,)
        position = next((item for item in positions if item['role'] == role and item['label'] in labels), None)
        if position is None:
            position = {'role': role, 'label': name, **{kind: [] for kind in KINDS}}
            positions.append(position)
        position['label'] = position['label'].replace('（僅反查）', '（Fire 僅反查）')
        position.setdefault('guideLinks', []).append(('guides', source_url))
        record = by_guide.pop(guide_key, None)
        if not record or (record['slug'], record['role']) != (slug, role) or 'traits' in position:
            raise ValueError(f'Check Wild Rift Guides traits for {slug}/{role}/{form}')
        position['traits'] = record

        for kind in KINDS:
            entries = position[kind]
            existing = {(entry['slug'], entry['role'], entry['label']): entry for entry in entries}
            for target in guide[kind]:
                target_slug, link_role = target['slug'], target.get('linkedRole')
                if target_slug not in champions or (link_role is not None and link_role not in ROLES):
                    raise ValueError(f'Invalid Wild Rift Guides target: {target_slug}/{link_role}')
                # Guides chooses a target link for navigation. Its matchup entry specifies only the champion.
                link_key = (target_slug, link_role, ROLES.get(link_role))
                unknown_key = (target_slug, None, None)
                entry = existing.get(link_key) or existing.get(unknown_key)
                if entry is not None:
                    sources = entry.setdefault('sources', ['fire'])
                    if 'guides' not in sources:
                        sources.append('guides')
                else:
                    entry = {'slug': target_slug, 'role': None, 'label': None, 'linkRole': link_role, 'sources': ['guides']}
                    existing[unknown_key] = entry
                    entries.append(entry)
    if by_guide:
        raise ValueError(f'Unmatched Wild Rift Guides traits: {list(by_guide)}')


def merge_builds(champions, source, snapshot):
    _, host = BUILD_SOURCES[source]
    for slug, roles in snapshot['champions'].items():
        positions = champions[slug]['positions']
        for role, recommendations in roles.items():
            for record in recommendations:
                source_url = urlsplit(record['sourceUrl'])
                if record.get('community') or source_url.path.startswith('/community-guides/'):
                    continue
                form = record.get('form')
                if (source_url.scheme != 'https' or source_url.netloc != host
                        or (form and ((slug, role) != ('kayn', 'jungle') or form not in KAYN_FORMS))):
                    raise ValueError(f'Invalid {source} build for {slug}/{role}')
                for category in ('items', 'spells', 'runes'):
                    recommended = {(item['name'], item.get('image')) for item in record[category]
                                   if item.get('group') not in SITUATIONAL_CLASSES}
                    for entry in record[category]:
                        if entry.get('group') in SITUATIONAL_CLASSES:
                            old = entry.get('replaces'), entry.get('replacesImage')
                            if entry.get('buildEarly'):
                                valid = source == 'guides' and category == 'items' and not any(old)
                            else:
                                valid = all(old) and (source != 'guides' or old in recommended)
                            if not valid or not entry.get('condition') or not entry.get('image'):
                                raise ValueError(f'Incomplete {source} swap for {slug}/{role}: {entry}')
                        images = (urlsplit(entry[key]) for key in ('image', 'replacesImage') if entry.get(key))
                        if not entry['name'] or any(url.scheme != 'https' or not url.hostname for url in images):
                            raise ValueError(f'Invalid {source} {category} for {slug}/{role}')

                label = ROLES[role]
                if form:
                    label = f'{label}（{KAYN_FORMS[form]}）'
                    labels = (label,)
                else:
                    labels = (label, f'{label}（形態未標）', f'{label}（Fire 僅反查）', f'{label}（僅反查）')
                position = next((item for item in positions if item['role'] == role and item['label'] in labels), None)
                if position is None:
                    position = {'role': role, 'label': label}
                    positions.append(position)
                position.setdefault('builds', {}).setdefault(source, []).append(record)


def position_form(position):
    return next((form for form in KAYN_FORMS.values()
                 if position['label'].endswith(f'（{form}）')), '')


def counter_notes(claims):
    hero_pairs = {(winner[0], loser[0]) for winner, loser in claims}
    role_pairs = {(winner[:2], loser[:2]) for winner, loser in claims}
    matching_pairs = {(winner[0], loser[0]) for winner, loser in claims if (loser, winner) in claims}
    notes = {}
    for (winner, loser), sources in claims.items():
        opposite = claims.get((loser, winner))
        if opposite:
            if 'fire' in sources & opposite:
                notes[winner, loser] = ('fire', 'Fire 判定互相剋制')
            elif (sources | opposite) == {'fire', 'guides'}:
                notes[winner, loser] = ('sources', 'Fire 與 Guides 判定相反')
        elif (loser[0], winner[0]) in hero_pairs and (winner[0], loser[0]) not in matching_pairs:
            text = '形態不同' if (loser[:2], winner[:2]) in role_pairs else '位置不同'
            notes[winner, loser] = ('scope', text)
    return notes


def reverse_counters(champions):
    positions = {}
    # Collect source records before adding any inferred cards.
    originals = []
    claims = defaultdict(set)
    for slug, champion in champions.items():
        for position in champion['positions']:
            role, form = position['role'], position_form(position)
            positions[slug, role, form] = position
            for kind, inverse in COUNTER_INVERSES.items():
                for entry in position.get(kind, ()):
                    for source in entry.get('sources', ('fire',)):
                        origin = (slug, role, form)
                        if source == 'fire':
                            target = (entry['slug'], entry['role'], (entry['label'] or '').partition('／')[2])
                        else:
                            target = (entry['slug'], entry.get('linkRole', entry['role']), '')
                        direction = (origin, target) if kind == 'counters' else (target, origin)
                        claims[direction].add(source)
                        originals.append((origin, target, inverse, entry, source, direction))

    notes = counter_notes(claims)
    for (slug, role, form), key, inverse, entry, source, direction in originals:
        target, target_role, target_form = key
        if key not in positions:
            label = ROLES.get(target_role, '未標位置')
            if target_form:
                label += f'（{target_form}）'
            position = {'role': target_role, 'label': label}
            champions[target]['positions'].append(position)
            positions[key] = position

        position = positions[key]
        for kind in KINDS:
            position.setdefault(kind, [])
        cards = position[inverse]
        if source == 'fire':
            label = ROLES.get(role)
            if form:
                label += f'／{form}'
            reverse = {'slug': slug, 'role': role, 'label': label}
            matches = [card for card in cards
                       if (card['slug'], card['role'], card['label']) == (slug, role, label)]
        else:
            # A Guides role in the link controls navigation without labeling the opponent.
            reverse = {'slug': slug, 'role': None, 'label': None, 'linkRole': role}
            if form:
                reverse['opponentForm'] = form
            matches = [card for card in cards if card['slug'] == slug
                       and card.get('linkRole', card['role']) == role
                       and card.get('opponentForm', (card['label'] or '').partition('／')[2]) == form]

        card = next((match for match in matches if source in match.get('sources', ('fire',))), None)
        if card is None:
            card = matches[0] if matches else {**reverse, 'sources': []}
            if not matches:
                cards.append(card)
            card.setdefault('sources', ['fire']).append(source)
            card.setdefault('reverseSources', []).append(source)
        if note := notes.get(direction):
            entry.setdefault('counterNotes', set()).add(note)
            card.setdefault('counterNotes', set()).add(note)


def main():
    data, ranks = load('matchups'), load('tiers')
    guides = load('guides-matchups')
    guide_ranks = load('guides-tiers')
    image_sources = {'avatars': load('avatar-sources'), 'banners': load('banner-sources')}
    champions = {entry['slug']: entry for entry in data['champions']}
    if len(champions) != len(data['champions']):
        raise ValueError('Duplicate hero slug')
    simplified = load('champion-names-zh-Hans')
    if simplified.keys() != champions.keys() or not all(simplified.values()):
        raise ValueError('Expected a Simplified Chinese name for every champion')
    for slug, hero in champions.items():
        hero['zhHans'] = simplified[slug]
    check_data(champions, ranks, image_sources, data['patch'])
    tiers = defaultdict(dict)
    for rank in ranks['entries']:
        key = (rank['id'], rank['role'].lower())
        if rank.get('form'): key += (rank['form'],)
        tiers[key]['fire'] = rank['tier']
    for slug, roles in guide_ranks['champions'].items():
        for role, tier in roles.items():
            tiers[slug, role]['guides'] = tier
    merge_guides(champions, guides['guides'], load('guides-traits')['guides'])
    for source in BUILD_SOURCES:
        merge_builds(champions, source, load(f'{source}-builds'))
    reverse_counters(champions)
    (OUTPUT / '.nojekyll').touch()
    (OUTPUT / 'index.html').write_text(tier_page(champions, ranks), encoding='utf-8')
    (OUTPUT / 'draft').mkdir(exist_ok=True)
    (OUTPUT / 'draft' / 'index.html').write_text(draft_page(champions, tiers), encoding='utf-8')
    for slug, record in champions.items():
        directory = OUTPUT / 'champions' / slug
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'index.html').write_text(champion_page(record, champions, tiers), encoding='utf-8')
    print(f'Built the tier list, draft and {len(champions)} champion pages in docs/')


if __name__ == '__main__':
    main()
