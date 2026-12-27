"""The manual the skill copies must pass checks and leave room for local edits."""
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

    def test_default_setup_needs_only_the_main_manual(self):
        for page in ('AGENTS.kernel.md', 'wiki-README.md'):
            self.assertNotIn('ai-context-mounts', self.asset(page))
        self.assertEqual(list(self.config['topics']), ['ai-context'])
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        topic = run_router(SCRIPT, 'ai-context', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        self.assertEqual(topic.returncode, 0, topic.stderr)
        self.assertLessEqual(len(topic.stdout.encode()), 16384 - 1024)


if __name__ == '__main__':
    unittest.main()
