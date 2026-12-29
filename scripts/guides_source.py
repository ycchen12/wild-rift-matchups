"""Compare Wild Rift Guides' public champion guides with the local snapshots."""

from collections import defaultdict
from hashlib import sha256
from http.client import HTTPException
import json
import re
from urllib.parse import urljoin

from lxml import etree, html


HOST = 'https://www.wildriftguides.com'
SLUGS = {'cho-gath': 'chogath', 'kai-sa': 'kaisa', 'vel-koz': 'velkoz',
         'nunu-willump': 'nunu-amp-willump'}
PANELS = {'counters': 'good-matchups', 'counteredBy': 'counters', 'synergies': 'synergies'}


def position(link):
    match = re.fullmatch(r'/champion/([a-z0-9-]+)/(baron|jungle|mid|dragon|support)', link)
    if not match:
        raise ValueError(f'Unexpected champion link: {link}')
    slug, role = match.groups()
    return SLUGS.get(slug, slug), 'duo' if role == 'dragon' else role


def tier_list(page):
    """Read the five role tables, excluding links in the surrounding articles."""
    root = html.fromstring(page)
    badge, = root.xpath('//div[starts-with(text(), "Updated for Patch ")]')
    patch = badge.text_content().removeprefix('Updated for Patch ').strip()
    champions = defaultdict(dict)
    for section in root.xpath('//section[@id]'):
        lane = section.get('id').removesuffix('-tier-list')
        if lane == section.get('id'):
            continue
        for row in section.xpath('.//div[./div/h3 and ./ul]'):
            heading, = row.xpath('./div/h3')
            tier = heading.text_content().removesuffix(' tier').strip()
            for href in row.xpath('./ul/li/a/@href'):
                slug, role = position(href)
                if href.split('/')[-1] != lane or role in champions[slug]:
                    raise ValueError(f'Misplaced or duplicate Guides tier: {href}')
                champions[slug][role] = tier
    if not champions or not patch:
        raise ValueError('Missing Guides tier list or patch')
    return patch, dict(champions)


def page_matchups(root):
    result = {}
    for key, section in PANELS.items():
        entries = root.xpath('//*[@id="matchups"]//section[@id=$id]', id=section)
        if not entries and key == 'synergies':
            result[key] = []
            continue
        panel, = entries
        result[key] = []
        for link in panel.xpath('.//a[starts-with(@href, "/champion/")]/@href'):
            slug, role = position(link)
            result[key].append(dict(slug=slug, linkedRole=role))
    return result


def trait_hash(strengths, weaknesses):
    """Track changes to both lists without republishing the original prose."""
    groups = []
    for items in (strengths, weaknesses):
        if not isinstance(items, list) or not items or not all(
                isinstance(item, str) and item.strip() for item in items):
            raise ValueError('Missing or empty Guides strengths or weaknesses')
        groups.append([' '.join(item.split()) for item in items])
    encoded = json.dumps(groups, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return sha256(encoded).hexdigest()


def page_trait_hash(root):
    panel, = root.xpath('//section[@id="strengths-weaknesses"]')
    groups = []
    for heading in ('Strengths', 'Weaknesses'):
        entries, = panel.xpath('.//section[normalize-space(h3)=$heading]/ul', heading=heading)
        groups.append([item.text_content() for item in entries.xpath('./li')])
    return trait_hash(*groups)


def kayn_forms(root, fetch):
    # Only the default form is present in the initial matchup panel. The form
    # switcher reads its two lists from embedded JSON. Never execute remote JS.
    scripts = root.xpath('//script/@src')
    index, = [s for s in scripts if re.fullmatch(r'/assets/js/index-[\w-]+\.js', s)]
    manifest = fetch(HOST + index)
    chunks = set(re.findall(r'\bChampionGuide-[\w-]+\.js\b', manifest))
    if len(chunks) != 1:
        raise ValueError(f'Cannot identify ChampionGuide chunk from {index}')
    chunk = chunks.pop()
    source = fetch(f'{HOST}/assets/js/{chunk}')
    start = re.search(r'\[\{"id":"(?:rhaast|shadow-assassin)"', source)
    if not start:
        raise ValueError(f'Kayn form data missing from {chunk}')
    forms, _ = json.JSONDecoder().raw_decode(source, start.start())
    result = {}
    for form in forms:
        links = form['matchups']
        if not {'good_against', 'weak_against'} <= links.keys() <= {
                'good_against', 'weak_against', 'synergies'}:
            raise ValueError(f'Unexpected matchup schema in {chunk}')
        panels = {}
        for key, slug in [('counters', 'good_against'), ('counteredBy', 'weak_against'),
                          ('synergies', 'synergies')]:
            panels[key] = [dict(slug=SLUGS.get(x['champion'], x['champion']), linkedRole='jungle')
                           for x in links.get(slug, [])]
        result[form['id']] = (form['label'], panels, trait_hash(form['strengths'], form['weaknesses']))
    return result


def image_url(element):
    return urljoin(HOST, element.attrib['src'].replace(' ', '%20'))


def skill_order(root, form):
    """Use Max order for priority. The rows supply only names and icons."""
    section_id = f'{form}-skill-order' if form else 'skill-order'
    section, = root.xpath('//*[@id="build"]//*[@id=$id]', id=section_id)
    order, = section.xpath('.//*[@aria-label="Max abilities in this order"]')
    skills = {}
    for slot, (key, ordinal) in enumerate(zip('QWE', ('1st', '2nd', '3rd')), 1):
        row, = section.xpath('.//*[@data-ability=$key]', key=key)
        label, title = row.xpath('./div[1]/span')[:2]
        icon, = row.xpath('.//img')
        name = title.text_content().strip()
        if label.text_content().strip() != ordinal or not name or not icon.get('src'):
            raise ValueError(f'Invalid Guides skill {key}')
        skills[f'{ordinal} Ability'] = dict(slot=slot, name=name, image=image_url(icon))
    priority = [item.text_content().strip() for item in order.xpath('./li | ./span')]
    if sorted(priority) != sorted(skills):
        raise ValueError(f'Invalid Guides Max order: {priority}')
    return [skills[label] for label in priority]


def replacement(old, condition):
    # The item link also contains a "Replace" caption. Only the span after the
    # icon names the old choice, both for items and for runes.
    icon, = old.xpath('./img')
    label, = old.xpath('./img/following-sibling::span[1]')
    name = label.text_content().strip()
    if not name or not condition:
        raise ValueError('Missing replacement name or condition')
    return dict(condition=condition, replaces=name, replacesImage=image_url(icon))


def item_swap(new):
    option, = new.xpath('ancestor::*[@data-option][1]')
    title, = option.xpath('./div[1]/span[1]')
    condition = title.text_content().strip()
    if not condition or option.attrib['data-option'] != new.attrib['data-in']:
        raise ValueError('Invalid situational item')
    old = option.xpath('.//a[@data-out]')
    if new.get('data-early') == 'true':
        if old:
            raise ValueError('Early purchase also lists an outgoing item')
        return dict(condition=condition, buildEarly=True)
    previous, = old
    return replacement(previous, condition)


def rune_swap(old, new):
    # A tree swap can have multiple rows, each with its own note. Match the
    # incoming rune's ID within this swap, not the note's position on the page.
    section, = new.xpath('ancestor::*[@data-rune-swap][1]')
    notes = section.xpath('.//*[@data-rune-note=$rune]', rune=new.attrib['data-rune'])
    if (not notes and section.get('data-rune-swap') == 'tree'
            and new.getparent().get('data-rune-change') == 'minor'):
        # Sett's required minor change is linked to his primary tree switch.
        # Its only labels are the group and subheading, with no separate note.
        heading, = section.xpath('./h5/text()')
        requirement, = section.xpath('./h6')
        condition = heading.strip() + ' · ' + requirement.text_content().strip()
    else:
        note, = notes
        label, = note.xpath('.//*[@data-rune-condition]')
        condition = label.text_content().strip()
        # Keep the two rune names on hover, including when a note names one.
        for link in (old, new):
            name = link.text_content().strip()
            if name:
                condition = re.sub(r'\b' + re.escape(name) + r'\b', 'this rune', condition)
        if new.getparent().get('data-rune-change') == 'tree':
            rows = section.xpath('.//*[@data-rune-change="tree"]')
            if len(rows) != 3 or not condition:
                raise ValueError('Incomplete primary tree swap')
            condition = f'Primary tree ({rows.index(new.getparent()) + 1}/3) · {condition}'
    return replacement(old, condition)


def legacy_build_options(root, form):
    """Follow the visible expert build order, excluding quick stats and skill icons."""
    options = {'items': [], 'runes': [], 'spells': []}
    prefix = form + '-' if form else ''
    for part in ('items', 'swaps', 'runes', 'spells'):
        section, = root.xpath('//*[@id="build"]//section[@id=$id]', id=prefix + part)
        group = 'Situational Items' if part == 'swaps' else None
        entries = options['items' if part == 'swaps' else part]
        for element in section.xpath('.//h4 | .//img'):
            if element.tag == 'h4':
                heading = element.text_content().strip().title()
                group = 'Secondary' if heading == 'Minor Rune' else heading
                continue
            parent = element.getparent()
            source = element.attrib['src'].replace(' ', '%20')
            image = image_url(element)
            extra = {}
            name = parent.get('aria-label')
            if part == 'items':
                # Kassadin's Tear is a purchase before Rod of Ages. Automatic
                # evolutions in explanatory notes are not additional purchases.
                if name and '. Buy ' in name:
                    name = name.split('. Buy ')[0]
                elif not name and source.endswith('/tear-of-the-goddess.png'):
                    entries.insert(-1, dict(name='Tear of the Goddess', image=image,
                                            group='Buy Before Rod of Ages'))
                    continue
                elif 'Transforms automatically' in parent.text_content():
                    continue
            elif part == 'swaps':
                if 'data-out' in parent.attrib:
                    continue
                name, = parent.xpath('.//*[@data-item-name]/text()')
                extra = item_swap(parent)
            elif part == 'runes' and group == 'Situational Runes':
                old, new = parent.getparent().xpath('./a[@data-rune]')
                if parent == old:
                    continue
                name = new.text_content()
                extra = rune_swap(old, new)
            elif part == 'spells':
                name = parent.getparent().find('p').text_content()
            if not group or not name or not source:
                raise ValueError(f'Unknown {part} option {source}')
            entries.append(dict(name=name.strip(), image=image, group=group, **extra))
    return options


# The December dashboard separates expert picks from the optional win-rate
# tab. Read only the expert panel; unselected rune icons are not recommendations.
SPELL_ICONS = dict(Heal=14, Ghost=15, Barrier=16, Exhaust=17, Ignite=18,
                   Cleanse=19, Flash=20, Smite=21, Teleport=23)


def text_without(element, tags):
    copy = html.fromstring(html.tostring(element))
    for child in copy.xpath('.//*[' + ' or '.join('self::' + tag for tag in tags) + ']'):
        child.drop_tree()
    return ' '.join(copy.text_content().split())


def option(element, group, name=None):
    icon, = element.xpath('.//img')
    name = name or text_without(element, ('small', 'svg', 'b'))
    if not name or not icon.get('src'):
        raise ValueError(f'Missing expert {group} option')
    return dict(name=name, image=image_url(icon), group=group)


def dashboard_build(root, form):
    prefix = form + '-' if form else ''
    panel, = root.xpath('//*[@id="build"]//*[@id=$id and @data-build="pro"]',
                        id=prefix + 'quick-pro-panel')
    result = {'items': [], 'runes': [], 'spells': []}
    items, = panel.xpath('.//*[@id=$id]', id=prefix + 'items')
    for pick in items.find_class('build-pick'):
        label, = pick.xpath('.//small')
        group = {'Start': 'Starting Item', 'Boots': 'Boots'}[label.text_content().strip()]
        result['items'].append(option(pick, group))
    core, = panel.xpath('.//ol[@aria-label="Core items in purchase order"]')
    for li in core.xpath('./li'):
        link, = li.xpath('./a')
        note = ' '.join(li.xpath('./small//text()')).strip()
        if note.startswith('Buy Tear of the Goddess before Rod of Ages'):
            result['items'].append(dict(name='Tear of the Goddess',
                image=HOST+'/assets/items/tear-of-the-goddess.png', group='Buy Before Rod of Ages'))
        elif note and not note.startswith('Transforms'):
            raise ValueError(f'Unrecognized core item note: {note}')
        result['items'].append(option(link, 'Core Build'))
    late = panel.find_class('late-choices')
    alternatives = []
    if late:
        for choice in late[0].xpath('./section'):
            picks = choice.xpath('.//a[starts-with(@href,"/items/")]')
            first = option(picks[0], 'Core Build')
            result['items'].append(first)
            alternatives.extend((first, option(p, 'Situational Items')) for p in picks[1:])
    for section in panel.find_class('core-alternatives'):
        heading, = section.xpath('./h4')
        old_name = heading.text_content().strip().removeprefix('Swap ').removesuffix(' for')
        first, = [x for x in result['items'] if x['name'] == old_name]
        alternatives.extend((first, option(p, 'Situational Items'))
                            for p in section.xpath('.//a[starts-with(@href,"/items/")]'))
    swaps = root.xpath('//*[@id="build"]//*[@id=$id]', id=prefix+'swaps')
    for section in swaps:
        for row in section.xpath('./details[@data-option]'):
            new, = row.xpath('./summary//*[@data-in]')
            caption, = new.xpath('following-sibling::span[1]')
            name = text_without(caption, ('small','svg'))
            conditions, = row.xpath('./summary/*[contains(concat(" ",@class," ")," swap-when ")]')
            condition = conditions.text_content().strip()
            entry = option(new, 'Situational Items', name)
            entry['condition'] = condition
            old = row.xpath('./summary//*[@data-out]')
            if new.get('data-early') == 'true':
                if old: raise ValueError('Early purchase also replaces an item')
                entry['buildEarly'] = True
            else:
                previous, = old
                label, = caption.xpath('./small')
                old_name = label.text_content().strip().removeprefix('for ').strip()
                old_icon, = previous.xpath('./img')
                entry.update(replaces=old_name, replacesImage=image_url(old_icon))
            if new.get('data-in') != row.get('data-option') or not condition:
                raise ValueError('Invalid expert situational item')
            result['items'].append(entry)
    # Late choices are visibly ordered. Preserve choices not repeated in the
    # detailed conditions, rather than silently dropping a recommended option.
    for first, alternate in alternatives:
        if not any(x.get('replaces') == first['name'] and x['name'] == alternate['name']
                   for x in result['items']):
            result['items'].append(dict(alternate, replaces=first['name'],
                replacesImage=first['image'], condition='Alternative'))

    runes, = panel.xpath('.//*[@id=$id]', id=prefix+'runes')
    columns = runes.find_class('rune-column')
    if len(columns) != 2:
        raise ValueError('Expected primary and secondary rune columns')
    keystone, = columns[0].find_class('build-pick')
    result['runes'].append(option(keystone, 'Keystone'))
    for column, group, count in zip(columns, ('Primary','Secondary'), (3,1)):
        selected = column.xpath('.//a[@data-selected="true"]')
        if len(selected) != count:
            raise ValueError(f'Expected {count} selected {group} runes')
        for pick in selected:
            name = pick.get('aria-label','').removesuffix(', selected')
            if not name: raise ValueError('Missing selected rune label')
            result['runes'].append(option(pick, group, name))
    # Rune swap names and direction come from the ordered pair of links. For
    # simple swaps icons live in the summary; tree swaps have icons on each row.
    for section in root.xpath('//*[@id="build"]//*[@id=$id]', id=prefix+'rune-swaps'):
        for detail in section.xpath('./details[@data-rune-swap]'):
            rows = detail.xpath('.//*[@data-rune-change]')
            for row in rows:
                old,new = row.xpath('./a[@data-rune]')
                old_name,new_name = (text_without(e,('svg',)) for e in (old,new))
                icons = row.xpath('./a/img')
                if not icons:
                    icons = detail.xpath('./summary//img')
                old_icon,new_icon = icons
                notes = detail.xpath('.//*[@data-rune-note=$rune]',rune=new.attrib['data-rune'])
                if notes:
                    note, = notes
                    labels = note.xpath('.//*[@data-rune-condition]')
                    if labels:
                        label, = labels
                        condition = label.text_content().strip()
                    else:
                        condition, = detail.xpath('./summary//*[@data-rune-condition]')
                        condition = condition.text_content().strip()
                elif detail.get('data-rune-swap') == 'tree' and row.get('data-rune-change') == 'minor':
                    condition = 'Required secondary rune change'
                else:
                    raise ValueError('Missing rune swap condition')
                if row.get('data-rune-change') == 'tree':
                    tree = [r for r in rows if r.get('data-rune-change') == 'tree']
                    if len(tree)!=3: raise ValueError('Incomplete primary tree swap')
                    condition=f'Primary tree ({tree.index(row)+1}/3) · '+condition
                result['runes'].append(dict(name=new_name,image=image_url(new_icon),
                    group='Situational Runes',condition=condition,replaces=old_name,
                    replacesImage=image_url(old_icon)))
    spells, = panel.xpath('.//*[@id=$id]',id=prefix+'spells')
    result['spells'] = [option(pick,'Main Spells') for pick in spells.xpath('./summary//*[contains(concat(" ",@class," ")," build-pick ")]')]
    if len(result['spells']) != 2:
        raise ValueError('Expected exactly two main spells')
    for p in spells.xpath('./div[h5[normalize-space()="Situational spells"]]/p'):
        name, = p.xpath('./strong/text()')
        result['spells'].append(dict(name=name,image=HOST+'/assets/Summoner%20Spells/imgi_'+
            str(SPELL_ICONS[name])+'_64px-'+name+'_WR.png',group='Situational Spells'))
    return result


def build_options(root, form):
    prefix = form + '-' if form else ''
    if root.xpath('//*[@id="build"]//*[@id=$id]', id=prefix+'quick-pro-panel'):
        return dashboard_build(root, form)
    return legacy_build_options(root, form)


def guide_patch(root):
    # Some prerendered pages append a replacement character to the Patch
    # label; the version is a separate text node and must still be valid.
    badge, = [s.getparent() for s in root.xpath('//span[starts-with(., "Patch")]')
              if s.text_content().strip().removesuffix('�') == 'Patch']
    patch = badge.text_content().split()[-1]
    if not re.fullmatch(r'\d+\.\d+[a-z]?', patch):
        raise ValueError(f'Invalid Guides patch: {patch}')
    return patch


def verify(pages, matchups, builds, tiers, traits, check, on_error, fetch):
    """Report each discrepancy independently, including missing and duplicate forms."""
    def trait_keys(snapshot):
        return sorted((r['sourceUrl'], r['slug'], r['role'], r.get('form', '')) for r in snapshot['guides'])

    check('Guides/trait profiles', trait_keys(traits), trait_keys(matchups))
    check('Guides/trait patch', traits['patch'], matchups['patch'])
    hashes = {(row['sourceUrl'], row.get('form', '')): row['sourceHash'] for row in traits['guides']}
    guides = defaultdict(list)
    profiles = defaultdict(list)
    for row in matchups['guides']:
        guides[row['sourceUrl']].append(row)
    for slug, roles in builds['champions'].items():
        for role, records in roles.items():
            for record in records:
                profiles[record['sourceUrl']].append((slug, role, record))
    check('Guides/build URLs', sorted(profiles), sorted(guides))
    for url, rows in guides.items():
        if url not in pages:
            continue
        label = 'Guides/' + url.rsplit('/champion/', 1)[-1]
        try:
            root = html.fromstring(pages[url])
            canonical, = root.xpath('//link[@rel="canonical"]/@href')
            check(label + '/URL', url, canonical)
            slug, role = position(canonical.removeprefix(HOST))
            patch = guide_patch(root)
            check(label + '/matchup patch', matchups['patch'], patch)
            check(label + '/build patch', builds['patch'], patch)
            tier_link, = root.xpath('//a[starts-with(@href, "/tier-list#")]')
            check(label + '/tier', tiers.get(slug, {}).get(role),
                  tier_link.text_content().strip().removesuffix(' Tier'))
            panels = page_matchups(root)
            digest = page_trait_hash(root)
            if slug == 'kayn':
                forms = kayn_forms(root, fetch)
                check(label + '/default matchups', forms['rhaast'][1], panels)
                check(label + '/default traits', forms['rhaast'][2], digest)
            else:
                forms = {'': (None, panels, digest)}
            check(label + '/matchup forms', sorted(row.get('form', '') for row in rows), sorted(forms))
            check(label + '/build forms', sorted(b.get('form', '') for _, _, b in profiles[url]),
                  sorted(forms))
            for row in rows:
                form = row.get('form', '')
                if form not in forms:
                    continue
                key = label + ('/' + form if form else '')
                check(key + '/position', (row['slug'], row['role']), (slug, role))
                check(key + '/patch', row['patch'], patch)
                check(key + '/strengths and weaknesses', hashes.get((url, form)), forms[form][2])
                for category in PANELS:
                    check(key + '/' + category, row[category], forms[form][1][category])
            for champion, lane, record in profiles[url]:
                form = record.get('form', '')
                if form not in forms:
                    continue
                key = label + ('/' + form if form else '')
                check(key + '/build position', (champion, lane), (slug, role))
                check(key + '/title', record.get('title'), forms[form][0])
                for category, entries in build_options(root, form).items():
                    check(key + '/' + category, record[category], entries)
                check(key + '/skillOrder', record.get('skillOrder'), skill_order(root, form))
        except (ValueError, KeyError, AttributeError, IndexError, OSError, HTTPException, etree.ParserError) as error:
            on_error(label + '/parse', f'Cannot parse {url} ({type(error).__name__}: {error})')
