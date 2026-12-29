"""Exercise the guide sections that differ from the quick build and matchups."""
import json
import unittest

from lxml import html

from guides_source import (HOST, build_options, kayn_forms, page_matchups, page_trait_hash,
                           skill_order, tier_list, trait_hash)


class GuideSourceTests(unittest.TestCase):
    def test_skill_order_uses_max_list_and_only_the_selected_form(self):
        root = html.fromstring('''<section id="build">
            <section id="rhaast-skill-order"></section>
            <section id="shadow-assassin-skill-order">
              <ol aria-label="Max abilities in this order">
                <li>1st<span> Ability</span></li><li>3rd Ability</li><li>2nd Ability</li>
              </ol>
              <div data-ability="W"><div><span>2nd</span><span>Blade's Reach</span></div>
                <div><img src="/abilities/Kayn/W.png"><span>Level 1</span></div></div>
              <div data-ability="Q"><div><span>1st</span><span>Reaping Slash</span></div>
                <div><img src="/abilities/Kayn/Q.png"></div></div>
              <div data-ability="E"><div><span>3rd</span><span>Shadow Step</span></div>
                <div><img src="/abilities/Kayn/E.png"></div></div>
              <div data-ability="R"></div>
            </section></section>''')
        order = skill_order(root, 'shadow-assassin')
        self.assertEqual([item['slot'] for item in order], [1, 3, 2])
        self.assertEqual(order[1], dict(slot=3, name='Shadow Step', image=HOST + '/abilities/Kayn/E.png'))
        with self.assertRaises(ValueError):
            skill_order(root, 'rhaast')
        root.xpath('//li')[2].text = '3rd Ability'
        with self.assertRaisesRegex(ValueError, 'Invalid Guides Max order'):
            skill_order(root, 'shadow-assassin')

    def test_tiers_use_table_links_and_match_the_lane(self):
        entry = '<li><a href="/champion/kai-sa/dragon">Kai’Sa</a></li>'
        page = f'''<main><div>Updated for Patch <!-- -->7.3h</div>
            <section id="dragon-tier-list">
              <div><div><h3>S+<span> tier</span></h3></div><ul>{entry}</ul></div>
              <p><a href="/champion/other/mid">Other</a></p>
            </section></main>'''
        self.assertEqual(tier_list(page), ('7.3h', {'kaisa': {'duo': 'S+'}}))
        with self.assertRaisesRegex(ValueError, 'Misplaced or duplicate'):
            tier_list(page.replace('dragon-tier-list', 'mid-tier-list'))
        with self.assertRaisesRegex(ValueError, 'Misplaced or duplicate'):
            tier_list(page.replace(entry, entry + entry))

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

    def test_traits_only_read_both_lists_in_the_named_panel(self):
        page = '''<main><section><h3>Strengths</h3><ul><li>Ignore</li></ul></section>
          <section id="strengths-weaknesses">
            <section><h3>Weaknesses</h3><ul><li>Short range</li></ul></section>
            <section><h3><svg></svg>Strengths</h3>
              <ul><li><span aria-hidden="true"></span><span>Strong   <b>shield</b></span></li>
                  <li>Quick dash</li></ul>
            </section>
          </section></main>'''
        digest = page_trait_hash(html.fromstring(page))
        self.assertEqual(digest, trait_hash(['Strong shield', 'Quick dash'], ['Short range']))
        self.assertNotEqual(digest, trait_hash(['Quick dash', 'Strong shield'], ['Short range']))
        self.assertNotEqual(digest, trait_hash(['Strong shield', 'Quick dash'], ['Slow attack']))
        for modified in (page.replace('Short range', ' '), page.replace('Weaknesses', 'Notes')):
            with self.assertRaises(ValueError):
                page_trait_hash(html.fromstring(modified))

    def test_kayn_reads_both_forms_from_data(self):
        root = html.fromstring('<script src="/assets/js/index-aa.js"></script>')
        forms = [{'id': form, 'label': form, 'strengths': [form], 'weaknesses': ['Weak early'],
                  'matchups': {'good_against': [{'champion': opponent}], 'weak_against': []}}
                 for form, opponent in [('rhaast', 'shyvana'), ('shadow-assassin', 'diana')]]
        pages = {HOST + '/assets/js/index-aa.js': '"./ChampionGuide-bb.js"',
                 HOST + '/assets/js/ChampionGuide-bb.js': 'JSON.parse(`' +
                 json.dumps(forms, separators=(',', ':')) + '`)'}
        result = kayn_forms(root, pages.__getitem__)
        self.assertEqual(result['rhaast'][1]['counters'][0]['slug'], 'shyvana')
        self.assertEqual(result['shadow-assassin'][1]['counters'][0]['slug'], 'diana')
        self.assertEqual(result['rhaast'][2], trait_hash(['rhaast'], ['Weak early']))
        self.assertEqual(result['shadow-assassin'][2], trait_hash(['shadow-assassin'], ['Weak early']))
        with self.assertRaises(ValueError):
            kayn_forms(root, lambda _: '')

    def test_build_options_pair_swaps_and_keep_early_items(self):
        root = html.fromstring('''<section id="build">
            <section id="items"><h4>Core build</h4>
              <a aria-label="First"><img src="/first"></a>
              <a><img src="/auto">Transforms automatically</a></section>
            <section id="swaps">
              <div data-option="second"><div><span>Physical damage</span><span>123 gold</span></div>
                <a data-out="first"><span>Replace</span><img src="/first"><span>First</span></a>
                <a data-in="second"><img src="/second"><span data-item-name>Second</span></a>
              </div>
              <div data-option="early"><div><span>Shields</span></div>
                <a data-in="early" data-early="true"><img src="/early">
                  <span data-item-name>Early</span></a>
              </div>
            </section>
            <section id="runes"><h4>Minor rune</h4>
              <a aria-label="Old"><img src="/old"></a>
              <h4>Situational runes</h4>
              <section data-rune-swap="minor">
                <div data-rune-change="minor">
                  <a data-rune="old"><img src="/old"><span>Old</span></a>
                  <a data-rune="new"><img src="/new"><span>New</span></a>
                </div>
                <p data-rune-note="new">Take this <strong data-rune-condition>when New helps</strong></p>
              </section>
            </section>
            <section id="spells"><h4>Main spells</h4>
              <div><div><img src="/Summoner Spells/flash"></div><p>Flash</p></div>
            </section></section>''')
        options = build_options(root, '')
        self.assertEqual([x['name'] for x in options['items']], ['First', 'Second', 'Early'])
        self.assertEqual(options['items'][1]['condition'], 'Physical damage')
        self.assertEqual(options['items'][1]['replaces'], 'First')
        self.assertEqual(options['items'][1]['replacesImage'], HOST + '/first')
        self.assertEqual(options['items'][2]['condition'], 'Shields')
        self.assertTrue(options['items'][2]['buildEarly'])
        self.assertNotIn('replaces', options['items'][2])
        self.assertEqual(options['runes'][1]['condition'], 'when this rune helps')
        self.assertEqual(options['runes'][1]['replacesImage'], HOST + '/old')
        self.assertEqual([(x['group'], x['name']) for x in options['runes']],
                         [('Secondary', 'Old'), ('Situational Runes', 'New')])
        self.assertEqual(options['spells'][0]['image'], HOST + '/Summoner%20Spells/flash')

    def test_tree_notes_are_matched_by_rune_and_minor_change_by_heading(self):
        tree = ''.join(f'''<div data-rune-change="tree">
            <a data-rune="out{i}"><img src="/out{i}"><span>Old {i}</span></a>
            <a data-rune="in{i}"><img src="/in{i}"><span>New {i}</span></a></div>'''
                       for i in (1, 2, 3))
        notes = ''.join(f'<p data-rune-note="in{i}"><strong data-rune-condition>vs {i}</strong></p>'
                        for i in (3, 1, 2))
        root = html.fromstring(f'''<section id="build">
            <section id="items"></section><section id="swaps"></section>
            <section id="runes"><h4>Situational runes</h4>
              <section data-rune-swap="tree">
                <h5>Primary tree swap<span>All 3 slots</span></h5>{tree}
                <h6>Required minor rune swap</h6>
                <div data-rune-change="minor">
                  <a data-rune="a"><img src="/a"><span>A</span></a>
                  <a data-rune="b"><img src="/b"><span>B</span></a>
                </div>{notes}
              </section></section><section id="spells"></section></section>''')
        options = build_options(root, '')['runes']
        self.assertEqual([x['condition'] for x in options], [
            'Primary tree (1/3) · vs 1', 'Primary tree (2/3) · vs 2',
            'Primary tree (3/3) · vs 3', 'Primary tree swap · Required minor rune swap',
        ])
        root.xpath('//*[@data-rune-note]')[0].drop_tree()
        with self.assertRaises(ValueError):
            build_options(root, '')

    def test_dashboard_only_expert_selected_runes_and_core_order(self):
        root = html.fromstring("""<section id="build">
          <div id="quick-pro-panel" data-build="pro">
            <section id="runes">
              <div class="rune-column"><a class="build-pick"><img src="/key"><span><small>Keystone</small>Key</span></a>
                <a data-selected="true" aria-label="First, selected"><img src="/first"></a>
                <a aria-label="Not selected"><img src="/unused"></a>
                <a data-selected="true" aria-label="Second, selected"><img src="/second"></a>
                <a data-selected="true" aria-label="Third, selected"><img src="/third"></a>
              </div><div class="rune-column"><a data-selected="true" aria-label="Minor, selected"><img src="/minor"></a></div>
            </section>
            <details id="spells"><summary><span class="build-pick"><img src="/flash">Flash</span>
              <span class="build-pick"><img src="/smite">Smite</span></summary></details>
            <div id="items"><a class="build-pick"><img src="/start"><span><small>Start</small>Start item</span></a>
              <a class="build-pick"><img src="/boots"><span><small>Boots</small>Boots item</span></a></div>
            <ol aria-label="Core items in purchase order">
              <li><a><img src="/a"><span>A</span></a></li>
              <li><a><img src="/b"><span>B</span></a></li>
              <li><a><img src="/c"><span>C</span></a></li></ol>
            <div class="late-choices"><section><a href="/items/d"><img src="/d">D</a><a href="/items/alt"><img src="/alt">Alternative</a></section>
              <section><a href="/items/e"><img src="/e">E</a></section></div>
          </div>
          <div id="quick-rates-panel" data-build="rates"><a data-selected="true"><img src="/not-expert">Different</a></div>
          <section id="swaps"><details data-option="alt"><summary><span class="swap-pair">
              <span data-out="d"><img src="/d"></span><span data-in="alt"><img src="/alt"></span>
              <span>Alternative<small>for D</small></span></span><span class="swap-when">Armor</span>
            </summary></details></section>
        </section>""")
        result = build_options(root, '')
        self.assertEqual([x['name'] for x in result['runes']], ['Key','First','Second','Third','Minor'])
        self.assertEqual([x['name'] for x in result['items']], ['Start item','Boots item','A','B','C','D','E','Alternative'])
        self.assertEqual(result['items'][-1]['replaces'], 'D')
        self.assertEqual(result['items'][-1]['condition'], 'Armor')
