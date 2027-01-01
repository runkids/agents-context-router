"""Main-root path spellings must not change what check reports."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
from fixture_helpers import SCRIPT, run_router, write_fixture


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

    def test_case_only_wiki_rename_keeps_coverage_on_insensitive_volumes(self):
        wiki = self.root / 'wiki'
        if not (self.root / 'Wiki').exists():
            self.skipTest('case-sensitive volume')
        wiki.rename(self.root / 'Wiki')
        write_fixture(self.root, 'Wiki/orphan.md', '# Orphan\n')
        write_fixture(self.root, 'Wiki/history/m2.md', '# M2\n')
        result = self.check(skipDirs=['*'])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('Wiki/orphan.md: wiki page no topic loads', result.stdout)
        self.assertIn('Wiki/history/m2.md: history file not indexed', result.stdout)
        self.assertIn('2 problem(s)', result.stdout)

    def test_unicode_normalization_keeps_routed_page_covered(self):
        (self.root / 'wiki/guide.md').rename(self.root / 'wiki/cafe\u0301.md')
        if not (self.root / 'wiki/café.md').exists():
            self.skipTest('normalization-sensitive volume')
        result = self.check(source='wiki/café.md')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unicode_normalization_keeps_wiki_orphan_scan(self):
        write_fixture(self.root, 'wiki\u0301/orphan.md', '# Orphan\n')
        if not (self.root / 'wikí').exists():
            self.skipTest('normalization-sensitive volume')
        result = self.check(wikiDir='wikí', routerFile='wiki/README.md')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('orphan.md: wiki page no topic loads', result.stdout)

    def test_alternate_root_case_requires_the_same_directory(self):
        alias = self.root.with_name(self.root.name.upper())
        if alias.exists() and alias.samefile(self.root):
            result = self.check(source=str(alias / 'wiki/guide.md'))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            result = self.check(source=str(alias / 'wiki/guide.md'))
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('outside repo', result.stdout)

    def test_distinct_wiki_directories_stay_distinct_on_sensitive_volumes(self):
        if (self.root / 'Wiki').exists():
            self.skipTest('case-insensitive volume')
        write_fixture(self.root, 'Wiki/unrelated.md', '# Unrelated\n')
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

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


if __name__ == '__main__':
    unittest.main()
