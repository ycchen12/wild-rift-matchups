"""Regression fixtures for the Fire HTML structures that affect visibility and roles."""

import unittest

from lxml import html

from fire_source import parse_guide, quick_skill_order, recommendations


class FireSourceTests(unittest.TestCase):
    def test_quick_priority_uses_icon_rows_and_checks_mobile_copy(self):
        quick = '''<div class="skills-mod__quick__order">
            <img src="/c.png" alt="Third"><img src="/a.png" alt="First">
            <img src="https://www.mobafire.com/b.png" alt="Second"></div>'''
        skills = html.fromstring(f'''<div class="skills-counters-block">
            {quick}
            <ul data-row="2"><li><img src="https://www.mobafire.com/b.png"></li></ul>
            <ul data-row="1"><li><img src="/a.png"></li><li level="1" class="lit"></li></ul>
            <ul data-row="3"><li><img src="/c.png"></li></ul>
            <ul data-row="4"><li><img src="/ultimate.png"></li></ul>
            {quick}</div>''')
        self.assertEqual(quick_skill_order([skills]), [
            {'slot': 3, 'name': 'Third', 'image': 'https://www.wildriftfire.com/c.png'},
            {'slot': 1, 'name': 'First', 'image': 'https://www.wildriftfire.com/a.png'},
            {'slot': 2, 'name': 'Second', 'image': 'https://www.mobafire.com/b.png'},
        ])
        desktop, mobile = skills.find_class('skills-mod__quick__order')
        mobile.find('img').set('alt', 'Different')
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            quick_skill_order([skills])
        mobile.drop_tree()
        for src in ('/unknown.png', '/a.png', '/ultimate.png'):
            with self.subTest(src=src), self.assertRaises(ValueError):
                desktop.find('img').set('src', src)
                quick_skill_order([skills])
        desktop.drop_tree()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            quick_skill_order([skills])

    def test_hide_enchant_slot_only_and_ignore_duo_note(self):
        items = html.fromstring('''<div class="wf-champion__data__items">
            <div class="section final">
                <span class="heading">Final Build <span>Role Quest</span></span>
                <div class="ico-holder"><div class="img-bg">
                  <img src="/images/items/stridebreaker.png"></div>
                  <div class="name">Stridebreaker</div></div>
                <div class="ico-holder"><div class="img-bg enchant ajax-tooltip">
                  <img src="/images/items/goredrinker.png"></div>
                  <div class="name">Goredrinker</div></div>
            </div></div>''')
        self.assertEqual(recommendations([items])['items'], [{
            'name': 'Stridebreaker', 'group': 'Final Build',
            'image': 'https://www.wildriftfire.com/images/items/stridebreaker.png'
        }])

    def test_swap_order_and_condition(self):
        runes = html.fromstring('''<div>
            <h2>Situational Runes</h2>
            <div class="section situation"><span class="situation">vs AP</span>
                <div class="ico-holder"><img src="/old.png"><div class="name">Old</div></div>
                <div class="ico-holder"><img src="/new.png"><div class="name">New</div></div>
            </div></div>''')
        self.assertEqual(recommendations([runes])['runes'], [{
            'name': 'New', 'replaces': 'Old', 'condition': 'vs AP',
            'group': 'Situational Runes', 'image': 'https://www.wildriftfire.com/new.png',
            'replacesImage': 'https://www.wildriftfire.com/old.png'
        }])
        runes.find_class('ico-holder')[0].drop_tree()
        with self.assertRaises(ValueError):
            recommendations([runes])

    def test_role_sections_are_matched_by_guide_id(self):
        root = html.fromstring('''<main>
            <span data-guide-id="2"><img src="/lanes/white-jungle.png"></span>
            <span data-guide-id="1"><img src="/lanes/white-solo.png"></span>
            <div class="wf-champion__data__items" data-guide-id="1"></div>
            <div class="wf-champion__data__items" data-guide-id="2"></div>
        </main>''')
        guides = {key[1]: blocks[0].get('data-guide-id') for key, blocks in parse_guide(root, 'ambessa')}
        self.assertEqual(guides, {'baron': '1', 'jungle': '2'})
        root.find('span').drop_tree()
        with self.assertRaises(ValueError):
            list(parse_guide(root, 'ambessa'))
