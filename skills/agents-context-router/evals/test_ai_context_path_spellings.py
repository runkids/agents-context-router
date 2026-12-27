"""Main-root path spellings must not change what check reports."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'
sys.dont_write_bytecode = True
from fixture_helpers import run_router, write_fixture


spec = importlib.util.spec_from_file_location('spelling_ai_context', SCRIPT)
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


class PathSpellingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        write_fixture(self.root, 'AGENTS.md', '`guide`\n')
        write_fixture(self.root, 'wiki/README.md', 'history/m1.md\n')
        write_fixture(self.root, 'wiki/guide.md', '# Guide\n')
        write_fixture(self.root, 'wiki/history/m1.md', '# M1\n')

    def check(self, source='wiki/guide.md', **fields):
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps(
            dict(fields, topics={'guide': {'sources': [{'path': source}]}})))
        return run_router(SCRIPT, 'check', overrides={'AI_CONTEXT_ROOT': str(self.root)})

    CASES = [{'wikiDir': 'wiki/'}, {'wikiDir': './wiki'}, {'wikiDir': '.\\wiki\\'},
             {'historyDir': './wiki/history/'}, {'rootInstructions': './AGENTS.md'},
             {'routerFile': './wiki/README.md'}, {'source': './wiki/guide.md'}]

    def test_linked_wiki_under_skipped_parent(self):
        (self.root / 'docs').mkdir()
        (self.root / 'wiki').rename(self.root / 'docs/wiki')
        try:
            (self.root / 'wiki').symlink_to('docs/wiki', target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        write_fixture(self.root, 'wiki/new.md', '# New')
        result = self.check(skipDirs=['docs'])
        self.assertEqual(result.stdout.count('FAIL'), 1, result.stdout)
        self.assertIn('docs/wiki/new.md: wiki page no topic loads', result.stdout)
        write_fixture(self.root, 'AGENTS.md', '`guide` `new`')
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps({
            'skipDirs': ['docs'], 'topics': {name: {'sources': [{'path': f'wiki/{name}.md'}]}
                                             for name in ('guide', 'new')}}))
        result = run_router(SCRIPT, 'check', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_dot_wiki_keeps_skipped_subtree(self):
        write_fixture(self.root, 'notes/new.md', '# New')
        result = self.check(wikiDir='.', routerFile='wiki/README.md', skipDirs=['notes'])
        self.assertIn('notes/new.md: wiki page no topic loads', result.stdout)

    def test_equivalent_spellings_pass(self):
        for fields in self.CASES:
            with self.subTest(fields=fields):
                if '\\' in fields.get('wikiDir', '') and os.name != 'nt':
                    fields = dict(fields, routerFile='wiki/README.md')
                result = self.check(**fields)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_equivalent_spellings_still_report_orphans(self):
        write_fixture(self.root, 'wiki/orphan.md', '# Orphan\n')
        write_fixture(self.root, 'wiki/history/m2.md', '# M2\n')
        for fields in self.CASES:
            with self.subTest(fields=fields):
                result = self.check(**fields)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('wiki/orphan.md: wiki page no topic loads', result.stdout)
                self.assertIn('wiki/history/m2.md: history file not indexed', result.stdout)

    def test_excluded_path_resolves_once_for_all_mounts(self):
        mounts = [router.PhysicalPath(str(self.root / name)) for name in ('a', 'b', 'wiki')]
        page = str(self.root / 'wiki/guide.md')
        with patch.object(router.os.path, 'realpath', wraps=os.path.realpath) as resolved:
            self.assertTrue(router.excluded_path(page, mounts))
            self.assertFalse(router.excluded_path(page, mounts[:2]))
        self.assertEqual(resolved.call_count, 2)


if __name__ == '__main__':
    unittest.main()
