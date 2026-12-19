"""Compare Wild Rift Guides' public champion guides with the local snapshots."""

from collections import defaultdict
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
        result[form['id']] = (form['label'], panels)
    return result


def build_options(root, form):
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
            image = urljoin(HOST, source)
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
            elif part == 'runes' and not name:
                # Guides lists only the incoming rune on this site.
                old, new = parent.getparent().xpath('./a[@data-rune]')
                if parent == old:
                    continue
                name = new.text_content()
            elif part == 'spells':
                name = parent.getparent().find('p').text_content()
            if not group or not name or not source:
                raise ValueError(f'Unknown {part} option {source}')
            entries.append(dict(name=name.strip(), image=image, group=group))
    return options


def verify(pages, matchups, builds, check, on_error, fetch):
    """Report each discrepancy independently, including missing and duplicate forms."""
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
            badge, = [s.getparent() for s in root.xpath('//span[starts-with(., "Patch")]')
                      if s.text_content().strip() == 'Patch']
            patch = badge.text_content().split()[-1]
            check(label + '/matchup patch', matchups['patch'], patch)
            check(label + '/build patch', builds['patch'], patch)
            panels = page_matchups(root)
            if slug == 'kayn':
                forms = kayn_forms(root, fetch)
                check(label + '/default matchups', forms['rhaast'][1], panels)
            else:
                forms = {'': (None, panels)}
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
        except (ValueError, KeyError, AttributeError, IndexError, OSError, HTTPException, etree.ParserError) as error:
            on_error(label + '/parse', f'Cannot parse {url} ({type(error).__name__}: {error})')
