"""Regression checks for the generated site, independent of the live guides."""

import unittest

from lxml import html

from verify_rendered import verify_home, verify_option, verify_position_tiers


class RenderedTests(unittest.TestCase):
    def test_position_tiers_require_each_source_for_the_correct_role(self):
        page = html.fromstring('''<main>
            <section data-position="baron"><h2><span class="position-tiers">
              <span data-tier-source="fire" data-tier="s-plus">Fire <strong>S+</strong></span>
              <span data-tier-source="guides" data-tier="a">Guides <strong>A</strong></span>
            </span></h2></section>
            <section data-position="jungle"><h2><span class="position-tiers">
              <span data-tier-source="fire" data-tier="s">Fire <strong>S</strong></span>
              <span data-tier-source="guides" data-tier="unrated">Guides <strong>未評級</strong></span>
            </span></h2></section>
            <section data-position="unknown"><h2>未標位置</h2></section></main>''')
        fire, guides = {'baron': 'S+', 'jungle': 'S'}, {'baron': 'A'}
        verify_position_tiers(page, 'ambessa', fire, guides)
        with self.assertRaisesRegex(ValueError, 'ambessa/baron tiers'):
            verify_position_tiers(page, 'ambessa', {'baron': 'S', 'jungle': 'S+'}, guides)
        page.xpath('.//*[@data-tier-source="guides"]')[-1].drop_tree()
        with self.assertRaisesRegex(ValueError, 'ambessa/jungle tiers'):
            verify_position_tiers(page, 'ambessa', fire, guides)

    def test_early_item_has_a_visible_condition_and_one_icon(self):
        entry = dict(group='Situational Items', name='Executioner', image='early.png',
                     condition='Healing', buildEarly=True)
        option = html.fromstring('''<li><span>
            <img src="early.png" alt="Executioner" title="Executioner"></span>
            <strong>Healing · Build early</strong></li>''')
        verify_option('Guides', entry, option)
        option.find('strong').set('hidden', '')
        with self.assertRaisesRegex(ValueError, 'hidden'):
            verify_option('Guides', entry, option)
        del option.find('strong').attrib['hidden']
        option.find('span').append(html.fromstring('<img src="extra.png">'))
        with self.assertRaisesRegex(ValueError, 'icons'):
            verify_option('Guides', entry, option)

    def test_situational_spell_preserves_combined_tooltip(self):
        entry = dict(group='Situational Spells', name='Barrier', image='barrier.png',
                     replaces='Ignite', condition='vs burst')
        option = html.fromstring('''<li title="Ignite → Barrier · vs burst">
            <img src="barrier.png" alt="Ignite → Barrier · vs burst"></li>''')
        verify_option('Fire', entry, option)
        option.set('title', 'Barrier')
        with self.assertRaisesRegex(ValueError, 'tooltips'):
            verify_option('Fire', entry, option)

    def test_swap_icons_keep_original_first_and_names_on_hover(self):
        entry = dict(name='New', image='new.png', replaces='Old', replacesImage='old.png',
                     condition='vs AP')
        option = html.fromstring('''<li><span><img src="old.png" alt="Old" title="Old">
            <span>→</span><img src="new.png" alt="New" title="New"></span><strong>vs AP</strong></li>''')
        verify_option('Fire', entry, option)
        original = option.find('.//img')
        original.set('title', 'New')
        with self.assertRaisesRegex(ValueError, 'tooltips'):
            verify_option('Fire', entry, option)
        original.set('title', 'Old')
        original.set('src', 'new.png')
        with self.assertRaisesRegex(ValueError, 'icons'):
            verify_option('Fire', entry, option)

    def test_same_link_in_wrong_tier_or_wrong_patch(self):
        tiers = dict(entries=[dict(id='ambessa', role='Baron', tier='S+')], unrated=[])
        versions = [('Fire', '評級', '7.3h'), ('Fire', '對戰', '7.3h'),
                    ('Guides', '評級', '7.3g'), ('Guides', '對戰', '7.3g')]
        page = html.fromstring('''<main>
            <section class="tier-row"><h2><span>S+</span></h2>
              <li class="tier-card" data-role="baron">
                <a href="champions/ambessa/index.html?role=baron">Ambessa</a></li>
            </section>
            <dl class="catalog-versions">
              <div><dt>Fire</dt><dd><span>評級、對戰 <strong>7.3h</strong></span></dd></div>
              <div><dt>Guides</dt><dd><span>評級、對戰 <strong>7.3g</strong></span></dd></div>
            </dl></main>''')
        verify_home(page, tiers, versions)
        page.find('.//h2/span').text = 'S'
        with self.assertRaisesRegex(ValueError, 'Tier'):
            verify_home(page, tiers, versions)
        page.find('.//h2/span').text = 'S+'
        page.xpath('.//strong')[-1].text = '7.3h'
        with self.assertRaisesRegex(ValueError, 'Patch'):
            verify_home(page, tiers, versions)
