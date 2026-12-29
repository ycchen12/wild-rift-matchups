"""Compare the Fire snapshots with the public, role-specific guide panels."""

from collections import defaultdict
from urllib.parse import urljoin

from lxml import etree, html


ORIGIN = 'https://www.wildriftfire.com'
LANES = {'solo': 'baron', 'jungle': 'jungle', 'mid': 'mid', 'duo': 'duo', 'support': 'support'}
LABELS = {'baron': '上路', 'jungle': '打野', 'mid': '中路', 'duo': '雙人路', 'support': '輔助'}


def lane(src):
    return LANES[src.rsplit('/white-', 1)[-1].removesuffix('.png')]


def icons(section):
    # Fire includes old enchant icons in the HTML but hides their holders in its stylesheet.
    for holder in section.xpath('.//div[@class="ico-holder"]'):
        if holder.xpath('./div[contains(concat(" ", @class, " "), " enchant ")]'):
            continue
        image, = holder.xpath('.//img/@src')
        name, = holder.xpath('./div[@class="name"]')
        yield {'name': name.text_content().strip(), 'image': urljoin(ORIGIN, image)}


def swap(section, group, condition):
    original, option = icons(section)
    option.update(group=group, condition=condition.strip(), replaces=original['name'])
    if group != 'Situational Spells':
        option['replacesImage'] = original['image']
    return option


def recommendations(blocks):
    result = {'items': [], 'spells': [], 'runes': []}
    for block in blocks:
        if 'wf-champion__data__items' in block.classes:
            for section in block.xpath('.//div[starts-with(@class, "section ")]'):
                heading, = section.xpath('./span[@class="heading"]')
                result['items'].extend(dict(icon, group=heading.text.strip()) for icon in icons(section))
        elif 'wf-champion__data__spells' in block.classes:
            for category in ('spells', 'runes'):
                section, = block.xpath(f'.//div[@class="section {category}"]')
                result[category].extend(icons(section))
            for section in block.xpath('.//div[@class="section situational-spells"]'):
                condition, = section.xpath('./div[@class="heading"]/i/@title')
                result['spells'].append(swap(section, 'Situational Spells', condition))
        else:
            for section in block.xpath('.//div[@class="section situation"]'):
                group = block.find('h2').text_content().split('Situational ')[-1]
                category = {'Items': 'items', 'Runes': 'runes'}[group]
                condition, = section.xpath('./span[@class="situation"]')
                result[category].append(swap(section, f'Situational {group}', condition.text_content()))
    return result


def quick_skill_order(blocks):
    skills, = [block for block in blocks if 'skills-counters-block' in block.classes]
    # The rows identify each slot. Only the Quick Skill Order icons set the priority.
    slots = {}
    for row in skills.xpath('.//ul[@data-row]'):
        src, = row.xpath('./li/img/@src')
        if not src or src in slots:
            raise ValueError('Ambiguous Fire skill icon')
        slots[src] = int(row.get('data-row'))

    # Fire repeats this list on mobile. Reject discrepancies between the copies.
    orders = []
    for quick in skills.find_class('skills-mod__quick__order'):
        order = []
        for icon in quick.iter('img'):
            src = icon.get('src')
            name = icon.get('alt', '').strip()
            if src not in slots or not name:
                raise ValueError(f'Unidentified Fire quick skill: {src}')
            order.append({'slot': slots[src], 'name': name, 'image': urljoin(ORIGIN, src)})
        if sorted(skill['slot'] for skill in order) != [1, 2, 3]:
            raise ValueError('Incomplete or duplicate Fire quick skill slots')
        orders.append(order)
    if not orders or any(order != orders[0] for order in orders):
        raise ValueError('Missing or conflicting Fire Quick Skill Order')
    return orders[0]


def opponents(blocks, panel):
    skills, = [block for block in blocks if 'skills-counters-block' in block.classes]
    group, = skills.xpath(f'.//div[@class="data-mod counters-mod {panel}"]')
    for holder in group.xpath('./div[@class="ico-holder"]'):
        url, = holder.xpath('./a/@href')
        if not url.startswith('/guide/'):
            raise ValueError(f'Unknown Fire matchup link {url}')
        lanes = holder.xpath('.//img[@class="lane"]/@src')
        role = lane(lanes[0]) if lanes else None
        yield url.removeprefix('/guide/'), role, ''


def parse_guide(root, slug):
    # Multi-role guides share a DOM. Match each panel to its selector by ID.
    selector = {e.get('data-guide-id'): lane(e.find('img').get('src'))
                for e in root.xpath('//span[@data-guide-id]')}
    forms = {e.get('data-version'): e.text_content().strip()
             for e in root.xpath('//span[@data-version]')}
    groups = defaultdict(list)
    for block in root.xpath('//div[@data-guide-id]'):
        groups[block.get('data-guide-id')].append(block)
    if not groups or (selector and groups.keys() != selector.keys()):
        raise ValueError('Missing Fire guide or role selector')
    for guide_id, blocks in groups.items():
        items, = [b for b in blocks if 'wf-champion__data__items' in b.classes]
        versions = items.xpath('ancestor::div/@data-version')
        form = forms[versions[0]] if versions else ''
        if selector:
            role = selector[guide_id]
        else:
            lanes = root.xpath('//div[@class="champion__desc"]//img[@class="lane"]/@src')
            role, = {lane(src) for src in lanes}
        yield (slug, role, form), blocks


def compare_positions(champions, graph, check):
    # Opponent links may omit a lane or refer to Kayn without a form.
    def label(key):
        slug, role, form = key
        if not role:
            return '未標位置'
        if form:
            return f'{LABELS[role]}（{form}）'
        if slug == 'kayn':
            return f'{LABELS[role]}（形態未標）'
        if role not in champions[slug]['roles']:
            return f'{LABELS[role]}（僅反查）'
        return LABELS[role]

    for slug, champion in champions.items():
        positions = champion['positions']
        keys = [key for key in graph if key[0] == slug]
        check(f'Fire/{slug}/positions', sorted((p['role'] or '', p['label']) for p in positions),
              sorted((key[1] or '', label(key)) for key in keys))
        for key in keys:
            home = next((p for p in positions if p['label'] == label(key)), None)
            if not home:
                continue
            for category, targets in graph[key].items():
                recorded = [(t['slug'], t['role'] or '', t['label'] or '') for t in home[category]]
                expected = [(other, role or '', LABELS.get(role, '') + (f'／{form}' if form else ''))
                            for other, role, form in targets]
                check(f'Fire/{slug}/{label(key)}/{category}', sorted(recorded), sorted(expected))


def verify(pages, matchups, builds, check, on_error):
    champions = {c['slug']: c for c in matchups['champions']}
    check('Fire/build champions', sorted(builds['champions']), sorted(champions))
    graph = defaultdict(lambda: {'counteredBy': set(), 'counters': set(), 'synergies': set()})
    complete = True
    for slug, champion in champions.items():
        url = champion['sourceUrl']
        prefix = f'Fire/{slug}'
        if url not in pages:
            complete = False
            continue
        try:
            root = html.fromstring(pages[url])
            canonical, = root.xpath('//link[@rel="canonical"]/@href')
            check(f'{prefix}/link', url, canonical)
            check(f'{prefix}/guide slug', f'{ORIGIN}/guide/{slug}', canonical)
            check(f'{prefix}/name', champion['name'], root.find('head/title').text.split(' :: ')[0])
            patches = root.xpath('//span[text()="Patch"]/following-sibling::span[1]/text()')
            check(f'{prefix}/patch', [matchups['patch']], sorted(set(patches)))
            check(f'{prefix}/build patch', [builds['patch']], sorted(set(patches)))
            guides = list(parse_guide(root, slug))
            check(f'{prefix}/roles', champion['roles'], list(dict.fromkeys(key[1] for key, _ in guides)))
            records = [(role, record) for role, choices in builds['champions'].get(slug, {}).items()
                       for record in choices]
            check(f'{prefix}/builds', sorted((role, record.get('title', '')) for role, record in records),
                  sorted((key[1], key[2]) for key, _ in guides))
            for key, blocks in guides:
                _, role, form = key
                path = f'{prefix}/{role}' + (f'/{form}' if form else '')
                home = graph[key]  # Include guides with empty matchup panels.
                for target in opponents(blocks, 'counters'):
                    home['counteredBy'].add(target)
                    graph[target]['counters'].add(key)
                for target in opponents(blocks, 'synergies'):
                    home['synergies'].add(target)
                    graph[target]['synergies'].add(key)
                for position, record in records:
                    if (position, record.get('title', '')) != (role, form):
                        continue
                    check(f'{path}/link', record['sourceUrl'], canonical)
                    check(f'{path}/form', record.get('form', ''), form.lower().replace(' ', '-'))
                    check(f'{path}/skillOrder', record.get('skillOrder'), quick_skill_order(blocks))
                    for category, options in recommendations(blocks).items():
                        check(f'{path}/{category}', record[category], options)
        except (AttributeError, IndexError, KeyError, ValueError, etree.ParserError) as exc:
            complete = False
            on_error(f'{prefix}/guide', f'Cannot parse {url} ({exc})')
    # Missing guides would cause false positives on every linked champion.
    if complete:
        compare_positions(champions, graph, check)


def preview_guide(root, slug):
    """An explicitly unfinished, unranked guide can publish provisional picks.

    Keep it out of the ranked/draft roster; verify all published fields and
    fail once the source completes the guide instead of silently excluding it.
    """
    if not root.xpath('//span[contains(@class,"rank") and normalize-space()="TBD"]'):
        raise ValueError('Preview has a published rank')
    if not root.xpath('//h2[normalize-space()="Coming Soon"]'):
        raise ValueError('Preview is no longer marked Coming Soon')
    canonical, = root.xpath('//link[@rel="canonical"]/@href')
    if canonical != ORIGIN + '/guide/' + slug:
        raise ValueError('Unexpected preview URL')
    patch, = set(root.xpath('//span[text()="Patch"]/following-sibling::span[1]/text()'))
    (key, blocks), = parse_guide(root, slug)
    _, role, form = key
    if form:
        raise ValueError('Unexpected preview form')
    skill, = root.find_class('skills-mod--aphelios')
    upgrades = []
    for row in skill.xpath('.//ul[@data-row]'):
        icon, = row.xpath('./li/img')
        upgrades.append(dict(slot=int(row.get('data-row')), name=icon.get('alt'),
                             image=urljoin(ORIGIN, icon.attrib['src']),
                             levels=[int(li.get('level')) for li in row.xpath('./li[@class="lit"]')]))
    if sorted(x['slot'] for x in upgrades) != [1, 2, 3] or not all(x['levels'] for x in upgrades):
        raise ValueError('Incomplete provisional stat upgrades')
    record = dict(slug=slug, name=root.findtext('head/title').split(' :: ')[0],
                  sourceUrl=canonical, patch=patch, role=role, tier='TBD',
                  status='Coming Soon', statUpgrades=upgrades)
    record.update(recommendations(blocks))
    for category, panel in [('counteredBy','counters'),('synergies','synergies')]:
        record[category] = [dict(slug=target, role=lane) for target,lane,_ in opponents(blocks,panel)]
    return record
