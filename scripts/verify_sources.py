"""Read-only live audit of Fire and Guides. Any unavailable source or difference fails."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from difflib import SequenceMatcher
from html import escape
from http.client import HTTPException
import os
from pprint import pformat
import re
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from lxml import html

import fire_source
import guides_source
from verify_site import read_snapshot


FIRE = fire_source.ORIGIN
GUIDES = guides_source.HOST
FIRE_MAP = FIRE + '/sitemap-champions.xml'
GUIDES_MAP = GUIDES + '/sitemap.xml'
TIERS = FIRE + '/tier-list'
GUIDES_TIERS = GUIDES + '/tier-list'
FIRE_PAGE = re.compile(re.escape(FIRE) + r'/guide/[a-z0-9-]+')
GUIDES_PAGE = re.compile(re.escape(GUIDES) + r'/champion/[a-z0-9-]+/[a-z-]+')
STYLESHEET = re.compile(re.escape(FIRE) + r'/css/merged\.header\.[a-z0-9]+\.css')
SCRIPT = re.compile(re.escape(GUIDES) + r'/assets/js/[\w.-]+\.js')
USER_AGENT = 'RiftMatchups/1.0 (+https://github.com/ycchen12/wild-rift-matchups)'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    # Only public guide documents and their known dependencies. A redirected
    # or removed guide needs review rather than silently verifying another URL.
    if url not in (FIRE_MAP, GUIDES_MAP, TIERS, GUIDES_TIERS) and not any(
            pattern.fullmatch(url) for pattern in (FIRE_PAGE, GUIDES_PAGE, STYLESHEET, SCRIPT)):
        raise ValueError(f'Unexpected source URL: {url}')
    opener = build_opener(NoRedirect)
    for attempt in range(3):
        try:
            req = Request(url, headers={'User-Agent': USER_AGENT})
            with opener.open(req, timeout=18) as response:
                limit = 8 * 1024 * 1024
                data = response.read(limit + 1)
                if not data or len(data) > limit:
                    raise ValueError('Empty or oversized response')
                return data.decode('utf-8-sig')
        except (OSError, HTTPException) as error:
            if attempt == 2 or (isinstance(error, HTTPError) and error.code < 500
                                and error.code not in (408, 429)):
                raise
            delay = 2 ** (attempt + 1)
            if isinstance(error, HTTPError) and error.code == 429:
                delay = max(30, delay)
            time.sleep(delay)


def fetch_pages(urls, report):
    pages = {}
    # Limit simultaneous downloads and abort prolonged outages.
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = {pool.submit(fetch, url): url for url in sorted(set(urls))}
        errors = 0
        for future in as_completed(pending):
            url = pending[future]
            try:
                pages[url] = future.result()
            except (OSError, HTTPException, ValueError) as error:
                report.error(url, error)
                errors += 1
                if errors == 5:
                    for task in pending:
                        task.cancel()
                    report.error('下載中止', '多次無法取得原站資料，未完成全部驗證')
                    break
    return pages


def lines(value):
    if isinstance(value, (tuple, list)):
        return [pformat(v, width=180) for v in value]
    return pformat(value, width=180).splitlines()


class Report:
    def __init__(self):
        self.errors = []
        self.changes = []
        self.groups = Counter()
        self.notes = []
        self.comparisons = 0

    def error(self, label, error):
        self.errors.append(f'{label}: {error}')

    def check(self, label, local, remote):
        self.comparisons += 1
        if local != remote:
            source, *path = label.split('/')
            category = 'tier-list' if path[0] == 'tier-list' else path[-1]
            self.groups[f'{source} {category}'] += 1
            before, after = lines(local), lines(remote)
            # Position numbers distinguish reordered items from missing ones.
            detail = []
            for op, i, j, a, b in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
                if op != 'equal':
                    detail.extend(f'- #{n + 1} {before[n]}' for n in range(i, j))
                    detail.extend(f'+ #{n + 1} {after[n]}' for n in range(a, b))
            if not detail:
                detail.append(f'{local!r} → {remote!r}')
            self.changes.append('\n'.join([label, *detail]))

    def finish(self):
        if not self.comparisons:
            self.error('驗證中止', '沒有任何可比對的資料')
        title = f'原站比對 {self.comparisons} 項，差異 {len(self.changes)} 項，無法驗證 {len(self.errors)} 項'
        counts = [f'{key} × {n}' for key, n in self.groups.items()]
        detail = '\n\n'.join(['\n'.join(counts), *self.errors, *self.notes, *self.changes]).strip()
        print(title)
        if detail:
            print('− 儲存庫資料 / + 原站資料')
            # Prefix untrusted lines so they cannot be read as Actions commands.
            for line in detail.splitlines():
                print('  | ' + line)
        if summary := os.getenv('GITHUB_STEP_SUMMARY'):
            # GitHub limits step summaries to 1 MiB. Full detail stays in the log.
            body = escape(detail)
            if len(body) > 180000:
                body = body[:180000] + '\n…完整差異請見 Compare live Fire and Guides data 步驟。'
            with open(summary, 'a', encoding='utf-8') as output:
                print(f'### {title}\n\n`-` 儲存庫資料 / `+` 原站資料\n\n<pre>{body}</pre>', file=output)
        return int(bool(self.errors or self.changes))


def sitemap(xml, pattern):
    urls = [node.text for node in ElementTree.fromstring(xml).findall('{*}url/{*}loc')
            if pattern.fullmatch(node.text or '')]
    if not urls or len(urls) != len(set(urls)):
        raise ValueError('No guide URLs or duplicate guide URLs in sitemap')
    return set(urls)


def fire_tier_entries(page, labels):
    root = html.fromstring(page)
    patch, = root.xpath('//h1/span[@class="patch"]/text()')
    entries = []
    seen = set()
    for card in root.xpath('//div[starts-with(@class,"tier ")]/a[@data-guide-id]'):
        slug = card.get('href').removeprefix('/guide/')
        role = card.get('data-role').replace('Solo', 'Baron')
        tier = labels[card.getparent().get('class').split()[1].upper()]
        name, = card.xpath('./span')
        name = name.text_content().strip()
        form = ''
        if slug == 'kayn':
            form = name.removeprefix('Kayn - ')
            if form not in ('Rhaast', 'Shadow Assassin'):
                raise ValueError(f'Unrecognized Kayn tier card: {name}')
        key = slug, role, form
        if key in seen:
            raise ValueError(f'Duplicate tier card: {key}')
        seen.add(key)
        record = dict(id=slug, role=role, tier=tier, guideId=card.get('data-guide-id'),
                      sourceOrder=len(entries), name='Kayn' if form else name)
        if form: record['form'] = form
        entries.append(record)
    if not entries:
        raise ValueError('No Fire tier cards')
    return patch.removeprefix('Patch ').strip(), entries


def verify_tiers(page, tiers, champions, check):
    labels = {('SPLUS' if label == 'S+' else label): label for label in tiers['tiers']}
    patch, entries = fire_tier_entries(page, labels)
    check('Fire/tier-list/URL', tiers['source'], TIERS)
    check('Fire/tier-list/patch', tiers['patch'], patch)
    def key(x): return x['id'], x['role'], x.get('form','')
    actual = {key(x): x['tier'] for x in entries}
    local = {key(x): x['tier'] for x in tiers['entries']}
    if len(local)!=len(tiers['entries']):
        raise ValueError('Duplicate local tier card')
    for k in sorted(local.keys() | actual.keys()):
        check('Fire/tier-list/' + '/'.join(filter(None,k)), local.get(k), actual.get(k))
    check('Fire/tier-list/order', [key(x) for x in tiers['entries']], [key(x) for x in entries])
    roles = {(c['slug'], role.title()) for c in champions for role in c['roles']}
    check('Fire/tier-list/unrated', sorted((x['id'], x['role']) for x in tiers['unrated']),
          sorted(roles - {(slug,role) for slug,role,_ in actual}))

def verify_css(pages, report):
    # Fire leaves old enchant slots in its HTML. Fail explicitly if its CSS no
    # longer hides them, so the parser's visibility rule cannot go stale silently.
    styles = set()
    for url, page in pages.items():
        paths = re.findall(r'href="(/css/merged\.header\.[a-z0-9]+\.css)"', page)
        if not paths:
            report.error(url, 'Cannot locate Fire stylesheet')
        styles.update(FIRE + path for path in paths)
    for url, css in fetch_pages(styles, report).items():
        rule = r'\.item-builds-mod\s+\.ico-holder:has\(\s*>\s*\.img-bg\.enchant\)\s*\{\s*display:\s*none\b'
        report.check('Fire/enchant CSS ' + url, True, bool(re.search(rule, css)))


def audit_fire(report):
    matchups, builds = read_snapshot('matchups'), read_snapshot('fire-builds')
    champions = matchups['champions']
    index = fetch_pages([FIRE_MAP, TIERS], report)
    urls = {FIRE + '/guide/' + c['slug'] for c in champions}
    report.check('Fire/guide links', sorted(c['sourceUrl'] for c in champions), sorted(urls))
    if TIERS in index:
        try:
            verify_tiers(index[TIERS], read_snapshot('tiers'), champions, report.check)
        except (ValueError, KeyError, AttributeError) as error:
            report.error(TIERS, error)
    if FIRE_MAP in index:
        listed = sitemap(index[FIRE_MAP], FIRE_PAGE)
        previews = read_snapshot('fire-previews')['guides']
        preview_urls = {row['sourceUrl']: row for row in previews}
        report.check('Fire/preview URLs', sorted(preview_urls), sorted(set(preview_urls) & (listed - urls)))
        for url, page in fetch_pages(listed - urls, report).items():
            # Fire lists pre-release champions with a TBD rank before their
            # matchup panels are published. Keep them visible in the report.
            root = html.fromstring(page)
            if url in preview_urls:
                try:
                    record = fire_source.preview_guide(root, url.rsplit('/', 1)[-1])
                    report.check('Fire/preview/' + record['slug'], preview_urls[url], record)
                    listed.remove(url)
                    report.notes.append('Fire 原站仍標示 Coming Soon，獨立顯示預覽：' + url)
                except (ValueError, KeyError, AttributeError, IndexError) as error:
                    report.error(url, error)
            elif (root.xpath('//span[contains(@class,"rank") and normalize-space()="TBD"]')
                    and not root.find_class('counters-mod')):
                report.notes.append('Fire 尚未評級且未公布對戰資料：' + url)
                listed.remove(url)
        report.check('Fire/sitemap', sorted(urls), sorted(listed))
    pages = fetch_pages(urls, report)
    verify_css(pages, report)
    fire_source.verify(pages, matchups, builds, report.check, report.error)
    report.notes.append(f'Fire 已下載 {len(pages)} / {len(urls)} 份攻略')


def audit_guides(report):
    matchups, builds = read_snapshot('guides-matchups'), read_snapshot('guides-builds')
    report.check('Guides/sitemap URL', matchups['sitemap'], GUIDES_MAP)
    urls = {g['sourceUrl'] for g in matchups['guides']}
    if not all(GUIDES_PAGE.fullmatch(url) for url in urls):
        raise ValueError('Invalid Guides URL in snapshot')
    tiers = read_snapshot('guides-tiers')
    report.check('Guides/tier-list/URL', tiers['source'], GUIDES_TIERS)
    index = fetch_pages([GUIDES_MAP, GUIDES_TIERS], report)
    if GUIDES_TIERS in index:
        try:
            patch, live = guides_source.tier_list(index[GUIDES_TIERS])
            report.check('Guides/tier-list/patch', tiers['patch'], patch)
            for slug in sorted(tiers['champions'].keys() | live.keys()):
                report.check(f'Guides/tier-list/{slug}', tiers['champions'].get(slug), live.get(slug))
        except (ValueError, AttributeError) as error:
            report.error(GUIDES_TIERS, error)
    if GUIDES_MAP in index:
        listed = sitemap(index[GUIDES_MAP], GUIDES_PAGE)
        report.check('Guides/sitemap', sorted(urls), sorted(listed))
    pages = fetch_pages(urls, report)
    guides_source.verify(pages, matchups, builds, tiers['champions'], read_snapshot('guides-traits'),
                         report.check, report.error, fetch=fetch)
    report.notes.append(f'Guides 已下載 {len(pages)} / {len(urls)} 份攻略')


def main():
    report = Report()
    for audit in (audit_fire, audit_guides):
        print(f'Running {audit.__name__}...', flush=True)
        try:
            audit(report)
        except Exception as exc:
            # Still collect the other source's report if a parser breaks.
            report.error(audit.__name__, f'{type(exc).__name__}: {exc}')
    return report.finish()


if __name__ == '__main__':
    raise SystemExit(main())
