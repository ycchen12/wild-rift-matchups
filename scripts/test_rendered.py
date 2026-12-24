"""Regression checks for the generated site, independent of the live guides."""

import unittest

from lxml import html

from verify_rendered import (DRAFT_ROLES, verify_draft_links, verify_draft_role, verify_home, verify_option,
                             verify_profile, verify_source_tiers, verify_start_roles, verify_traits)


class RenderedTests(unittest.TestCase):
    def test_draft_links_require_each_lane_and_its_destination_once(self):
        roles = [('baron', '上路'), ('jungle', '打野'), ('mid', '中路'), ('duo', '雙人路'), ('support', '輔助')]
        links = ['<a href="draft/index.html">模擬選角</a>']
        links += [f'<a data-draft-role="{role}" href="draft/index.html?role={role}"><span>{label}</span></a>'
                  for role, label in roles]
        markup = '<nav class="draft-feature">' + ''.join(links) + '</nav>'
        verify_draft_links(html.fromstring(markup))
        for before, after in [('上路', '中路'), ('?role=mid', '?role=duo'), (links[0], ''),
                              (links[1], ''), (links[2], links[2] * 2)]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                verify_draft_links(html.fromstring(markup.replace(before, after)))

    def test_draft_role_selector_requires_placeholder_and_five_lanes(self):
        markup = '''<div id="allies"><div class="self-slot"><select id="my-role">
            <option value="" disabled>我的位置</option>
            <option value="baron">上路</option><option value="jungle">打野</option>
            <option value="mid">中路</option><option value="duo">雙人路</option>
            <option value="support">輔助</option></select></div></div>'''
        verify_draft_role(html.fromstring(markup))
        lanes = '<option value="mid">中路</option><option value="duo">雙人路</option>'
        swapped = '<option value="duo">雙人路</option><option value="mid">中路</option>'
        with self.assertRaises(ValueError):
            verify_draft_role(html.fromstring(markup.replace(lanes, swapped)))
        for before, after in [('disabled', ''), ('self-slot', 'ally'), ('輔助', '中路'),
                              ('<option value="mid">中路</option>', ''), ('value="duo"', 'value="baron"'),
                              ('</select>', '</select><select id="my-role"></select>')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                verify_draft_role(html.fromstring(markup.replace(before, after)))

    def test_traits_match_source_and_all_three_languages(self):
        record = {'sourceUrl': '/guide',
                  'strengths': {'zh-Hant': '爆發高', 'zh-Hans': '爆发高', 'en': 'High burst'},
                  'weaknesses': {'zh-Hant': '怕控場', 'zh-Hans': '怕控制', 'en': 'Vulnerable to control'}}
        markup = '''<section><div class="matchup-panels"></div><div class="guide-traits">
            <a class="trait-source" href="/guide#strengths-weaknesses"></a>
            <div data-trait="strengths"><p data-hans-text="爆发高" data-en-text="High burst">爆發高</p></div>
            <div data-trait="weaknesses"><p data-hans-text="怕控制" data-en-text="Vulnerable to control">怕控場</p></div>
            </div><div class="build-compare"></div></section>'''
        verify_traits(html.fromstring(markup), 'example', record)
        verify_traits(html.fromstring('<section/>'), 'without guide', None)
        for index in (0, 2):
            reordered = html.fromstring(markup)
            traits = reordered[1]
            reordered.remove(traits)
            reordered.insert(index, traits)
            with self.assertRaisesRegex(ValueError, 'section order'):
                verify_traits(reordered, 'example', record)
        for before, after in [('/guide#', '/wrong#'), ('爆發高', '怕控場'), ('爆发高', ''),
                              ('High burst', 'Other'), ('data-trait="weaknesses"', '')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                verify_traits(html.fromstring(markup.replace(before, after)), 'example', record)

    def test_both_start_role_groups_require_all_five_matching_icons_and_labels(self):
        buttons = [f'<button type="button" data-start-role="{role}">'
                   f'<img src="../assets/roles/{role}.png" alt="">{name}</button>'
                   for role, name in DRAFT_ROLES.items()]
        group = ''.join(buttons)
        markup = '<section id="start-roles">{}</section><dialog id="role-prompt">{}</dialog>'
        verify_start_roles(html.fromstring(markup.format(group, group)))
        for before, after in [(buttons[0], ''), (buttons[1], buttons[1] * 2), ('中路', '打野'),
                              ('baron.png', 'mid.png'), ('data-start-role="duo"', 'data-start-role="mid"')]:
            changed = group.replace(before, after)
            for groups in [(changed, group), (group, changed)]:
                with self.subTest(before=before), self.assertRaises(ValueError):
                    verify_start_roles(html.fromstring(markup.format(*groups)))

    def test_skill_order_matches_priorities_icons_slots_and_tooltips(self):
        record = dict(sourceUrl='/guide', items=[], spells=[], runes=[], skillOrder=[
            dict(slot=1, name='Sweep', image='sweep.png'),
            dict(slot=3, name='Dash', image='dash.png'),
            dict(slot=2, name='Shield', image='shield.png'),
        ])
        markup = '''<div class="build-profile">
            <div class="build-category skill-order"><h4>Skill Order</h4>
              <ol aria-label="技能點滿優先順序">
                <li title="Sweep"><img class="build-icon" alt="Sweep" src="sweep.png"><span class="skill-slot">1</span></li>
                <li title="Dash"><img class="build-icon" alt="Dash" src="dash.png"><span class="skill-slot">3</span></li>
                <li title="Shield"><img class="build-icon" alt="Shield" src="shield.png"><span class="skill-slot">2</span></li>
              </ol></div>
            <div class="build-category"><h4>Item Build</h4><a href="/guide"></a></div>
            <div class="build-category"><h4>Spells &amp; Runes</h4></div></div>'''
        verify_profile('Example', record, html.fromstring(markup))
        for before, after in [
            ('>3</span>', '>2</span>'), ('dash.png', 'sweep.png'),
            ('alt="Dash"', 'alt="Shield"'), ('title="Dash"', 'title="Sweep"'),
            ('</ol>', '</ol><ol></ol>'), ('<h4>Skill Order</h4>', ''),
        ]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                verify_profile('Example', record, html.fromstring(markup.replace(before, after)))
        profile = html.fromstring(markup)
        order = profile.find('.//ol')
        order.append(order[0])
        with self.assertRaisesRegex(ValueError, 'Skill Order #1 slot'):
            verify_profile('Example', record, profile)

    def test_source_tiers_match_each_guide_and_role_once(self):
        page = html.fromstring('''<main><div class="detail-sources">
            <span class="detail-source" data-tier-source="fire">
              <a class="source-link" href="/fire"><span class="source-link-label">Wild Rift Fire</span></a>
              <span class="source-grades">
                <span class="source-tier" data-tier-role="baron" data-tier="s-plus"><strong>S+</strong></span>
                <span class="source-tier" data-tier-role="jungle" data-tier="s"><strong>S</strong></span>
              </span>
            </span>
            <span class="detail-source" data-tier-source="guides">
              <a class="source-link" data-guide-role="baron" href="/baron">
                <span class="source-link-label"><span>Wild Rift </span>Guides</span></a>
              <span class="source-tier" data-tier-role="baron" data-tier="a"><strong>A</strong></span>
            </span>
            <span class="detail-source" data-tier-source="guides">
              <span class="source-label">Wild Rift Guides</span>
              <span class="source-tier" data-tier-role="jungle" data-tier="unrated"><strong>未評級</strong></span>
            </span></div>
            <section data-position="baron"></section><section data-position="jungle"></section>
            <section data-position="jungle"></section><section data-position="unknown"></section></main>''')
        args = ('example', {'baron': 'S+', 'jungle': 'S'}, {'baron': 'A'},
                {(None, '/fire'), ('baron', '/baron')})
        verify_source_tiers(page, *args)
        for selector, attr, wrong in [
            ('//*[@data-tier="s"]', 'data-tier', 's-plus'),
            ('//*[@data-tier="a"]', 'data-tier-role', 'jungle'),
            ('//*[@data-tier="s-plus"]', 'data-tier-role', 'jungle'),
            ('//*[@data-guide-role]', 'href', '/jungle'),
            ('//*[@data-tier-source="fire"]', 'data-tier-source', 'guides'),
        ]:
            with self.subTest(selector=selector, attr=attr):
                node, = page.xpath(selector)
                original = node.get(attr)
                node.set(attr, wrong)
                with self.assertRaises(ValueError):
                    verify_source_tiers(page, *args)
                node.set(attr, original)
        # Both links still exist, but the Guides link is beside the wrong grade.
        linked, unlinked = page.xpath('//*[@data-tier-source="guides"]')
        unlinked.append(linked[0])
        with self.assertRaises(ValueError):
            verify_source_tiers(page, *args)
        linked.insert(0, unlinked[-1])
        page.xpath('//*[@data-tier="unrated"]')[0].drop_tree()
        with self.assertRaisesRegex(ValueError, 'badge count'):
            verify_source_tiers(page, *args)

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

    def test_home_tier_and_rating_sources_in_one_paragraph(self):
        tiers = dict(entries=[dict(id='ambessa', role='Baron', tier='S+')], unrated=[])
        page = html.fromstring('''<main>
            <div class="catalog-intro">
              <h1>英雄分級表</h1>
              <p data-hans-text="Wild Rift Fire 和 Wild Rift Guides"
                 data-en-text="Wild Rift Fire and Wild Rift Guides">Wild Rift Fire 與 Wild Rift Guides</p>
            </div>
            <section class="tier-row"><h2><span>S+</span></h2>
              <li class="tier-card" data-role="baron">
                <a href="champions/ambessa/index.html?role=baron">Ambessa</a></li>
            </section></main>''')
        verify_home(page, tiers)
        page.find('.//h2/span').text = 'S'
        with self.assertRaisesRegex(ValueError, 'Tier'):
            verify_home(page, tiers)
        page.find('.//h2/span').text = 'S+'
        page.find('.//p').set('data-en-text', 'Wild Rift Fire')
        with self.assertRaisesRegex(ValueError, 'Wild Rift Guides'):
            verify_home(page, tiers)
        page.find('.//div').append(html.fromstring('<dl class="catalog-versions"></dl>'))
        with self.assertRaisesRegex(ValueError, 'Tier list introduction'):
            verify_home(page, tiers)
