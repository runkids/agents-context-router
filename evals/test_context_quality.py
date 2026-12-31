"""End-to-end coverage, ordered packing, recommendation and Git comparison."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from agent_e2e import TASKS, run_task, verify
from benchmark import benchmark, route
from fixture_helpers import SCRIPT, run_router, write_fixture


class QualityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.guide = '## Deploy\n部署 now\n### Recovery\nmake rollback\n## Other\nsecret42\n'
        write_fixture(self.root, 'wiki/a.md', self.guide)
        write_fixture(self.root, 'wiki/b.md', 'make test\n')
        write_fixture(self.root, 'wiki/README.md', '# Wiki')
        self.deploy = {'path': 'wiki/a.md', 'heading': 'Deploy'}
        self.recovery = dict(self.deploy, heading='Recovery')
        self.test = {'path': 'wiki/b.md'}
        self.topics = {
            'deploy': {'sources': [self.deploy], 'required': ['make rollback']},
            'debug': {'sources': [self.test, self.recovery], 'aliases': ['失敗']},
        }
        write_fixture(self.root, 'AGENTS.md', '`deploy` `debug`\n')

    def cli(self, *args):
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps({'topics': self.topics}))
        return run_router(SCRIPT, *args, overrides={'AI_CONTEXT_ROOT': str(self.root)})

    def test_moved_recovery(self):
        self.assertEqual(self.cli('check').returncode, 0)
        write_fixture(self.root, 'wiki/a.md', self.guide.replace('###', '##'))
        result = self.cli('check')
        self.assertEqual(result.returncode, 1)
        self.assertIn("deploy: missing required text 'make rollback'", result.stdout)
        self.assertIn("wiki/a.md:4 under 'Recovery'", result.stdout)
        result = self.cli('--pack', 'deploy', 'debug')
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.topics['deploy']['sources'].append(self.recovery)
        self.assertEqual(self.cli('check').returncode, 0)

    def test_requirements_exclude_markers_and_bad_shapes(self):
        for value in ['x', [' '], [False], ['a\nb'], ['wiki/a.md']]:
            self.topics['deploy']['required'] = value
            self.assertEqual(self.cli('check').returncode, 1, value)
        self.topics['deploy'].pop('required')
        self.topics['debug']['aliases'] = 'wrong'
        self.assertIn('aliases', self.cli('check').stdout)

    def test_pack_order_and_exact_budget(self):
        result = self.cli('--pack', 'debug', 'deploy', 'deploy')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, '<!-- wiki/b.md -->\nmake test\n\n' + self.cli('deploy').stdout)
        self.assertIn('saved', result.stderr)
        size = len(result.stdout.encode())
        for limit in [str(size-1), '-1', 'abc']:
            bad = self.cli('--pack', 'debug', 'deploy', '--budget', limit)
            self.assertEqual((bad.returncode, bad.stdout), (1, ''))
        self.assertEqual(self.cli('--pack', 'debug', 'deploy', '--budget', str(size)).stdout, result.stdout)
        self.topics['deploy']['sources'].append(self.test)
        conflict = self.cli('--pack', 'deploy', 'debug')
        self.assertEqual(conflict.stdout.count('make rollback'), 2)
        self.assertEqual(conflict.stdout.count('make test'), 1)

    def test_parent_reuses_consecutive_siblings(self):
        self.topics['siblings'] = {'sources': [self.deploy, dict(self.deploy, heading='Other')]}
        self.topics['page'] = {'sources': [{'path': 'wiki/a.md'}]}
        for first, second in [('siblings', 'page'), ('page', 'siblings')]:
            result = self.cli('--pack', first, second)
            self.assertEqual(result.stdout, self.cli('page').stdout)

    def test_expanding_parent_preserves_reversed_steps(self):
        write_fixture(self.root, 'wiki/a.md', '# Guide\n## Run\n### Prep\nFirst\n### Finish\nLast\n')
        self.topics = {
            'custom': {'sources': [dict(self.deploy, heading=h) for h in ['Finish', 'Prep']]},
            'run': {'sources': [dict(self.deploy, heading='Run')]},
            'whole': {'sources': [{'path': 'wiki/a.md'}]},
        }
        result = self.cli('--pack', 'custom', 'run', 'whole')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.stdout.index('Last'), result.stdout.rindex('First'))

    def test_offline_benchmark(self):
        result = benchmark(1)
        self.assertEqual(result['routing_accuracy'], 1)
        self.assertEqual(result['required_recall'], 1)
        self.assertEqual(result['regression_detection'], 1)
        self.assertGreater(result['synthetic_overlap']['duplicate_ratio'], 0)
        self.assertIsNone(result['agent_success'])

    def test_long_task_recommendations(self):
        for argument, goal, expected, _ in TASKS:
            with self.subTest(argument=argument):
                result = route('--suggest', goal)
                self.assertEqual({line.split()[0] for line in result.splitlines() if 'matched:' in line},
                                 set(expected))

    def test_direct_pack_keeps_validation_and_budget(self):
        result = self.cli('--pack', '--suggest', 'deploy')
        self.assertEqual(result.stdout, self.cli('deploy').stdout)
        self.assertIn('Recommended: deploy', result.stderr)
        miss = self.cli('--pack', '--suggest', 'unknown42')
        self.assertEqual((miss.returncode, miss.stdout), (0, ''))
        self.assertIn('No topic recommended', miss.stderr)
        limited = self.cli('--pack', '--suggest', 'deploy', '--budget', '1')
        self.assertEqual((limited.returncode, limited.stdout), (1, ''))
        self.topics['deploy']['required'] = ['missing']
        invalid = self.cli('--pack', '--suggest', 'deploy')
        self.assertEqual((invalid.returncode, invalid.stdout), (1, ''))
        self.assertIn('missing required text', invalid.stderr)

    def test_direct_uses_one_model_call(self):
        prompts = []

        def ask(prompt):
            prompts.append(prompt)
            return 'age_seconds < 120', 23

        result = run_task(TASKS[1], 'direct', ask)
        self.assertTrue(result['success'])
        self.assertTrue(result['exact_routes'])
        self.assertEqual(result['tokens'], [23])
        self.assertEqual(len(prompts), 1)
        self.assertIn('newer than two minutes', prompts[0])
        self.assertNotIn('make rollback', prompts[0])
        self.assertNotIn('Recommended:', prompts[0])

    def test_agent_chooses_then_edits(self):
        prompts = []
        replies = iter(['["debugging"]', '`age_seconds < 120`'])

        def ask(prompt):
            prompts.append(prompt)
            return next(replies), 10

        result = run_task(TASKS[1], 'autonomous', ask)
        self.assertTrue(result['success'])
        self.assertTrue(result['exact_routes'])
        self.assertNotIn('newer than two minutes', prompts[0])
        self.assertIn('newer than two minutes', prompts[1])
        self.assertNotIn('make rollback', prompts[1])
        rejected = run_task(TASKS[1], 'autonomous', lambda prompt: ('["--diff"]', 5))
        self.assertFalse(rejected['success'])

    def test_agent_edit_limits_and_boundary_checks(self):
        for value in ['age_seconds <= 120', 'True', '1', 'abs(age_seconds)', 'age_seconds.__class__',
                      'other', 'age_seconds)\nprint(1', 'lambda: 1']:
            self.assertFalse(verify('age_seconds', value, TASKS[1][3]), value)

    def test_suggestions_are_scoped_and_optional(self):
        result = self.cli('--suggest', '修復部署失敗')
        self.assertIn('debug', result.stdout)
        self.assertIn('deploy', result.stdout)
        self.assertNotIn('make rollback', result.stdout)
        self.assertEqual(self.cli('--suggest', 'secret42').stdout, '')
        self.assertEqual(self.cli('--find', 'ROLLBACK').stdout, '')
        self.assertIn('deploy', self.cli('--suggest', 'DEPLOY').stdout)
        self.topics['debug']['sources'].append({'path': 'missing'})
        for args in [('--suggest', 'deploy'), ('--pack', 'deploy', 'debug')]:
            result = self.cli(*args)
            self.assertEqual((result.returncode, result.stdout), (1, ''))

    @unittest.skipUnless(shutil.which('git'), 'requires git')
    def test_diff_uses_old_config_and_markdown(self):
        def git(*args):
            return subprocess.check_output(['git', *args], cwd=self.root).decode().strip()

        self.cli('check')
        git('init', '-q')
        git('add', 'wiki')
        tree = git('write-tree')
        ref = git('-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                  'commit-tree', tree, '-m', 'fixture')
        result = self.cli('--diff', ref)
        self.assertEqual((result.returncode, result.stdout), (0, ''), result.stderr)
        write_fixture(self.root, 'wiki/a.md', self.guide.replace('###', '##'))
        del self.topics['deploy']['required']
        del self.topics['debug']
        result = self.cli('--diff', ref)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('-make rollback', result.stdout)
        self.assertIn('-make test', result.stdout)
        self.assertIn("lost 'make rollback': outside selected range", result.stdout)
        write_fixture(self.root, 'wiki/a.md', self.guide.replace('make rollback', 'changed'))
        self.assertIn('possibly deleted or edited', self.cli('--diff', ref).stdout)
        self.topics['other'] = {'sources': [self.test]}
        write_fixture(self.root, 'wiki/b.md', '## New\nmake rollback\n')
        moved = self.cli('--diff', ref)
        self.assertIn("in another document (found at wiki/b.md:2 under 'New')", moved.stdout)
        self.assertEqual(self.cli('--diff', '--help').returncode, 1)


if __name__ == '__main__':
    unittest.main()
