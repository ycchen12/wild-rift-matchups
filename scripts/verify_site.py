"""Verify the generated site's matchup and champion coverage against its snapshots."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html.parser import HTMLParser
import json
from pathlib import Path, PurePosixPath
import sys
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[1]
INVERSE = {'counters': 'counteredBy', 'counteredBy': 'counters'}
PANELS = (*INVERSE, 'synergies')
SOURCE_NAMES = {'fire', 'guides'}
FORMS = {'shadow-assassin': 'Shadow Assassin', 'rhaast': 'Rhaast'}


@dataclass(frozen=True)
class Position:
    champion: str
    role: str = ''
    form: str = ''


@dataclass(frozen=True)
class Matchup:
    position: Position
    panel: str
    opponent: Position

    def inverse(self):
        return Matchup(self.opponent, INVERSE[self.panel], self.position)


@dataclass
class Card:
    position: Position
    panel: str
    opponent: Position
    sources: set[str] = field(default_factory=set)
    notes: dict[str, str] = field(default_factory=dict)
    opponent_labels: list[str] = field(default_factory=list)

    def matchup(self):
        opponent = Position(self.opponent.champion, self.opponent.role,
                            displayed_form(''.join(self.opponent_labels)))
        return Matchup(self.position, self.panel, opponent)


def displayed_form(label):
    return next((form for form in FORMS.values() if form in label), '')


def read_snapshot(name):
    return json.loads((ROOT / 'data' / f'{name}.json').read_text(encoding='utf-8'))


def fire_matchups(champions):
    for champion in champions:
        for position in champion['positions']:
            home = Position(champion['slug'], position['role'] or '', displayed_form(position['label']))
            for panel in PANELS:
                for opponent in position[panel]:
                    target = Position(opponent['slug'], opponent['role'] or '',
                                      displayed_form(opponent['label'] or ''))
                    yield Matchup(home, panel, target)


def guides_matchups(guides):
    for guide in guides:
        if guide.get('community') or '/community-guides/' in guide['sourceUrl']:
            continue
        home = Position(guide['slug'], guide['role'], FORMS.get(guide.get('form'), ''))
        for panel in PANELS:
            for opponent in guide[panel]:
                # This role comes from a navigation link, not an opponent role label.
                target = Position(opponent['slug'], opponent.get('linkedRole') or '')
                yield Matchup(home, panel, target)


def expected_matchups(champions, guides):
    originals = {'fire': set(fire_matchups(champions)), 'guides': set(guides_matchups(guides))}
    expected = defaultdict(set)
    for source, matchups in originals.items():
        for matchup in matchups:
            expected[matchup].add(source)
            if matchup.panel in INVERSE:
                expected[matchup.inverse()].add(source)
    return expected


def expected_notes(matchups):
    # Only use Counters here. Inverse placements describe the same directed claim.
    pairs = defaultdict(dict)
    for matchup, sources in matchups.items():
        if matchup.panel != 'counters':
            continue
        pair = frozenset((matchup.position.champion, matchup.opponent.champion))
        pairs[pair][(matchup.position, matchup.opponent)] = sources

    notes = {}
    for pair, claims in pairs.items():
        if len(pair) != 2 or len({winner.champion for winner, _ in claims}) != 2:
            continue
        shared_scopes = {(winner, loser) for winner, loser in claims if (loser, winner) in claims}
        roles = {(winner.champion, winner.role, loser.champion, loser.role) for winner, loser in claims}
        for (winner, loser), sources in claims.items():
            opposing_sources = claims.get((loser, winner), set())
            if 'fire' in sources & opposing_sources:
                note = ('fire', 'Fire 判定互相剋制')
            elif opposing_sources and (sources | opposing_sources) == SOURCE_NAMES:
                note = ('sources', 'Fire 與 Guides 判定相反')
            elif not shared_scopes:
                same_roles = (loser.champion, loser.role, winner.champion, winner.role) in roles
                note = ('scope', '形態不同' if same_roles else '位置不同')
            else:
                continue
            matchup = Matchup(winner, 'counters', loser)
            notes[matchup] = note
            notes[matchup.inverse()] = note
    return notes


def read_champion_link(href, prefix):
    url = urlsplit(href)
    path = PurePosixPath(url.path)
    roles = parse_qs(url.query, keep_blank_values=True)
    if (url.scheme or url.netloc or url.fragment or url.path != f'{prefix}champions/{path.parent.name}/index.html'
            or set(roles) - {'role'} or len(roles.get('role', [])) > 1):
        raise ValueError(f'Invalid champion link {href!r}')
    return Position(path.parent.name, roles.get('role', [''])[0])


class SitePage(HTMLParser):
    """Read the HTML that visitors receive independently of the generator."""

    def __init__(self, path, champion=''):
        super().__init__()
        self.path = path
        self.champion = champion
        self.position = None
        self.sections = []
        self.spans = []
        self.heading = None
        self.card = None
        self.badge = None
        self.cards = []
        self.tier_links = Counter()
        self.feed(path.read_text(encoding='utf-8'))
        self.close()
        if self.card or self.sections or self.spans:
            raise ValueError(f'{self.path}: unclosed matchup markup')

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = set(attrs.get('class', '').split())
        if tag == 'section':
            self.sections.append(attrs)
            if 'data-position' in attrs:
                role = attrs['data-position']
                self.position = Position(self.champion, '' if role == 'unknown' else role)
        if tag == 'h2' and self.position and 'position-heading' in classes:
            self.heading = []
        if tag == 'span':
            self.spans.append(classes)
        if tag == 'a' and 'champion-card' in classes:
            self.tier_links[read_champion_link(attrs.get('href', ''), '')] += 1
        if tag == 'a' and 'matchup-card' in classes:
            panel = self.sections[-1].get('data-kind') if self.sections else None
            if not self.position or panel not in PANELS or self.card:
                raise ValueError(f'{self.path}: matchup card outside a position panel')
            self.card = Card(self.position, panel, read_champion_link(attrs.get('href', ''), '../../'))
        if 'data-source' in attrs and 'match-source' in classes:
            source = attrs['data-source']
            if not self.card or source not in SOURCE_NAMES or source in self.card.sources:
                raise ValueError(f'{self.path}: invalid or duplicate matchup source {source!r}')
            self.card.sources.add(source)
            self.start_badge(tag, attrs, source)
        if 'data-matchup-note' in attrs:
            note = attrs['data-matchup-note']
            if not self.card or self.card.panel not in INVERSE or note in self.card.notes:
                raise ValueError(f'{self.path}: invalid or duplicate matchup annotation {note!r}')
            self.start_badge(tag, attrs, note=note)

    def start_badge(self, tag, attrs, source='', note=''):
        if tag != 'span' or self.badge or 'hidden' in attrs or attrs.get('aria-hidden') == 'true':
            raise ValueError(f'{self.path}: expected a visible matchup badge')
        self.badge = (len(self.spans), source, note, [])

    def handle_data(self, text):
        if self.heading is not None:
            self.heading.append(text)
        if self.badge:
            self.badge[3].append(text)
        if self.card and any({'match-context', 'match-role'} & classes for classes in self.spans):
            self.card.opponent_labels.append(text)

    def handle_endtag(self, tag):
        if tag == 'section':
            if not self.sections:
                raise ValueError(f'{self.path}: unexpected end of section')
            if 'data-position' in self.sections.pop():
                self.position = None
        if tag == 'span':
            if not self.spans:
                raise ValueError(f'{self.path}: unexpected end of span')
            if self.badge and len(self.spans) == self.badge[0]:
                _, source, note, parts = self.badge
                text = ''.join(parts).strip()
                if source and text != source:
                    raise ValueError(f'{self.path}: source badge {source!r} displays {text!r}')
                if note:
                    # The visible label follows the decorative symbol.
                    start = next((i for i, char in enumerate(text) if char.isalnum()), len(text))
                    self.card.notes[note] = text[start:]
                self.badge = None
            self.spans.pop()
        if tag == 'h2' and self.heading is not None:
            self.position = Position(self.champion, self.position.role, displayed_form(''.join(self.heading)))
            self.heading = None
        if tag == 'a' and self.card:
            if not self.card.sources:
                raise ValueError(f'{self.path}: {self.card.opponent.champion} matchup has no source badge')
            self.cards.append(self.card)
            self.card = None


def require_same(label, expected, actual):
    missing = expected - actual
    unexpected = actual - expected
    if missing or unexpected:
        def sample(values):
            return ', '.join(sorted(map(str, values))[:4]) or 'none'
        raise ValueError(f'{label}: {len(missing)} missing ({sample(missing)}), '
                         f'{len(unexpected)} unexpected ({sample(unexpected)})')


class DraftPage(HTMLParser):
    """Read only the embedded draft JSON, independently of the champion markup."""

    def __init__(self, path):
        super().__init__()
        self.reading = False
        self.parts = None
        self.feed(path.read_text(encoding='utf-8'))
        self.close()
        if self.reading or not self.parts:
            raise ValueError('Missing or invalid draft-data')
        self.payload = json.loads(''.join(self.parts))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get('id') == 'draft-data':
            if tag != 'script' or attrs.get('type') != 'application/json' or self.parts is not None:
                raise ValueError('Invalid or duplicate draft-data')
            self.reading = True
            self.parts = []

    def handle_data(self, text):
        if self.reading:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.reading = False


def verify_draft(data, champions, tier_data, matchups):
    positions = set()
    for source in SOURCE_NAMES:
        for slug, roles in read_snapshot(f'{source}-builds')['champions'].items():
            for role, records in roles.items():
                for record in records:
                    positions.add(Position(slug, role, FORMS.get(record.get('form'), '')))
    roster = data['champions']
    simplified = read_snapshot('champion-names-zh-Hans')
    require_same('Draft champions', {c['slug'] for c in champions}, set(roster))
    for champion in champions:
        slug = champion['slug']
        if any(roster[slug][key] != champion[key] for key in ('name', 'zh')):
            raise ValueError(f'Incorrect draft name for {slug}')
        if roster[slug].get('zhHans') != simplified[slug]:
            raise ValueError(f'Incorrect Simplified Chinese draft name for {slug}')
        roles = {p.role for p in positions if p.champion == slug}
        require_same(f'Draft roles for {slug}', Counter(roles), Counter(roster[slug]['roles']))

    tiers = defaultdict(dict)
    for entry in tier_data['entries']:
        key = (entry['id'], entry['role'].lower())
        if entry.get('form'): key += (entry['form'],)
        tiers[key]['fire'] = entry['tier']
    for slug, roles in read_snapshot('guides-tiers')['champions'].items():
        for role, tier in roles.items():
            tiers[slug, role]['guides'] = tier

    # Matchup records retain opponent lanes. Draft picks count each opponent
    # once per source and also accept incoming synergy recommendations.
    claims = defaultdict(set)
    for matchup, sources in matchups.items():
        for source in sources:
            claims[matchup.position].add((matchup.panel, matchup.opponent.champion, source))
            if matchup.panel == 'synergies':
                claims[matchup.opponent].add(('synergies', matchup.position.champion, source))
    for profile in data['profiles']:
        position = Position(profile['slug'], profile['role'], profile['form'])
        if position not in positions:
            raise ValueError(f'Unexpected or duplicate draft profile: {position}')
        positions.remove(position)
        if profile['tiers'] != {**tiers[position.champion, position.role],
                                **tiers.get((position.champion, position.role, position.form), {})}:
            raise ValueError(f'Incorrect draft tiers: {position}')
        shared = Position(position.champion, position.role)
        expected = claims[position] | claims[shared]
        actual = Counter()
        for panel in PANELS:
            for target, sources in profile[panel].items():
                if not sources:
                    raise ValueError(f'Unsourced draft claim: {position}/{panel}/{target}')
                actual.update((panel, target, source) for source in sources)
        require_same(f'Draft claims for {position}', Counter(expected), actual)
    require_same('Missing draft profiles', positions, set())


def verify(output):
    champions = read_snapshot('matchups')['champions']
    champion_pages = {Path('champions') / champion['slug'] / 'index.html' for champion in champions}
    expected_pages = champion_pages | {Path('index.html'), Path('draft/index.html')}
    require_same('Generated HTML paths', expected_pages,
                 {path.relative_to(output) for path in output.rglob('*.html') if path.is_file()})

    tier_data = read_snapshot('tiers')
    expected_tier_links = Counter(Position(record['id'], record['role'].lower())
                                  for record in tier_data['entries'] + tier_data['unrated'])
    require_same('Tier list links', expected_tier_links, SitePage(output / 'index.html').tier_links)

    expected = expected_matchups(champions, read_snapshot('guides-matchups')['guides'])
    draft = DraftPage(output / 'draft/index.html').payload
    verify_draft(draft, champions, tier_data, expected)
    notes = expected_notes(expected)
    actual = {}
    annotated = 0
    for champion_path in sorted(champion_pages):
        for card in SitePage(output / champion_path, champion_path.parent.name).cards:
            matchup = card.matchup()
            if matchup in actual:
                raise ValueError(f'Duplicate matchup placement: {matchup}')
            actual[matchup] = card.sources
            wanted_notes = {notes[matchup]} if matchup in notes else set()
            require_same(f'Annotations on {matchup}', wanted_notes, set(card.notes.items()))
            annotated += len(card.notes)
    require_same('Matchup source and position records',
                 {(matchup, source) for matchup, sources in expected.items() for source in sources},
                 {(matchup, source) for matchup, sources in actual.items() for source in sources})

    print(f'Verified {len(expected_pages)} pages, {len(draft["profiles"])} draft profiles, '
          f'{len(actual)} matchup placements, '
          f'and {annotated} annotations.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs',
                        help='generated site directory (default: repository docs/)')
    args = parser.parse_args()
    try:
        verify(args.output)
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        print(f'Site verification failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
