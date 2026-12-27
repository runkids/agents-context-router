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
            (self.root / 'wiki').symlink_to(Path('docs') / 'wiki', target_is_directory=True)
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

    def test_outside_alias_reports_contained_kernel_name(self):
        with tempfile.TemporaryDirectory() as outside:
            alias = Path(outside) / 'alias'
            try:
                alias.symlink_to(self.root / 'docs', target_is_directory=True)
            except OSError as error:
                self.skipTest(str(error))
            (self.root / 'AGENTS.md').unlink()
            write_fixture(self.root, 'docs/start.md', '`guide` [Bad](missing.md)')
            self.check(rootInstructions=str(alias / 'start.md'), budgets={'rootInstructionsMaxBytes': 1})
            result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
            self.assertCountEqual([(p['kind'], p['file']) for p in json.loads(result.stdout)['problems']],
                                  [('budget', 'docs/start.md'), ('link', 'docs/start.md')])

    def test_indexed_check_shares_spelling_lookups(self):
        cfg = {'indexed': ['wiki/*.md'], 'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}
        with patch.object(router, 'ROOT', str(self.root)), patch.object(
                router, 'disk_spelling', wraps=router.disk_spelling) as observed:
            router.collect_check(cfg)
        self.assertEqual(len({id(call.args[4]) for call in observed.call_args_list}), 1)

    def test_absolute_project_wiki(self):
        result = self.check(wikiDir=str(self.root), routerFile='wiki/README.md',
                            historyDir='wiki/history')
        self.assertIn('FAIL wikiDir:', result.stdout)

    def test_link_to_project_root_cannot_hide_an_unrouted_page(self):
        try:
            (self.root / 'linked').symlink_to(self.root, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        write_fixture(self.root, 'wiki/README.md', 'wiki/history/m1.md\n')
        write_fixture(self.root, 'unused.md', '# No route')
        result = self.check(wikiDir='linked', routerFile='wiki/README.md',
                            historyDir='wiki/history')
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('FAIL wikiDir:', result.stdout)
        self.assertIn('project root', result.stdout)

    def test_linked_excluded_wiki(self):
        (self.root / 'wiki').rename(self.root / '.docs')
        try:
            (self.root / 'wiki').symlink_to('.docs', target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        result = self.check(indexed=['.docs/guide.md'])
        self.assertIn('FAIL wikiDir:', result.stdout)
        self.assertIn('.docs', result.stdout)

    @unittest.skipUnless(os.name == 'posix', 'literal backslash in filename')
    def test_native_kernel_spelling(self):
        (self.root / 'AGENTS.md').rename(self.root / r'wiki\start.md')
        write_fixture(self.root, 'wiki/start.md', '# Extra')
        result = self.check(rootInstructions=r'wiki\start.md')
        self.assertIn('wiki/start.md: wiki page no topic loads', result.stdout)

    def test_parent_components_and_duplicate_links(self):
        if not (self.root / 'Wiki').exists():
            self.skipTest('requires a case-insensitive filesystem')
        (self.root / 'tmp').mkdir()
        write_fixture(self.root, 'wiki/new.md', '# New')
        write_fixture(self.root, 'wiki/guide.md', '[Broken](missing.md)')
        result = self.check(wikiDir='tmp/../Wiki', source='wiki/Guide.md')
        self.assertIn('wiki/new.md: wiki page no topic loads', result.stdout)
        self.assertEqual(result.stdout.count('relative link'), 1, result.stdout)

    def test_linked_target_spelling(self):
        (self.root / 'Docs').mkdir()
        if not (self.root / 'docs').exists():
            self.skipTest('requires a case-insensitive filesystem')
        (self.root / 'wiki').rename(self.root / 'Docs/wiki')
        try:
            (self.root / 'wiki').symlink_to(Path('docs') / 'wiki', target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        write_fixture(self.root, 'wiki/new.md', '# Extra')
        result = self.check(skipDirs=['Docs'])
        self.assertIn('Docs/wiki/new.md: wiki page no topic loads', result.stdout)
        self.assertEqual(result.stdout.count('wiki page no topic loads'), 1, result.stdout)

    def test_default_wiki_case_mismatch_keeps_discovery(self):
        (self.root / 'wiki').rename(self.root / 'Wiki')
        if not (self.root / 'wiki').exists():
            self.skipTest('requires a case-insensitive filesystem')
        write_fixture(self.root, 'Wiki/new.md', '# New')
        result = self.check()
        self.assertEqual(result.stdout.count('spelling differs'), 1, result.stdout)
        self.assertIn('wiki: spelling differs from Wiki', result.stdout)
        self.assertIn('Wiki/new.md: wiki page no topic loads', result.stdout)
        self.assertNotIn('guide.md: wiki page', result.stdout)

    def test_source_aliases_match_disk_spelling(self):
        for actual, configured in [('guide.md', 'Guide.md'), ('cafe\u0301.md', 'café.md')]:
            with self.subTest(configured=configured):
                if actual != 'guide.md':
                    (self.root / 'wiki/guide.md').rename(self.root / 'wiki' / actual)
                if not (self.root / 'wiki' / configured).exists():
                    self.skipTest('requires filesystem aliases')
                result = self.check(source='wiki/' + configured)
                self.assertIn(f'wiki/{configured}: spelling differs from wiki/{actual}', result.stdout)
                self.assertNotIn('wiki page no topic loads', result.stdout)

    def test_exact_or_ambiguous_entries_never_substitute_another_name(self):
        owner = str(self.root)
        entries = {owner: {'wiki'}, str(self.root / 'wiki'): {'Guide.md', 'guide.md'}}
        with patch.object(router, 'same_file', return_value=True) as identity:
            for name in ('guide.md', 'GUIDE.md'):
                mismatches = {}
                path = router.disk_spelling('wiki/' + name, owner, router.PhysicalPath(owner),
                                            (), entries, mismatches)
                self.assertEqual(path, str(self.root / 'wiki' / name))
                self.assertFalse(mismatches)
            identity.assert_not_called()

    def test_distinct_entries_sharing_target_are_not_spelling_aliases(self):
        guide = self.root / 'wiki/guide.md'
        if (self.root / 'wiki/Guide.md').exists():
            self.skipTest('requires a case-sensitive filesystem')
        os.link(guide, self.root / 'wiki/Guide.md')
        try:
            (self.root / 'wiki/GUIDE.md').symlink_to(guide)
        except OSError as error:
            self.skipTest(str(error))
        result = self.check()
        for name in ('Guide.md', 'GUIDE.md'):
            self.assertIn(f'wiki/{name}: wiki page no topic loads', result.stdout)
        self.assertNotIn('spelling differs', result.stdout)

    def test_absolute_inventory_matches_relative_fields(self):
        fields = dict(wikiDir='wiki', historyDir='wiki/history', source='wiki/guide.md',
                      routerFile='wiki/README.md', rootInstructions='AGENTS.md')
        absolute = {key: str(self.root / value) for key, value in fields.items()}
        for settings in (fields, absolute):
            result = self.check(**settings)
            self.assertEqual(result.returncode, 0, result.stdout)
        write_fixture(self.root, 'wiki/new.md', '# New')
        write_fixture(self.root, 'wiki/history/new.md', '# New')
        for settings in (fields, absolute):
            result = self.check(**settings)
            self.assertEqual(result.stdout.count('FAIL'), 2, result.stdout)
            self.assertIn('wiki/new.md: wiki page no topic loads', result.stdout)
            self.assertIn('wiki/history/new.md: history file not indexed', result.stdout)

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
