"""Advisory diagnostics must preserve ordinary validation and rendered context."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from benchmark import tokens_per_success
from benchmark_scale import measure
from fixture_helpers import SCRIPT, run_router, write_fixture


class AuditTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.page = write_fixture(self.root, 'wiki/a.md',
                                  '# Build\nCompile.\n## Steps\nE_BUILD\n# Test\nRUN_TESTS\n')
        write_fixture(self.root, 'wiki/README.md', '# Index\n')
        write_fixture(self.root, 'AGENTS.md', '`guide` `other` `audit`\n')
        self.source = {'path': 'wiki/a.md', 'heading': 'Build'}
        self.topics = {'guide': {'sources': [self.source]}}
        self.config = {'topics': self.topics}

    def cli(self, *args):
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps(self.config))
        return run_router(SCRIPT, *args, overrides={'AI_CONTEXT_ROOT': str(self.root)})

    def test_section_union_across_topics(self):
        check = self.cli('check')
        audit = self.cli('audit')
        self.assertEqual((check.returncode, audit.returncode), (0, 0))
        self.assertIn("wiki/a.md:5: uncovered heading 'Test'", audit.stdout)
        self.assertNotIn('Steps', audit.stdout)
        self.assertNotIn('uncovered', check.stdout)
        self.assertIn(' B remaining', audit.stdout)
        for source in [dict(self.source, path='./wiki/a.md', heading='Test'), {'path': 'wiki/a.md'}]:
            self.topics['other'] = {'sources': [source]}
            audit = self.cli('audit')
            self.assertEqual(audit.returncode, 0, audit.stdout)
            self.assertNotIn('uncovered', audit.stdout)
        self.topics['guide']['required'] = ['RUN_TESTS']
        self.assertEqual(self.cli('audit').returncode, 1)

    def test_section_union_respects_filesystem_case(self):
        alias = self.page.with_name('A.md')
        shared = alias.exists()
        if not shared:
            alias.write_bytes(self.page.read_bytes())
        self.topics['other'] = {'sources': [dict(self.source, path='wiki/A.md', heading='Test')]}
        report = self.cli('audit')
        self.assertEqual(report.returncode, 0, report.stdout)
        self.assertEqual(report.stdout.count('headings covered'), 1 if shared else 2)
        self.assertEqual(report.stdout.count('uncovered heading'), 0 if shared else 3)

    def test_exceptions_are_case_sensitive_and_include_unused_patterns(self):
        write_fixture(self.root, 'wiki/notes/team/run.md', 'Run.')
        self.config['unrouted'] = {'./wiki/notes/*.md': 'Human', 'wiki/notes/team/*': 'Team',
                                   'wiki/NOTES/*': 'Old'}
        report = self.cli('audit')
        self.assertEqual(report.returncode, 0, report.stdout)
        self.assertEqual(report.stdout.count('wiki/notes/team/run.md'), 2)
        self.assertIn("'wiki/NOTES/*': 0 matches", report.stdout)
        self.assertIn("'./wiki/notes/*.md': 1 match", report.stdout)

    def test_dates_status_and_shared_description_are_advisory(self):
        self.page.write_text('---\ndescription: Guide\nowner: "Web Team"\nstatus: deprecated\n'
                             'review_after: 2001-02-01\nlast_verified: 2020-02-31\nsuperseded_by: new.md\n'
                             '# Hidden\n---\n# Build\nDo it.\n# Test\nCheck.\n', encoding='utf-8')
        self.config['stripFrontmatter'] = True
        self.topics['other'] = {'sources': [dict(self.source, heading='Test')]}
        report = self.cli('audit')
        self.assertEqual(report.returncode, 0, report.stdout)
        self.assertEqual(report.stdout.count('review overdue'), 1)
        for hint in ['owner: Web Team', 'status=deprecated', 'superseded by new.md', 'last_verified: expected',
                     'stripped frontmatter', 'same description: guide, other']:
            self.assertIn(hint, report.stdout)
        self.assertNotIn('deprecated', self.cli('check').stdout)
        self.assertIn('Do it.', self.cli('guide').stdout)

    def test_find_evidence_preserves_literal_lookup_and_excludes_archive(self):
        self.page.write_text('# Build\nE_RATE\n## Recovery\nE_RATE: Retry.\n# Archive\nE_RATE\n', encoding='utf-8')
        result = self.cli('--find', 'E_RATE', '--explain')
        self.assertEqual(result.stdout, self.cli('--find', 'E_RATE').stdout)
        size = len(self.cli('guide').stdout.replace('\n', os.linesep).encode())
        self.assertIn(f'{size} B standalone, 2 matching lines', result.stderr)
        self.assertIn('wiki/a.md:4  Recovery', result.stderr)
        self.assertNotIn('Archive', result.stderr)
        self.assertEqual(self.cli('--find', 'e_rate', '--explain').stdout, '')
        self.topics['other'] = {'sources': [{'path': 'missing'}]}
        failed = self.cli('--find', 'E_RATE', '--explain')
        self.assertEqual((failed.returncode, failed.stdout), (1, ''))
        self.assertNotIn('matching lines', failed.stderr)

    def test_nfc_and_identifier_boost_only_affect_recommendations(self):
        self.page.write_text('# Build\nCafe\u0301 E_RATE\n# Test\ne_rate\n', encoding='utf-8')
        self.topics['other'] = {'description': 'e_rate', 'sources': [dict(self.source, heading='Test')]}
        self.assertEqual(self.cli('--find', 'Café').stdout, '')
        self.assertIn('guide', self.cli('--suggest', 'Café').stdout)
        result = self.cli('--suggest', 'E_RATE', '--explain')
        self.assertTrue(result.stdout.startswith('guide '), result.stdout)
        self.assertIn('identifier: e_rate', result.stderr)
        self.assertIn('Cafe\u0301', self.cli('guide').stdout)

    def test_identifier_boundaries_and_uppercase_keywords(self):
        self.page.write_text('# Build\n修復E_RATE失敗\nOR\n# Test\ne_rate\n', encoding='utf-8')
        self.topics['other'] = {'description': 'e_rate', 'sources': [dict(self.source, heading='Test')]}
        for query in ('修復E_RATE失敗', 'SQL OR'):
            result = self.cli('--suggest', query, '--explain')
            self.assertTrue(result.stdout.startswith('guide '), result.stdout)
            self.assertIn('identifier:', result.stderr)

    def test_pack_charges_only_final_owner_and_budgets_stdout(self):
        self.topics['other'] = {'sources': [{'path': 'wiki/a.md'}]}
        size = len(self.cli('other').stdout.encode())
        result = self.cli('--pack', 'guide', 'other', '--budget', str(size), '--explain')
        self.assertEqual(result.stdout, self.cli('other').stdout)
        self.assertIn('0 B (covered by other #2)', result.stderr)
        self.assertIn(f'lines 1-6  {size-1} B', result.stderr)
        self.assertIn('final newline: 1 B', result.stderr)
        failed = self.cli('--pack', 'guide', 'other', '--budget', str(size-1), '--explain')
        self.assertEqual((failed.returncode, failed.stdout), (1, ''))
        self.assertIn('covered by other', failed.stderr)

    def test_fence_diagnostics_use_render_order(self):
        self.page.write_text('# Build\n```sh\necho ok\n', encoding='utf-8')
        write_fixture(self.root, 'wiki/b.md', '\ufeff# Deploy\nRun.\n')
        self.topics['other'] = {'sources': [{'path': 'wiki/b.md'}]}
        packed = self.cli('--pack', 'guide', 'other', '--explain')
        self.assertIn('wiki/a.md:2: open fence before wiki/b.md', packed.stderr)
        self.assertIn('BOM after source marker', packed.stderr)
        self.assertNotIn('open fence', self.cli('--pack', 'other', 'guide', '--explain').stderr)
        self.assertEqual(packed.stdout, self.cli('--pack', 'guide', 'other').stdout)

    def test_scale_fixture_and_cost_accounting(self):
        result = measure(3, 1)
        self.assertGreater(result['nested_bytes'], result['root_bytes'])
        self.assertEqual(tokens_per_success([10, 15, 25], 2), 25)
        self.assertIsNone(tokens_per_success([10, None], 1))
        self.assertIsNone(tokens_per_success([10], 0))

    def test_existing_command_names_still_load(self):
        self.topics['audit'] = self.topics['guide']
        self.assertEqual(self.cli('audit').stdout, self.cli('guide').stdout)
        self.assertEqual(self.cli('--find', '--explain').returncode, 0)


if __name__ == '__main__':
    unittest.main()
