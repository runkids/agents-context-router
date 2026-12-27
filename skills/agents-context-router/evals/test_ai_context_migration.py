"""Legacy settings must never silently change what an existing project loads."""
import json
from pathlib import Path
import tempfile
import unittest

from fixture_helpers import run_router, write_fixture

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {'AI_CONTEXT_ROOT': str(self.root)}
        self.cfg = {'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}
        write_fixture(self.root, 'AGENTS.md', '`guide`\n')
        write_fixture(self.root, 'wiki/README.md', '# Index\n')
        write_fixture(self.root, 'wiki/guide.md', 'Sensitive to routing changes.\n')

    def cli(self, *args, **settings):
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps(dict(self.cfg, **settings)))
        return run_router(SCRIPT, *args, overrides=self.env)

    def assert_migration(self, result, key):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        output = result.stdout + result.stderr
        self.assertIn(key, output)
        self.assertIn('skills/agents-context-router/references/migration.md', output)
        self.assertNotIn('Sensitive to routing changes.', output)
        self.assertNotIn('Traceback', output)

    def test_old_template_with_inactive_options(self):
        result = self.cli('check', mounts={}, indexed=[], warnings={}, compactPathLinks=False,
                          okfReservedPages=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_active_options_fail_before_any_output(self):
        for key, value in [('mounts', {'kb': {'root': 'kb'}}), ('warnings', {'unknownKeys': True}),
                           ('indexed', ['projects/*']), ('compactPathLinks', True), ('okfReservedPages', True)]:
            for args in [('list',), ('guide',), ('check',), ('--find', 'Sensitive')]:
                with self.subTest(key=key, args=args):
                    self.assert_migration(self.cli(*args, **{key: value}), key)

    def test_old_invocations(self):
        for args in [('list', '--json'), ('check', '--strict'), ('--preview', '--json', 'guide'),
                     ('--dedupe', 'guide')]:
            with self.subTest(args=args):
                self.assert_migration(self.cli(*args), next(a for a in args if a.startswith('--')))
        self.env['AI_CONTEXT_LOG'] = str(self.root / 'load.jsonl')
        self.assert_migration(self.cli('guide'), 'AI_CONTEXT_LOG')
        self.assertFalse((self.root / 'load.jsonl').exists())

    def test_search_rejects_invalid_sources_instead_of_reporting_no_hit(self):
        self.cfg['topics']['broken'] = {'sources': {}}
        result = self.cli('--find', 'Sensitive')
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('topics.broken.sources', result.stderr)

    def test_multi_topic_render_is_atomic(self):
        self.cfg['topics']['other'] = {'sources': [{'path': 'wiki/missing.md'}]}
        result = self.cli('guide', 'other')
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('missing.md', result.stderr)
