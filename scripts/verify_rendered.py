"""Verify the shipped build cards, tier rows and patch labels against local snapshots."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from lxml import html

from verify_site import (FORMS, ROOT, displayed_form, read_champion_link,
                         read_snapshot, require_same)


def check(label, expected, actual):
    if expected != actual:
        raise ValueError(f'{label}: expected {expected!r}, found {actual!r}')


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


def verify_position_tiers(page, slug, fire, guides):
    classes = {'S+': 's-plus', 'S': 's', 'A': 'a', 'B': 'b', 'C': 'c', '未評級': 'unrated'}
    missing = set(fire) | set(guides)
    for position in page.xpath('//section[@data-position]'):
        role = position.get('data-position')
        missing.discard(role)
        expected = []
        if role != 'unknown':
            for source, rankings in [('fire', fire), ('guides', guides)]:
                rank = rankings.get(role, '未評級')
                expected.append((source, classes[rank], source.title(), rank))
        badges = position.xpath('./h2//*[@data-tier-source]')
        actual = [(b.get('data-tier-source'), b.get('data-tier'), (b.text or '').strip(),
                   b.findtext('strong')) for b in badges]
        check(f'{slug}/{role} tiers', expected, actual)
    check(f'{slug} missing tier roles', set(), missing)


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


def verify_profile(label, record, profile):
    check(f'{label} form', record.get('title'), profile.findtext('p'))
    check(f'{label} guide', [record['sourceUrl']], profile.xpath('.//a/@href'))
    check(f'{label} sections', ['Item Build', 'Spells & Runes'], profile.xpath('.//h4/text()'))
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


def verify_champion(page, slug, builds):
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
    actual = Counter((a.get('data-guide-role'), a.get('href'))
                     for a in page.xpath('//div[@class="detail-sources"]/a'))
    require_same(f'{slug} guide links', Counter(links), actual)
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

    verify_home(html.fromstring((output / 'index.html').read_text(encoding='utf-8')), tiers, versions)
    profiles = 0
    for champion in matchups['champions']:
        slug = champion['slug']
        path = output / 'champions' / slug / 'index.html'
        page = html.fromstring(path.read_text(encoding='utf-8'))
        verify_position_tiers(page, slug, fire[slug], guides['champions'].get(slug, {}))
        profiles += verify_champion(page, slug, builds)
    print(f'Verified tier rows, position tiers, patch labels and {profiles} rendered builds.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs')
    try:
        verify(parser.parse_args().output)
    except (AttributeError, KeyError, OSError, ValueError) as error:
        raise SystemExit(f'Rendered site verification failed: {error}')
