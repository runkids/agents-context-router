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

    def test_heading_only_topic_hint_uses_all_selected_sources(self):
        self.topics['guide']['sources'] = [{'path': 'wiki/a.md'}]
        self.page.write_text('\ufeff# Build\n\n  ## Steps\n', encoding='utf-8')
        hint = 'guide: only headings'
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stderr)
        self.assertIn(hint, audit.stdout)
        self.assertNotIn(hint, self.cli('check').stdout)
        self.topics['guide']['sources'] = [self.source]
        self.page.write_text('# Build\n## Steps\n# Test\nRun.\n')
        self.assertIn(hint, self.cli('audit').stdout)
        self.topics['guide']['sources'].append(dict(self.source, heading='Test'))
        self.assertNotIn(hint, self.cli('audit').stdout)
        self.topics['guide']['sources'] = [{'path': 'wiki/a.md'}]
        for text in ('Go.', '#hashtag', '    # shell comment'):
            self.page.write_text(text)
            self.assertNotIn(hint, self.cli('audit').stdout)

    def test_kernel_hint_uses_configured_path_and_preserves_packed_bytes(self):
        self.topics['guide']['sources'].append({'path': './AGENTS.md'})
        hint = 'configured kernel'
        self.assertIn(hint, self.cli('audit').stdout)
        self.assertNotIn(hint, self.cli('check').stdout)
        self.config['rootInstructions'] = 'missing.md'
        self.assertEqual(self.cli('--pack', 'guide', '--explain').returncode, 0)
        self.config['rootInstructions'] = 'rules.md'
        write_fixture(self.root, 'rules.md', '# Rules\n`guide`\n')
        self.assertNotIn(hint, self.cli('audit').stdout)
        self.topics['guide']['sources'].append({'path': './rules.md', 'heading': 'Rules'})
        self.assertIn('guide: ./rules.md', self.cli('audit').stdout)
        plain = self.cli('--pack', 'guide')
        self.assertNotIn(hint, plain.stderr)
        report = self.cli('--pack', 'guide', '--explain')
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(report.stdout, plain.stdout)
        self.assertIn('# Rules', report.stdout)
        self.assertIn(hint, report.stderr)
        self.assertIn(hint, self.cli('--pack', 'guide', '--budget', '1', '--explain').stderr)

    def test_kernel_hint_agrees_for_hard_links(self):
        os.link(self.root / 'AGENTS.md', self.root / 'alias.md')
        self.topics['guide']['sources'].append({'path': 'alias.md'})
        self.assertIn('configured kernel', self.cli('audit').stdout)
        self.assertIn('configured kernel', self.cli('--pack', 'guide', '--explain').stderr)

    def test_root_link_to_override_does_not_shadow_itself(self):
        root = self.root / 'AGENTS.md'
        override = write_fixture(self.root, 'AGENTS.override.md', '`guide`')
        root.unlink()
        try:
            root.symlink_to(override)
        except OSError as error:
            self.skipTest(str(error))
        self.config['unrouted'] = {'AGENTS.md': 'Root link'}
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        self.assertNotIn('may shadow', audit.stdout)
        target = 'rules.md' if (self.root / 'agents.md').exists() else 'agents.md'
        root.unlink()
        root.symlink_to(write_fixture(self.root, target, '`guide`'))
        self.topics['guide']['sources'].append({'path': target})
        report = self.cli('audit').stdout
        self.assertIn('AGENTS.override.md may shadow AGENTS.md', report)
        self.assertEqual(report.count('may shadow'), 1, report)

    def test_distinct_lowercase_topic_is_not_shadowed(self):
        if (self.root / 'agents.md').exists():
            self.skipTest('Case-insensitive filesystem')
        write_fixture(self.root, 'agents.md', 'Other page.')
        write_fixture(self.root, 'AGENTS.override.md', 'Use A.')
        self.topics['guide']['sources'].append({'path': 'agents.md'})
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        self.assertIn('may shadow AGENTS.md', audit.stdout)
        self.assertNotIn('may shadow agents.md', audit.stdout)

    def test_scoped_override_is_advisory_and_can_be_exempt(self):
        write_fixture(self.root, 'AGENTS.override.md', 'Use A.')
        hint = 'AGENTS.override.md may shadow AGENTS.md'
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stderr)
        self.assertIn(hint, audit.stdout)

        if (self.root / 'agents.md').exists():
            self.config['rootInstructions'] = 'agents.md'
            self.topics['guide']['sources'].append({'path': 'AGENTS.md'})
            audit = self.cli('audit')
            self.assertEqual(audit.returncode, 0, audit.stderr)
            self.assertEqual(audit.stdout.count('may shadow'), 1, audit.stdout)
            self.topics['guide']['sources'].pop()

        self.config['unrouted'] = {'AGENTS.md': 'Former root'}
        self.config['rootInstructions'] = 'low/agents.md'
        root_page = write_fixture(self.root, 'low/agents.md', '`guide`')
        override = write_fixture(self.root, 'low/AGENTS.override.md', 'Use lowercase.')
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        report = audit.stdout
        if (self.root / 'low/AGENTS.md').exists():
            self.assertIn('low/AGENTS.override.md may shadow low/agents.md', report)
        else:
            self.assertNotIn('may shadow', report)
        root_page.unlink()
        override.unlink()

        self.config['rootInstructions'] = 'pkg/AGENTS.md'
        write_fixture(self.root, 'pkg/AGENTS.md', '`guide`')
        write_fixture(self.root, 'pkg/AGENTS.override.md', 'Use B.')
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        report = audit.stdout
        self.assertNotIn(hint, report)
        self.assertIn('pkg/AGENTS.override.md may shadow pkg/AGENTS.md', report)
        self.topics['guide']['sources'].append({'path': './pkg/AGENTS.md'})
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        self.assertEqual(audit.stdout.count('may shadow'), 1)

        del self.config['rootInstructions']
        del self.config['unrouted']
        (self.root / 'AGENTS.override.md').unlink()
        write_fixture(self.root, 'other/AGENTS.override.md', 'Unrelated.')
        check, audit = self.cli('check'), self.cli('audit')
        self.assertEqual((check.returncode, audit.returncode), (0, 0))
        self.assertNotIn('override', check.stdout)
        self.assertIn('pkg/AGENTS.override.md may shadow pkg/AGENTS.md', audit.stdout)
        self.assertNotIn('other/', audit.stdout)
        self.assertNotIn('Use B.', self.cli('guide').stdout)
        self.config['unrouted'] = {'pkg/AGENTS.override.md': 'Intentional'}
        report = self.cli('audit').stdout
        self.assertNotIn('may shadow', report)
        self.assertIn('1 match (Intentional)', report)

    def test_override_outside_repository_is_ignored(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        outside = Path(directory.name)
        try:
            (self.root / 'alias').symlink_to(outside, target_is_directory=True)
            (outside / 'AGENTS.md').symlink_to(self.root / 'AGENTS.md')
        except OSError as error:
            self.skipTest(str(error))
        write_fixture(outside, 'AGENTS.override.md', 'External.')
        self.config['rootInstructions'] = 'alias/AGENTS.md'
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        self.assertNotIn('may shadow', audit.stdout)

    def test_reference_outside_selection_and_restored_by_another_section(self):
        self.page.write_text('# Build\nSee [Go][A  B].\n\n# Test\n\n[a b]: README.md\n')
        self.assertNotIn('outside selection', self.cli('check').stdout)
        audit = self.cli('audit')
        self.assertEqual(audit.returncode, 0)
        self.assertIn('wiki/a.md:6: reference [a b] defined outside selection', audit.stdout)
        self.assertNotIn('README.md', self.cli('guide').stdout)
        self.topics['guide']['sources'].append(dict(self.source, heading='Test'))
        self.assertNotIn('outside selection', self.cli('audit').stdout)

    def test_reference_conflict_depends_on_rendered_group(self):
        self.page.write_text('# Build\n[One][ref]\n\n[ref]: README.md\n')
        other = write_fixture(self.root, 'wiki/b.md', '[Ref][]\n\n[ref]: a.md\n')
        second = {'path': 'wiki/b.md'}
        self.topics['other'] = {'sources': [second]}
        self.assertNotIn('conflicting', self.cli('audit').stdout)
        args = ('--pack', 'guide', 'other')
        packed = self.cli(*args, '--explain')
        self.assertEqual(packed.returncode, 0, packed.stderr)
        self.assertEqual(packed.stdout, self.cli(*args).stdout)
        self.assertIn('wiki/b.md:3: conflicting reference [ref]', packed.stderr)
        self.topics['guide']['sources'].append(second)
        self.assertIn('conflicting reference [ref]', self.cli('audit').stdout)
        other.write_text('[ref]: <README.md> "another title"\n')
        self.assertNotIn('conflicting', self.cli('audit').stdout)

    def test_list_reference_continuation_and_fenced_example(self):
        for body in ('- One\n  See [Go][ref].', '- One\n  - See [Go][ref].'):
            self.page.write_text('# Build\n' + body + '\n# Test\n[ref]: README.md\n')
            self.assertIn('outside selection', self.cli('audit').stdout)
        self.page.write_text('# Build\n- One\n  ~~~\n  [Go][ref]\n  ~~~\n# Test\n[ref]: README.md\n')
        self.assertNotIn('outside selection', self.cli('audit').stdout)

    def test_reference_examples_do_not_count(self):
        self.page.write_text('# Build\n`[a][ref]` <!-- [b][ref] -->\n'
                             '\\[c][ref]\n~~~\n[d][ref]\n~~~\n# Test\n[ref]: README.md\n')
        self.assertNotIn('outside selection', self.cli('audit').stdout)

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
