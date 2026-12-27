"""Literal discovery stays inside the sections the router can load."""
import json
from pathlib import Path
import tempfile
import unittest

from fixture_helpers import run_router, write_fixture

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / 'scripts/ai-context.py'


class FindTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name).resolve()
        self.root = self.parent / 'project'
        self.cfg = {'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}
        self.write('wiki/guide.md', '# Guide\nLocal.\n')
        self.save_config()

    def write(self, path, body):
        return write_fixture(self.root, path, body)

    def save_config(self):
        self.write('wiki/ai-context.json', json.dumps(self.cfg))

    def cli(self, *args):
        return run_router(SCRIPT, *args, overrides={'AI_CONTEXT_ROOT': str(self.root)})

    def symlink(self, path, target, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except OSError as error:
            self.skipTest(str(error))

    def test_routed_fixture_and_newly_selected_section(self):
        root = SKILL / 'evals/fixtures/routed'
        env = {'AI_CONTEXT_ROOT': str(root)}
        first = 'debugging  wiki/debugging.md:16  Failure codes\n'
        result = run_router(SCRIPT, '--find', 'E_CAPTCHA', overrides=env)
        self.assertEqual((result.returncode, result.stderr, result.stdout), (0, '', first))

        cfg = json.loads((root / 'wiki/ai-context.json').read_text(encoding='utf-8'))
        cfg['topics']['backoff'] = {'sources': [{'path': 'notes/retry-policy.md', 'heading': 'Backoff'}]}
        env['AI_CONTEXT_CONFIG'] = str(self.write('search.json', json.dumps(cfg)))
        result = run_router(SCRIPT, '--find', 'E_CAPTCHA', overrides=env)
        self.assertEqual(result.stdout, first + 'backoff  notes/retry-policy.md:9  Backoff\n')
        for query in ('store_rows', 'E.CAPTCHA', 'e_captcha'):
            result = run_router(SCRIPT, '--find', query, overrides=env)
            self.assertEqual((result.returncode, result.stderr, result.stdout), (0, '', ''))

    def test_first_hit_per_topic_in_catalog_order_including_shared_sources(self):
        self.write('wiki/guide.md', 'Intro\n## Guide\n### 中文\n```\n# Example\nGuide\n```\n')
        self.cfg['topics']['also'] = {'sources': [{'path': 'wiki/guide.md', 'heading': '中文'},
                                                  {'path': 'wiki/guide.md'}]}
        self.save_config()
        result = self.cli('--find', 'Guide')
        self.assertEqual(result.stdout, 'guide  wiki/guide.md:2  Guide\n'
                         'also  wiki/guide.md:6  中文\n')

    def test_reported_path_reaches_the_match_after_a_directory_symlink(self):
        self.write('wiki/tree/guide.md', '# Selected\nTarget\n')
        sub = self.root / 'wiki/tree/sub'
        sub.mkdir()
        self.symlink(self.root / 'wiki/alias', sub, directory=True)
        self.symlink(self.root / 'wiki/direct.md', sub.parent / 'guide.md')
        if (self.root / 'wiki/alias/../guide.md').resolve() != sub.parent / 'guide.md':
            self.skipTest('platform resolves .. before following directory symlinks')
        self.cfg['topics']['guide']['sources'] = [{'path': 'wiki/alias/../guide.md'}]
        self.cfg['topics']['direct'] = {'sources': [{'path': 'wiki/direct.md'}]}
        self.save_config()
        result = self.cli('--find', 'Target')
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertEqual(result.stdout, 'guide  wiki/tree/guide.md:2  Selected\n'
                         'direct  wiki/direct.md:2  Selected\n')

    def test_external_alias_to_contained_source_prints_only_the_contained_path(self):
        alias = self.parent / 'alias.md'
        self.symlink(alias, self.root / 'wiki/guide.md')
        self.cfg['topics']['guide']['sources'] = [{'path': str(alias)}]
        self.save_config()
        result = self.cli('--find', 'Local.')
        self.assertEqual(result.stdout, 'guide  wiki/guide.md:2  Guide\n')

    def test_frontmatter_defaults_overrides_and_original_offsets(self):
        page = '---\n# Metadata\nkey: value\n---\n\nBody\n'
        self.write('wiki/guide.md', page)
        self.cfg['stripFrontmatter'] = True
        self.cfg['topics']['raw'] = {'sources': [{'path': 'wiki/guide.md', 'frontmatter': True,
                                                  'stripFrontmatter': False}]}
        self.save_config()
        self.assertEqual(self.cli('--find', 'value').stdout, 'raw  wiki/guide.md:3\n')
        self.assertEqual(self.cli('--find', 'Body').stdout, 'guide  wiki/guide.md:6\n'
                         'raw  wiki/guide.md:6\n')

    def test_empty_selected_heading_cannot_be_a_search_result(self):
        self.write('wiki/guide.md', '## Deploy\n\n## Recovery\nRollback\n')
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Deploy'
        self.save_config()
        result = self.cli('--find', 'Deploy')
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn("empty topic 'guide'", result.stderr)
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/guide.md', 'heading': 'Recovery'})
        self.save_config()
        self.assertIn('wiki/guide.md:1  Deploy', self.cli('--find', 'Deploy').stdout)

    def test_late_source_failure_even_after_a_match(self):
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/missing.md'})
        self.save_config()
        for query in ('Guide', 'absent'):
            result = self.cli('--find', query)
            self.assertEqual(result.returncode, 1)
            self.assertIn('missing.md', result.stderr)
            self.assertEqual(result.stdout, '')

    def test_one_nonempty_query_unless_flag_is_a_topic(self):
        for args in [(), ('',), ('a', 'b')]:
            result = self.cli('--find', *args)
            self.assertEqual(result.returncode, 1)
            self.assertIn('--find requires', result.stderr)
            self.assertEqual(result.stdout, '')
        self.cfg['topics']['--find'] = self.cfg['topics']['guide']
        self.save_config()
        self.assertEqual(self.cli('--find', 'guide').stdout, self.cli('guide', 'guide').stdout)
