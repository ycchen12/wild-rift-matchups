"""Verify rendered languages, build cards, tier rows and patch labels against local snapshots."""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

from lxml import html

from verify_site import (FORMS, ROOT, displayed_form, read_champion_link,
                         read_snapshot, require_same)

DRAFT_ROLES = {'baron': '上路', 'jungle': '打野', 'mid': '中路', 'duo': '雙人路', 'support': '輔助'}
LANGUAGES = [('zh-Hant', '正體中文', True), ('zh-Hans', '简体中文', False), ('en', 'English', False)]
HAN = re.compile(r'[\u3400-\u9fff]')


def check(label, expected, actual):
    if expected != actual:
        raise ValueError(f'{label}: expected {expected!r}, found {actual!r}')


def verify_languages(page, label):
    check(f'{label} default language', 'zh-Hant', page.get('lang'))
    selectors = page.xpath('//*[@id="language-select"]')
    check(f'{label} language selector', ['select'], [el.tag for el in selectors])
    picker = selectors[0]
    check(f'{label} language options', LANGUAGES,
          [(o.get('value'), o.text_content().strip(), 'selected' in o.attrib) for o in picker.iter('option')])
    check(f'{label} language selector before theme button in header', [picker.getparent().getnext()],
          page.find('.//header').find_class('theme-toggle'))
    check(f'{label} language script', 1, len(page.xpath('//script[contains(@src,"assets/language.js")]')))

    # language.js updates a single direct text node, retaining icons and nested controls.
    for el in page.iter():
        if el.tag in ('script', 'style', 'noscript'):
            continue
        texts = [s.strip() for s in [el.text, *(child.tail for child in el)] if s and s.strip()]
        for key in ('text', 'title', 'aria-label', 'placeholder', 'alt', 'content'):
            hans, en = el.get('data-hans-' + key), el.get('data-en-' + key)
            original = ' '.join(texts) if key == 'text' else el.get(key)
            if hans is None and en is None:
                if not HAN.search(original or ''):
                    continue
                # Language choices stay in their own scripts. JS updates the dynamic labels.
                if key == 'text' and (el.getparent() is picker or
                                      el.get('id') in ('draft-hint', 'my-role-label', 'result-title')):
                    continue
                if key == 'aria-label' and 'theme-toggle' in el.classes:
                    continue
            where = f'{label} line {el.sourceline} {key}'
            if key == 'text':
                check(f'{where} translatable text node count', 1, len(texts))
            if not original or not (hans or '').strip() or en is None or HAN.search(en):
                raise ValueError(f'{where}: missing or invalid translation for {original!r}')
            # The panel heading already includes the English category name.
            if not en.strip() and (key != 'text' or 'panel-kicker' not in el.classes):
                raise ValueError(f'{where}: empty English translation for {original!r}')


def verify_names(container, kind, names):
    zh, simplified, english = names
    primary, = container.find_class(kind + '-name')
    secondary, = container.find_class('detail-subtitle' if kind == 'detail' else kind + '-en')
    check(f'{english} {kind} primary name', (zh, simplified, english),
          (primary.text, primary.get('data-hans-text'), primary.get('data-en-text')))
    check(f'{english} {kind} secondary name', (True, english, 'en'),
          (primary.getnext() is secondary, secondary.text, secondary.get('lang')))


def verify_home(page, tiers, versions):
    expected = defaultdict(list)
    for entry in tiers['entries'] + tiers['unrated']:
        expected[entry.get('tier', '未評級')].append((entry['id'], entry['role'].lower()))
    for row in page.find_class('tier-row'):
        label = row.findtext('h2/span')
        cards = []
        for card in row.find_class('tier-card'):
            link = read_champion_link(card.find('a').get('href'), '')
            check(f'{link.champion} role filter', link.role, card.get('data-role'))
            cards.append((link.champion, link.role))
        check(f'Tier {label}', expected.pop(label, None), cards)
    check('Missing tier rows', [], list(expected))

    # A single badge can cover multiple sections when they share a patch.
    actual = Counter()
    for row in page.xpath('//dl[@class="catalog-versions"]/div'):
        for badge in row.xpath('dd/span'):
            for section in badge.text.strip().split('、'):
                actual[row.findtext('dt'), section, badge.findtext('strong')] += 1
    require_same('Patch labels', Counter(versions), actual)


def verify_draft_links(page):
    menus = [nav for nav in page.find_class('draft-feature') if nav.tag == 'nav']
    check('Draft navigation count', 1, len(menus))
    expected = Counter((role, f'draft/index.html?role={role}', name) for role, name in DRAFT_ROLES.items())
    expected[None, 'draft/index.html', ''] = 1
    actual = Counter()
    for link in menus[0].iter('a'):
        role = link.get('data-draft-role')
        actual[role, link.get('href'), link.text_content().strip() if role else ''] += 1
    require_same('Draft navigation links', expected, actual)


def verify_draft_role(page):
    check('Draft role selector count', 1, len(page.xpath('//*[@id="my-role"]')))
    allies = page.xpath('//*[@id="allies"]')
    check('Draft ally lineup count', 1, len(allies))
    slots = allies[0].find_class('self-slot')
    check('Draft self slot count', 1, len(slots))
    selectors = slots[0].xpath('.//select[@id="my-role"]')
    check('Draft role selector in self slot', 1, len(selectors))
    expected = Counter((role, name, False) for role, name in DRAFT_ROLES.items())
    expected['', '我的位置', True] = 1
    actual = Counter((o.get('value'), o.text_content().strip(), 'disabled' in o.attrib)
                     for o in selectors[0].iter('option'))
    require_same('Draft role options', expected, actual)


def verify_start_roles(page):
    expected = Counter((role, name, (f'../assets/roles/{role}.png',)) for role, name in DRAFT_ROLES.items())
    for tag, key in [('section', 'start-roles'), ('dialog', 'role-prompt')]:
        groups = page.xpath('//*[@id=$key]', key=key)
        check(f'Draft #{key}', [tag], [g.tag for g in groups])
        actual = Counter()
        for button in groups[0].xpath('.//*[@data-start-role]'):
            check(f'#{key} button', ('button', 'button'), (button.tag, button.get('type')))
            icons = tuple(img.get('src') for img in button.iter('img'))
            actual[button.get('data-start-role'), button.text_content().strip(), icons] += 1
        require_same(f'Draft #{key} roles', expected, actual)


def verify_source_tiers(page, slug, fire, guides, links):
    classes = {'S+': 's-plus', 'S': 's', 'A': 'a', 'B': 'b', 'C': 'c', '未評級': 'unrated'}
    # Fire shares one guide across roles. Guides may have no link for a role.
    roles = set(page.xpath('//section/@data-position')) - {'unknown'}
    check(f'{slug} missing tier roles', set(), (set(fire) | set(guides)) - roles)
    check(f'{slug} tiers outside header', [],
          page.xpath('//section[@data-position]//*[@data-tier-source or @data-tier]'))
    header, = page.find_class('detail-sources')
    actual = Counter((a.get('data-guide-role'), a.get('href')) for a in header.xpath('.//a'))
    require_same(f'{slug} guide links', Counter(links), actual)
    urls = dict(links)
    expected = {('guides', role): Counter([role]) for role in roles}
    expected['fire', None] = Counter(roles)
    for group in header.find_class('detail-source'):
        source = group.get('data-tier-source')
        badges = group.find_class('source-tier')
        if source == 'guides':
            check(f'{slug} Guides badge count', 1, len(badges))
        role = badges[0].get('data-tier-role') if source == 'guides' else None
        label = f'{slug}/{source}/{role or "all"}'
        check(f'{label} tier roles', expected.pop((source, role), None),
              Counter(b.get('data-tier-role') for b in badges))
        name = f'Wild Rift {source.title()}'
        anchors = group.xpath('.//a')
        check(f'{label} link', [(role, urls[role])] if role in urls else [],
              [(a.get('data-guide-role'), a.get('href')) for a in anchors])
        captions = anchors[0].find_class('source-link-label') if anchors else group.find_class('source-label')
        check(f'{label} label', [name], [' '.join(e.text_content().split()) for e in captions])
        for badge in badges:
            lane = badge.get('data-tier-role')
            rank = (fire if source == 'fire' else guides).get(lane, '未評級')
            check(f'{slug}/{source}/{lane} tier', (classes[rank], rank),
                  (badge.get('data-tier'), badge.findtext('strong')))
            for icon in badge.find_class('role-icon'):
                check(f'{label} role icon', f'../../assets/roles/{lane}.png', icon.get('src'))
    check(f'{slug} missing sources', [], list(expected))


def verify_option(label, entry, option):
    name, condition = entry['name'], entry.get('condition')
    if 'replacesImage' in entry:
        icons = [(entry['replaces'], entry['replacesImage']), (name, entry['image'])]
        text = f'→{condition}'
    elif entry.get('buildEarly'):
        # Guides "Build early" cards have a condition but no outgoing purchase.
        icons = [(name, entry['image'])]
        text = condition + ' · Build early'
    else:
        # Situational spells have a single icon and a combined tooltip.
        if entry.get('replaces'):
            name = f"{entry['replaces']} → {name}"
        if condition:
            name += f' · {condition}'
        icons = [(name, entry['image'])] if entry.get('image') else []
        text = '' if icons else name
    if option.xpath('self::*[@hidden] | .//*[@hidden]'):
        raise ValueError(f'{label}: hidden option content')
    check(f'{label} text', text, ''.join(part.strip() for part in option.itertext()))
    images = option.xpath('.//img')
    check(f'{label} icons', icons, [(i.get('alt'), i.get('src')) for i in images])
    fallback = None if text else option.get('title')
    check(f'{label} tooltips', [name for name, _ in icons],
          [i.get('title', fallback) for i in images])


def verify_skill_order(label, skills, profile):
    check(f'{label} skill slots', [1, 2, 3], sorted(skill['slot'] for skill in skills))
    sections = profile.find_class('skill-order')
    check(f'{label} Skill Order count', 1, len(sections))
    section = sections[0]
    check(f'{label} skill heading', 'Skill Order', section.findtext('h4'))
    check(f'{label} skill list', ['技能點滿優先順序'], [ol.get('aria-label') for ol in section.findall('ol')])
    if section.xpath('self::*[@hidden] | .//*[@hidden]'):
        raise ValueError(f'{label}: hidden skill order')
    entries = section.xpath('ol/li')
    check(f'{label} skill count', len(skills), len(entries))
    for priority, (skill, entry) in enumerate(zip(skills, entries), 1):
        key = f'{label} Skill Order #{priority}'
        check(f'{key} slot', [str(skill['slot'])], [e.text_content() for e in entry.find_class('skill-slot')])
        check(f'{key} icon', [(skill['name'], skill['image'])],
              [(img.get('alt'), img.get('src')) for img in entry.xpath('.//img')])
        check(f'{key} tooltip', skill['name'], entry.get('title'))


def verify_profile(label, record, profile):
    check(f'{label} form', record.get('title'), profile.findtext('p'))
    check(f'{label} guide', [record['sourceUrl']], profile.xpath('.//a/@href'))
    check(f'{label} sections', ['Skill Order', 'Item Build', 'Spells & Runes'], profile.xpath('.//h4/text()'))
    verify_skill_order(label, record['skillOrder'], profile)
    expected = defaultdict(list)
    for category, default in [('items', 'Items'), ('spells', 'Summoner Spells'), ('runes', 'Runes')]:
        heading = 'Item Build' if category == 'items' else 'Spells & Runes'
        for entry in record[category]:
            expected[heading, entry.get('group') or default].append(entry)

    for category in profile.find_class('build-category'):
        heading = category.findtext('.//h4')
        for group in category.find_class('build-group'):
            title = group.findtext('h5')
            key = (heading, title)
            if key not in expected:
                raise ValueError(f'{label}: unexpected or duplicate group {key}')
            entries = expected.pop(key)
            options = group.xpath('./ul/li')
            check(f'{label} {title} count', len(entries), len(options))
            for index, (entry, option) in enumerate(zip(entries, options), 1):
                verify_option(f'{label} {title} #{index}', entry, option)
    check(f'{label} missing groups', [], list(expected))


def verify_champion(page, slug, builds, fire, guides):
    expected = {}
    for source, snapshot in builds.items():
        for role, records in snapshot['champions'][slug].items():
            for record in records:
                form = FORMS[record['form']] if 'form' in record else ''
                key = source, role, form
                if key in expected:
                    raise ValueError(f'{slug}: duplicate snapshot build {key}')
                expected[key] = record

    count = len(expected)
    links = {(role if source == 'guides' else None, record['sourceUrl'])
             for (source, role, _), record in expected.items()}
    verify_source_tiers(page, slug, fire, guides, links)
    for position in page.xpath('//section[@data-position]'):
        role = position.get('data-position')
        form = displayed_form(position.find('h2').text_content())
        for panel in position.xpath('.//section[@data-build-source]'):
            source = panel.get('data-build-source')
            label = f'{source}/{slug}/{role}/{form}'.rstrip('/')
            check(f'{label} heading', f'{source.title()} 推薦', panel.findtext('h3'))
            for profile in panel.xpath('./div[@class="build-profile"]'):
                record = expected.pop((source, role, form), None)
                if record is None:
                    raise ValueError(f'{label}: unexpected or duplicate profile')
                verify_profile(label, record, profile)
    check(f'{slug} missing profiles', [], list(expected))
    return count


def verify(output):
    tiers = read_snapshot('tiers')
    guides = read_snapshot('guides-tiers')
    fire = defaultdict(dict)
    for entry in tiers['entries'] + tiers['unrated']:
        fire[entry['id']][entry['role'].lower()] = entry.get('tier', '未評級')
    matchups = read_snapshot('matchups')
    builds = {source: read_snapshot(f'{source}-builds') for source in ('fire', 'guides')}
    versions = [('Fire', '評級', tiers['patch']), ('Fire', '對戰', matchups['patch']),
                ('Guides', '評級', guides['patch']),
                ('Guides', '對戰', read_snapshot('guides-matchups')['patch'])]
    for source, snapshot in builds.items():
        patches = {record.get('patch', snapshot['patch']) or '版本未標'
                   for roles in snapshot['champions'].values()
                   for records in roles.values() for record in records}
        versions.append((source.title(), '出裝', '、'.join(sorted(patches))))

    simplified = read_snapshot('champion-names-zh-Hans')
    names = {c['slug']: (c['zh'], simplified[c['slug']], c['name']) for c in matchups['champions']}
    home = html.fromstring((output / 'index.html').read_text(encoding='utf-8'))
    verify_languages(home, 'home')
    verify_home(home, tiers, versions)
    for card in home.find_class('champion-card'):
        verify_names(card, 'card', names[read_champion_link(card.get('href'), '').champion])
    verify_draft_links(home)
    draft = html.fromstring((output / 'draft/index.html').read_text(encoding='utf-8'))
    verify_languages(draft, 'draft')
    verify_draft_role(draft)
    verify_start_roles(draft)
    profiles = 0
    for champion in matchups['champions']:
        slug = champion['slug']
        path = output / 'champions' / slug / 'index.html'
        page = html.fromstring(path.read_text(encoding='utf-8'))
        verify_languages(page, slug)
        verify_names(page, 'detail', names[slug])
        for card in page.find_class('matchup-card'):
            verify_names(card, 'match', names[read_champion_link(card.get('href'), '../../').champion])
        profiles += verify_champion(page, slug, builds, fire[slug], guides['champions'].get(slug, {}))
    print(f'Verified three languages, tier rows, source tiers, patch labels and {profiles} rendered builds.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs')
    try:
        verify(parser.parse_args().output)
    except (AttributeError, KeyError, OSError, ValueError) as error:
        raise SystemExit(f'Rendered site verification failed: {error}')
