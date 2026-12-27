"""The manual the skill copies must pass strict checks and leave room for local edits."""
import json
from pathlib import Path
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / 'scripts/ai-context.py'
sys.dont_write_bytecode = True
from fixture_helpers import run_router, write_fixture


class ShippedManualTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = json.loads(self.asset('ai-context.json'))
        self.config['topics'] = {name: topic for name, topic in self.config['topics'].items()
                                 if name.startswith('ai-context')}
        self.config['warnings'] = dict.fromkeys(
            ['backtickedPaths', 'repeatedLines', 'shadowedInstructions', 'importedFiles',
             'unknownKeys', 'routerTopics'], True)
        write_fixture(self.root, 'AGENTS.md', self.asset('AGENTS.kernel.md'))
        write_fixture(self.root, 'README.md', '# Project\n')
        write_fixture(self.root, 'scripts/ai-context.py', '')
        write_fixture(self.root, 'wiki/README.md', self.asset('wiki-README.md') + '`history/m1.md`\n')
        write_fixture(self.root, 'wiki/history/m1.md', '# M1\n')
        write_fixture(self.root, 'wiki/ai-context.md', self.asset('wiki-ai-context.md'))

    @staticmethod
    def asset(name):
        return (SKILL / 'assets' / name).read_text(encoding='utf-8')

    def check(self, *args):
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps(self.config))
        return run_router(SCRIPT, 'check', *args, overrides={'AI_CONTEXT_ROOT': str(self.root)})

    def assert_manuals(self, names):
        result = self.check('--strict', '--json')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        topics = json.loads(result.stdout)['topics']
        self.assertEqual([topic['name'] for topic in topics], names)
        for topic in topics:
            with self.subTest(topic=topic['name']):
                self.assertLessEqual(topic['bytes'], topic['cap'] - 1024)

    def test_default_setup_needs_only_the_main_manual(self):
        for page in ('AGENTS.kernel.md', 'wiki-README.md'):
            self.assertNotIn('ai-context-mounts', self.asset(page))
        self.assert_manuals(['ai-context'])

    def test_optional_mount_manual(self):
        routed = SKILL / 'evals/fixtures/routed/wiki/ai-context.json'
        topic = json.loads(routed.read_text(encoding='utf-8'))['topics']['ai-context-mounts']
        self.config['topics']['ai-context-mounts'] = topic
        write_fixture(self.root, 'wiki/ai-context-mounts.md', self.asset('wiki-ai-context-mounts.md'))
        for page in ('AGENTS.md', 'wiki/README.md'):
            path = self.root / page
            write_fixture(self.root, page, path.read_text(encoding='utf-8') + '`ai-context-mounts`\n')
        self.assert_manuals(['ai-context', 'ai-context-mounts'])

    def test_only_paths_are_reported(self):
        write_fixture(self.root, 'AGENTS.md', '`ai-context` `ai-context-mounts` `.md` `$REPO/docs/run.md` '
                                              '`docs/$NAME.md` `docs/gone.md`\n')
        self.config['warnings'] = {'backtickedPaths': True}
        warnings = json.loads(self.check('--json').stdout)['warnings']
        self.assertEqual([item['message'] for item in warnings],
                         ["AGENTS.md: backticked path 'docs/gone.md' does not exist"])


if __name__ == '__main__':
    unittest.main()
