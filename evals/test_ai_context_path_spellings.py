"""Main-root path spellings must not change what check reports."""
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.dont_write_bytecode = True
from fixture_helpers import SCRIPT, run_router, write_fixture


class PathSpellingTests(unittest.TestCase):
    def setUp(self):
        self.make_fixture()

    def make_fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        write_fixture(self.root, 'AGENTS.md', '`guide`\n')
        write_fixture(self.root, 'wiki/README.md', 'history/m1.md\n')
        write_fixture(self.root, 'wiki/guide.md', '# Guide\n')
        write_fixture(self.root, 'wiki/history/m1.md', '# M1\n')

    def check(self, source='wiki/guide.md', config_dir='wiki', **fields):
        config = write_fixture(self.root, f'{config_dir}/ai-context.json', json.dumps(
            dict(fields, topics={'guide': {'sources': [{'path': source}]}})))
        overrides = {'AI_CONTEXT_ROOT': str(self.root)}
        if config_dir != 'wiki':
            overrides['AI_CONTEXT_CONFIG'] = str(config)
        return run_router(SCRIPT, 'check', overrides=overrides)

    CASES = [{'wikiDir': 'wiki/'}, {'wikiDir': './wiki'}, {'wikiDir': '.\\wiki\\'},
             {'historyDir': './wiki/history/'}, {'rootInstructions': './AGENTS.md'},
             {'routerFile': './wiki/README.md'}, {'source': './wiki/guide.md'}]

    def test_wiki_rename_keeps_coverage_on_insensitive_volumes(self):
        with self.subTest(rename='case'):
            if not (self.root / 'Wiki').exists():
                self.skipTest('case-sensitive volume')
            (self.root / 'wiki').rename(self.root / 'Wiki')
            write_fixture(self.root, 'Wiki/orphan.md', '# Orphan\n')
            write_fixture(self.root, 'Wiki/history/m2.md', '# M2\n')
            result = self.check(skipDirs=['*'])
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('Wiki/orphan.md: wiki page no topic loads', result.stdout)
            self.assertIn('Wiki/history/m2.md: history file not indexed', result.stdout)
            self.assertIn('2 problem(s)', result.stdout)

        with self.subTest(rename='normalization'):
            self.make_fixture()
            wiki = (self.root / 'wiki').rename(self.root / 'wiki\u0301')
            if not (self.root / 'wikí').exists():
                self.skipTest('normalization-sensitive volume')
            write_fixture(wiki, 'orphan.md', '# Orphan\n')
            result = self.check(source='wikí/guide.md', config_dir='wikí', wikiDir='wikí')
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('orphan.md: wiki page no topic loads', result.stdout)

            with self.subTest(alias='Wikí'):
                if (self.root / 'Wikí').exists():
                    self.skipTest('case-insensitive volume')
                try:
                    (self.root / 'Wikí').symlink_to('wikí', target_is_directory=True)
                except OSError as error:
                    self.skipTest(str(error))
                # Visit the uppercase alias first regardless of the hash seed.
                with patch.dict(os.environ, AI_CONTEXT_ROOT=str(self.root)):
                    router = runpy.run_path(str(SCRIPT), init_globals={'set': sorted})
                self.assertEqual(router['disk_path_resolver']()('wikí'), wiki)

    def test_unicode_normalization_keeps_routed_page_covered(self):
        for disk, configured in [('cafe\u0301.md', 'café.md'),
                                 ('\u0390.md', '\u0399\u0308\u0301.md')]:
            with self.subTest(page=configured):
                wiki = self.root / 'wiki'
                (wiki / 'guide.md').rename(wiki / disk)
                if not (wiki / configured).exists():
                    self.skipTest('volume distinguishes these spellings')
                result = self.check(source=f'wiki/{configured}')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.make_fixture()

        with self.subTest(page='symlink'):
            guide = self.root / 'wiki/guide.md'
            guide.rename(self.root / 'cafe\u0301.md')
            if not (self.root / 'café.md').exists():
                self.skipTest('normalization-sensitive volume')
            try:
                guide.symlink_to('../café.md')
            except OSError as error:
                self.skipTest(str(error))
            result = self.check()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_history_index_accepts_equivalent_spellings(self):
        history = (self.root / 'wiki/history').rename(self.root / 'wiki/histo\u0301ry')
        (history / 'm1.md').rename(history / 'cafe\u0301.md')
        if not (self.root / 'wiki/históry/café.md').exists():
            self.skipTest('normalization-sensitive volume')
        for entry in ('[note](históry/caf%C3%A9.md)', 'históry/café.md', 'wiki/históry/café.md'):
            with self.subTest(entry=entry):
                write_fixture(self.root, 'wiki/README.md', entry + '\n')
                result = self.check(historyDir='wiki/históry')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_distinct_history_files_need_separate_index_entries(self):
        history = self.root / 'wiki/history'
        (history / 'm1.md').rename(history / 'café.md')
        if (history / 'cafe\u0301.md').exists():
            self.skipTest('normalization-insensitive volume')
        write_fixture(history, 'cafe\u0301.md', '# Another note\n')
        write_fixture(self.root, 'wiki/README.md', '[note](history/café.md)\n')
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('wiki/history/cafe\u0301.md: history file not indexed', result.stdout)
        self.assertIn('1 problem(s)', result.stdout)

    def test_normalization_preserves_case_of_hard_linked_pages(self):
        wiki = self.root / 'wiki'
        page = (wiki / 'guide.md').rename(wiki / 'Cafe\u0301.md')
        if not (wiki / 'Café.md').exists() or (wiki / 'café.md').exists():
            self.skipTest('requires case-sensitive, normalization-insensitive volume')
        try:
            os.link(page, wiki / 'cafe\u0301.md')
        except OSError as error:
            self.skipTest(str(error))
        for source, orphan in [('Café.md', 'cafe\u0301.md'), ('café.md', 'Cafe\u0301.md')]:
            with self.subTest(source=source), patch.dict(os.environ, PYTHONHASHSEED='5'):
                result = self.check(source=f'wiki/{source}')
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f'wiki/{orphan}: wiki page no topic loads', result.stdout)
                self.assertIn('1 problem(s)', result.stdout)

    def test_unrouted_symlinks_are_reported_as_orphans(self):
        with self.subTest(target='under a file'):
            self.assert_symlink_orphan('guide.md/section.md')
        with self.subTest(target='overlong component'):
            self.assert_symlink_orphan('x' * 256)
        with self.subTest(target='execute-only directory'):
            self.make_execute_only(write_fixture(self.root, 'build/page.md', '# Page\n').parent)
            self.assert_symlink_orphan('../build/page.md')

    def make_execute_only(self, directory):
        mode = directory.stat().st_mode
        try:
            directory.chmod(0o111)
        except OSError as error:
            self.skipTest(str(error))
        self.addCleanup(directory.chmod, mode)
        if os.access(directory, os.R_OK):
            self.skipTest('directory remains readable')

    def assert_symlink_orphan(self, target):
        link = self.root / 'wiki/old.md'
        try:
            link.symlink_to(target)
        except OSError as error:
            self.skipTest(str(error))
        try:
            result = self.check(skipDirs=['build'])
        finally:
            link.unlink()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('wiki/old.md: wiki page no topic loads', result.stdout)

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
