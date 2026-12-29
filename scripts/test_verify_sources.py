"""Check that only a complete, matching audit passes the deployment gate."""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import verify_sources as audit


class AuditTests(unittest.TestCase):
    def test_match_then_reordered_options(self):
        report = audit.Report()
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            summary = Path(directory) / 'summary'
            with patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)):
                report.check('Fire/ambessa/baron/items', ['A', 'B'], ['A', 'B'])
                self.assertEqual(report.finish(), 0)
                report.check('Fire/ambessa/baron/items', ['A', 'B'], ['B', 'A'])
                self.assertEqual(report.finish(), 1)
                text = summary.read_text()
                self.assertIn('Fire/ambessa/baron/items', text)
                self.assertIn('#1', text)
                self.assertIn('#2', text)

    def test_source_unavailable_after_retries(self):
        with patch.object(audit, 'build_opener') as opener, patch('time.sleep') as delay:
            opener.return_value.open.side_effect = TimeoutError('Offline')
            report = audit.Report()
            report.check('Fire/data', 1, 1)
            self.assertFalse(audit.fetch_pages([audit.GUIDES_MAP], report))
            self.assertEqual(opener.return_value.open.call_count, 3)
            self.assertEqual(delay.call_count, 2)
            self.assertIn(audit.GUIDES_MAP, report.errors[0])
            with patch.dict(os.environ, GITHUB_STEP_SUMMARY=''), redirect_stdout(StringIO()):
                self.assertEqual(report.finish(), 1)

    def test_reject_external_url_and_empty_sitemap(self):
        with self.assertRaises(ValueError):
            audit.fetch('https://example.org/guide/ambessa')
        with self.assertRaises(ValueError):
            audit.sitemap('<urlset/>', audit.FIRE_PAGE)

    def test_hide_rule_must_still_apply(self):
        pages = {'Fire/ambessa': '<link href="/css/merged.header.abc.css">'}
        report = audit.Report()
        with patch.object(audit, 'fetch', return_value='.item-builds-mod .ico-holder:has(>.img-bg.enchant){display:none}'):
            audit.verify_css(pages, report)
        self.assertEqual(report.comparisons, 1)
        self.assertFalse(report.changes)
        with patch.object(audit, 'fetch', return_value='.enchant{display:block}'):
            audit.verify_css(pages, report)
        self.assertTrue(report.changes)

    def test_multiple_kayn_forms_on_homepage(self):
        page = """<h1><span class="patch">Patch 7.3i</span></h1>
            <div class="tier a"><a href="/guide/kayn" data-role="Jungle" data-guide-id="177"><span>Kayn - Rhaast</span></a></div>
            <div class="tier b"><a href="/guide/kayn" data-role="Jungle" data-guide-id="176"><span>Kayn - Shadow Assassin</span></a></div>"""
        snapshot = dict(source=audit.TIERS, patch='7.3i', tiers=['A', 'B'],
                        entries=[dict(id='kayn', role='Jungle', tier='A', form='Rhaast'),
                                 dict(id='kayn', role='Jungle', tier='B', form='Shadow Assassin')], unrated=[])
        champions = [dict(slug='kayn', roles=['jungle'])]
        report = audit.Report()
        audit.verify_tiers(page, snapshot, champions, report.check)
        self.assertFalse(report.changes)
        audit.verify_tiers(page.replace('tier b', 'tier a', 1), snapshot, champions, report.check)
        self.assertTrue(report.changes)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            audit.verify_tiers(page.replace('Shadow Assassin', 'Rhaast'), snapshot, champions, report.check)
