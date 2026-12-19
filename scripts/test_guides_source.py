"""Exercise the guide sections that differ from the quick build and matchups."""
import json
import unittest

from lxml import html

from guides_source import HOST, build_options, kayn_forms, page_matchups


class GuideSourceTests(unittest.TestCase):
    def test_detailed_matchups_use_the_linked_lane(self):
        root = html.fromstring('''<main>
            <section id="quick-matchups"><a href="/champion/wrong/baron"></a></section>
            <section id="matchups">
              <section id="good-matchups"><ul><li>
                <a href="/champion/kai-sa/dragon"></a></li></ul></section>
              <section id="counters"><ul><li>
                <a href="/champion/nunu-willump/jungle"></a></li></ul></section>
            </section></main>''')
        self.assertEqual(page_matchups(root), {
            'counters': [{'slug': 'kaisa', 'linkedRole': 'duo'}],
            'counteredBy': [{'slug': 'nunu-amp-willump', 'linkedRole': 'jungle'}],
            'synergies': [],
        })

    def test_kayn_reads_both_forms_from_data(self):
        root = html.fromstring('<script src="/assets/js/index-aa.js"></script>')
        forms = [{'id': form, 'label': form,
                  'matchups': {'good_against': [{'champion': opponent}], 'weak_against': []}}
                 for form, opponent in [('rhaast', 'shyvana'), ('shadow-assassin', 'diana')]]
        pages = {HOST + '/assets/js/index-aa.js': '"./ChampionGuide-bb.js"',
                 HOST + '/assets/js/ChampionGuide-bb.js': 'JSON.parse(`' +
                 json.dumps(forms, separators=(',', ':')) + '`)'}
        result = kayn_forms(root, pages.__getitem__)
        self.assertEqual(result['rhaast'][1]['counters'][0]['slug'], 'shyvana')
        self.assertEqual(result['shadow-assassin'][1]['counters'][0]['slug'], 'diana')
        with self.assertRaises(ValueError):
            kayn_forms(root, lambda _: '')

    def test_build_options_keep_only_the_incoming_choice(self):
        root = html.fromstring('''<section id="build">
            <section id="items"><h4>Core build</h4>
              <a aria-label="First"><img src="/first"></a>
              <a><img src="/auto">Transforms automatically</a></section>
            <section id="swaps">
              <a data-out="first"><img src="/first"></a>
              <a data-in="second"><img src="/second"><span data-item-name>Second</span></a>
            </section>
            <section id="runes"><h4>Minor rune</h4>
              <a aria-label="Old"><img src="/old"></a>
              <h4>Situational runes</h4>
              <div data-rune-change="minor"><a data-rune="old"><img src="/old">Old</a>
                <a data-rune="new"><img src="/new">New</a></div>
            </section>
            <section id="spells"><h4>Main spells</h4>
              <div><div><img src="/Summoner Spells/flash"></div><p>Flash</p></div>
            </section></section>''')
        options = build_options(root, '')
        self.assertEqual([x['name'] for x in options['items']], ['First', 'Second'])
        self.assertEqual([(x['group'], x['name']) for x in options['runes']],
                         [('Secondary', 'Old'), ('Situational Runes', 'New')])
        self.assertEqual(options['spells'][0]['image'], HOST + '/Summoner%20Spells/flash')
