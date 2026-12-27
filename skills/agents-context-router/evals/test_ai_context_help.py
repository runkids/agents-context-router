"""--help prints the usage without a config, unless a topic has that name."""
import json
from pathlib import Path
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'
sys.dont_write_bytecode = True
from fixture_helpers import run_router, write_fixture


class HelpTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_help_does_not_need_a_working_config(self):
        for config in [None, '{', '[]', '{"topics": {}}']:
            if config is not None:
                write_fixture(self.root, 'wiki/ai-context.json', config)
            for flag in ['--help', '-h']:
                with self.subTest(config=config, flag=flag):
                    result = run_router(SCRIPT, flag, overrides={'AI_CONTEXT_ROOT': str(self.root)})
                    self.assertIn('--diagnose', result.stdout)
                    self.assertEqual((result.returncode, result.stderr), (0, ''))
                    for word in ['list', 'check', '--strict', '--find', '--version', '--dedupe', '--preview']:
                        self.assertIn(word, result.stdout)

    def test_topic_with_the_same_name_loads(self):
        write_fixture(self.root, 'wiki/guide.md', 'Guide body.\n')
        write_fixture(self.root, 'wiki/other.md', 'Other body.\n')
        env = {'AI_CONTEXT_ROOT': str(self.root)}
        flags = ['--help', '-h', '--diagnose']
        topics = {flag: {'sources': [{'path': 'wiki/guide.md'}]} for flag in flags}
        topics['other'] = {'sources': [{'path': 'wiki/other.md'}]}
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps({'topics': topics}))
        for flag in flags:
            with self.subTest(flag=flag):
                result = run_router(SCRIPT, flag, overrides=env)
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                self.assertEqual(result.stdout, '<!-- wiki/guide.md -->\nGuide body.\n')
        result = run_router(SCRIPT, '--diagnose', 'other', overrides=env)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertEqual(result.stdout, '<!-- wiki/guide.md -->\nGuide body.\n\n<!-- wiki/other.md -->\nOther body.\n')


if __name__ == '__main__':
    unittest.main()
