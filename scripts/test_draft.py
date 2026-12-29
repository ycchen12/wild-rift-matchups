"""Draft relationships must preserve role and form boundaries."""

import unittest

from draft_data import draft_data


class DraftTests(unittest.TestCase):
    def test_neutral_claims_are_shared_but_specific_forms_are_isolated(self):
        build = {'fire': [{}]}
        champions = {
            'kayn': dict(name='Kayn', zh='慨影', positions=[
                dict(role='jungle', label='打野（Shadow Assassin）', builds=build,
                     counters=[dict(slug='galio', sources=['guides'])]),
                dict(role='jungle', label='打野（Rhaast）', builds=build),
                dict(role='jungle', label='打野（形態未標）',
                     counters=[dict(slug='galio'), dict(slug='galio')]),
            ]),
            'galio': dict(name='Galio', zh='加里歐', positions=[
                dict(role='mid', label='中路', builds=build,
                     synergies=[dict(slug='kayn', role='jungle', label='打野／Shadow Assassin')]),
            ]),
        }
        data = draft_data(champions, {('kayn', 'jungle'): {'guides': 'A'},
                                      ('kayn', 'jungle', 'Rhaast'): {'fire': 'A'},
                                      ('kayn', 'jungle', 'Shadow Assassin'): {'fire': 'B'}})
        self.assertEqual(data['champions']['kayn']['roles'], ['jungle'])
        blue, red, _ = data['profiles']
        self.assertEqual(blue['tiers'], {'guides': 'A', 'fire': 'B'})
        self.assertEqual(red['tiers'], {'guides': 'A', 'fire': 'A'})
        self.assertEqual(blue['counters'], {'galio': ['fire', 'guides']})
        self.assertEqual(red['counters'], {'galio': ['fire']})
        self.assertEqual(blue['synergies'], {'galio': ['fire']})
        self.assertEqual(red['synergies'], {})

    def test_reverse_synergy_requires_a_known_target_lane(self):
        build = {'guides': [{}]}
        champions = {
            'a': dict(name='A', zh='甲', positions=[
                dict(role='mid', label='中路', builds=build, synergies=[
                    dict(slug='b', role=None, linkRole='support', sources=['guides']),
                    dict(slug='b', role=None, label=None),
                ]),
            ]),
            'b': dict(name='B', zh='乙', positions=[
                dict(role='mid', label='中路', builds=build),
                dict(role='support', label='輔助', builds=build),
            ]),
        }
        a, mid, support = draft_data(champions, {})['profiles']
        self.assertEqual(a['synergies'], {'b': ['fire', 'guides']})
        self.assertEqual(mid['synergies'], {})
        self.assertEqual(support['synergies'], {'a': ['guides']})
