"""Opt-in warnings about the config, the router index and competing instruction files."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'
sys.dont_write_bytecode = True
from fixture_helpers import run_router, write_fixture


class SetupWarningTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / 'repo'
        self.cfg = {'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/README.md', '`guide`\n')
        self.write('wiki/guide.md', '# Guide\n')

    def write(self, path, text):
        return write_fixture(self.root, path, text)

    def warnings(self, *names, code=0):
        self.cfg['warnings'] = dict.fromkeys(names, True)
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        self.assertEqual((result.returncode, result.stderr), (code, ''), result.stdout)
        return json.loads(result.stdout)['warnings']

    def shadows(self):
        found = self.warnings('shadowedInstructions')
        self.assertTrue(all(item['kind'] == 'shadow' for item in found))
        return [item['file'] for item in found]

    def test_everything_is_off_by_default(self):
        self.write('CLAUDE.md', 'Rules.\n')
        self.write('docs/rules.md', 'Rules.\n')
        self.write('AGENTS.md', '`guide`\n@docs/rules.md\n')
        self.write('wiki/README.md', '# Router\n')
        self.cfg['typo'] = 1
        self.assertEqual(self.warnings(), [])

    def test_values_must_be_booleans(self):
        for name in ['shadowedInstructions', 'scopedOverrides', 'importedFiles', 'missingImports',
                     'unknownKeys', 'routerTopics']:
            with self.subTest(name=name):
                self.cfg['warnings'] = {name: 1}
                self.write('wiki/ai-context.json', json.dumps(self.cfg))
                result = run_router(SCRIPT, 'check', overrides={'AI_CONTEXT_ROOT': str(self.root)})
                self.assertEqual((result.returncode, result.stdout),
                                 (1, f'FAIL warnings.{name}: expected a boolean\n'))

    def test_shadowing_files(self):
        for name in ['CLAUDE.md', '.claude/CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.override.md']:
            with self.subTest(name=name):
                path = self.write(name, 'See `@AGENTS.md`.\n')
                self.assertEqual(self.shadows(), [name])
                self.cfg['unrouted'] = {name: ' '}
                self.assertEqual(self.shadows(), [name])
                self.cfg['unrouted'] = {name: 'Personal notes.'}
                self.assertEqual(self.shadows(), [])
                del self.cfg['unrouted']
                if name == 'AGENTS.override.md':
                    path.write_text('@AGENTS.md\n')  # Codex shows this line as text.
                    self.assertEqual(self.shadows(), [name])
                    path.unlink()
                    continue
                path.write_text('@' + os.path.relpath(self.root / 'AGENTS.md', path.parent).replace(os.sep, '/'))
                self.assertEqual(self.shadows(), [])
                path.unlink()

    def test_scoped_overrides_follow_only_named_instructions(self):
        self.write('pkg/AGENTS.md', '# Guide\nUse A.\n')
        self.write('pkg/CLAUDE.md', 'Other.\n')
        self.write('other/AGENTS.override.md', 'Unrelated.')
        self.write('other/notes.md', 'Notes.')
        self.cfg['unrouted'] = {}
        self.cfg['topics']['guide']['sources'].extend([
            {'path': 'pkg\\AGENTS.md', 'heading': 'Guide'},
            {'path': 'AGENTS.md'}, {'path': 'other/notes.md'}])
        override = self.write('AGENTS.override.md', 'Use B.\n')
        self.assertEqual(self.warnings('scopedOverrides'), [])
        self.assertEqual(self.shadows(), ['AGENTS.override.md'])
        override.rename(self.root / 'pkg/AGENTS.override.md')
        self.assertEqual(self.shadows(), [])
        expected = [
            {'kind': 'shadow', 'file': 'pkg/AGENTS.override.md',
             'message': 'pkg/AGENTS.override.md: agents may read it instead of pkg/AGENTS.md '
                        '(remove the override or list it under "unrouted" with a reason)'}]
        self.assertEqual(self.warnings('scopedOverrides'), expected)
        self.cfg['topics']['guide']['sources'].append({'path': 'pkg/AGENTS.md'})
        self.assertEqual(self.warnings('scopedOverrides'), expected)
        self.cfg['unrouted']['pkg/AGENTS.override.md'] = ' '
        self.assertEqual(len(self.warnings('scopedOverrides')), 1)
        for pattern in ['pkg/AGENTS.override.md', '*/AGENTS.override.md']:
            self.cfg['unrouted'][pattern] = 'Local rules.'
            self.assertEqual(self.warnings('scopedOverrides'), [])
            del self.cfg['unrouted'][pattern]

    def check_scoped_aliases(self, alias):
        paths = ['pkg/AGENTS.md', alias + '/AGENTS.md']
        expected = min('pkg', (self.root / alias).resolve().name)
        for order in [paths, paths[::-1]]:
            self.cfg['topics']['guide']['sources'][1:] = [{'path': path} for path in order]
            for exempt in [None, 'pkg', alias]:
                with self.subTest(order=order, exempt=exempt):
                    self.cfg['unrouted'] = {exempt + '/AGENTS.override.md': 'Local.'} if exempt else {}
                    items = self.warnings('scopedOverrides')
                    self.assertEqual([w['file'] for w in items], [] if exempt else [expected + '/AGENTS.override.md'])
                    if items:
                        self.assertIn('instead of ' + expected + '/AGENTS.md', items[0]['message'])

    def test_directory_alias_exemptions(self):
        self.write('pkg/AGENTS.md', 'Use A.')
        self.write('pkg/AGENTS.override.md', 'Use B.')
        case_alias = (self.root / 'PKG').exists()
        with self.subTest(alias='alias'):
            try:
                (self.root / 'alias').symlink_to('pkg', target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest('symlinks unavailable')
            self.check_scoped_aliases('alias')
        with self.subTest(alias='PKG'):
            if not case_alias:
                self.skipTest('case-sensitive directory')
            self.check_scoped_aliases('PKG')

        self.cfg['topics']['guide']['sources'][1:] = [{'path': 'pkg/AGENTS.md'}]
        self.cfg['unrouted'] = {'PKG/*.md': 'Local.'}
        items = self.warnings('scopedOverrides')
        self.assertEqual([w['file'] for w in items], ['pkg/AGENTS.override.md'])
        self.cfg['unrouted'] = {'PKG/AGENTS.override.md': 'Local.'}
        items = self.warnings('scopedOverrides')
        self.assertEqual([w['file'] for w in items], [] if case_alias else ['pkg/AGENTS.override.md'])

    def test_kernel_case_alias_is_not_scoped(self):
        if not (self.root / 'agents.md').exists():
            try:
                os.link(self.root / 'AGENTS.md', self.root / 'agents.md')
            except OSError:
                self.skipTest('hard links unavailable')
        self.cfg['rootInstructions'] = 'agents.md'
        self.cfg['topics']['guide']['sources'].append({'path': 'AGENTS.md'})
        self.write('AGENTS.override.md', 'Local.')
        self.assertEqual(self.warnings('scopedOverrides'), [])

    def test_instruction_case_alias(self):
        self.write('pkg/agents.md', 'Use A.')
        self.write('pkg/AGENTS.override.md', 'Use B.')
        self.cfg['topics']['guide']['sources'].append({'path': 'pkg/agents.md'})
        expected = ['pkg/AGENTS.override.md'] if (self.root / 'pkg/AGENTS.md').exists() else []
        self.assertEqual([w['file'] for w in self.warnings('scopedOverrides')], expected)

    def test_import_case_alias(self):
        self.write('AGENTS.md', '`guide` @leaf.md @LEAF.md')
        self.write('leaf.md', 'Leaf.')
        if not (self.root / 'LEAF.md').exists():
            self.write('LEAF.md', 'Another.')
            self.assertEqual(len(self.warnings('importedFiles')), 2)
        else:
            self.assertEqual(len(self.warnings('importedFiles')), 1)

    def test_hard_link_alias_counts_once_but_imports_from_both_folders(self):
        self.write('AGENTS.md', '`guide` @a/page.md @b/page.md')
        page = self.write('a/page.md', '@leaf.md')
        self.write('a/leaf.md', 'A.')
        self.write('b/leaf.md', 'B.')
        try:
            os.link(page, self.root / 'b/page.md')
        except OSError:
            self.skipTest('hard links unavailable')
        items = self.warnings('importedFiles')
        self.assertEqual([w['file'] for w in items], ['AGENTS.md', 'a/page.md', 'b/page.md'])
        self.assertIn('imports a/page.md (8 B)', items[0]['message'])

    def test_scoped_override_beside_a_custom_kernel(self):
        self.cfg['rootInstructions'] = 'pkg/KERNEL.md'
        (self.root / 'AGENTS.md').unlink()
        self.write('pkg/KERNEL.md', '`guide`\n')
        self.cfg['topics']['guide']['sources'].append({'path': 'pkg/AGENTS.md'})
        self.write('pkg/AGENTS.md', 'Use A.\n')
        self.write('pkg/AGENTS.override.md', 'Use B.\n')
        items = self.warnings('shadowedInstructions', 'scopedOverrides')
        self.assertEqual([(w['kind'], w['file']) for w in items], [('shadow', 'pkg/AGENTS.override.md')])
        self.assertIn('instead of pkg/AGENTS.md', items[0]['message'])

    def test_scoped_override_uses_the_named_folder_for_symlinks(self):
        self.cfg['topics']['guide']['sources'].append({'path': 'pkg/AGENTS.md'})
        override = self.write('pkg/AGENTS.override.md', 'Other.\n')
        try:
            (override.parent / 'AGENTS.md').symlink_to('../wiki/guide.md')
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        self.assertEqual([w['file'] for w in self.warnings('scopedOverrides')], ['pkg/AGENTS.override.md'])
        override.unlink()
        override.symlink_to('AGENTS.md')
        self.assertEqual(self.warnings('scopedOverrides'), [])

    @unittest.skipUnless(os.name == 'posix', 'POSIX resolves symlinks before parent steps')
    def test_scoped_override_after_a_directory_symlink_and_parent_step(self):
        (self.root / 'pkg/sub').mkdir(parents=True)
        self.write('pkg/AGENTS.md', 'Rules.')
        self.write('pkg/AGENTS.override.md', 'Other.')
        try:
            (self.root / 'alias').symlink_to('pkg/sub', target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        self.cfg['unrouted'] = {'pkg/AGENTS.md': 'Routed through the directory symlink.'}
        self.cfg['topics']['guide']['sources'].append({'path': 'alias/../AGENTS.md'})
        self.assertEqual([w['file'] for w in self.warnings('scopedOverrides')], ['pkg/AGENTS.override.md'])

    def test_scoped_folder_must_be_inside_even_if_its_source_points_back(self):
        override = self.write('../outside/AGENTS.override.md', 'Other.')
        try:
            (override.parent / 'AGENTS.md').symlink_to(self.root / 'wiki/guide.md')
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        self.cfg['topics']['guide']['sources'].append({'path': '../outside/AGENTS.md'})
        self.assertEqual(self.warnings('scopedOverrides'), [])

    def test_one_claude_file_that_reaches_the_kernel_is_enough(self):
        self.write('CLAUDE.local.md', 'Mine.\n')
        self.write('CLAUDE.md', 'Read @docs/all.md, then work.\n')
        self.write('docs/all.md', '@../AGENTS.md\n')
        self.assertEqual(self.shadows(), [])
        self.write('AGENTS.override.md', 'Other.\n')
        self.assertEqual(self.shadows(), ['AGENTS.override.md'])

    def test_kernel_itself_and_symlinks_do_not_shadow(self):
        self.write('CLAUDE.md', '`guide`\n')
        (self.root / 'AGENTS.md').unlink()
        self.cfg['rootInstructions'] = 'CLAUDE.md'
        self.assertEqual(self.shadows(), [])
        del self.cfg['rootInstructions']
        (self.root / 'CLAUDE.md').rename(self.root / 'AGENTS.md')
        try:
            (self.root / 'CLAUDE.md').symlink_to('AGENTS.md')
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        self.assertEqual(self.shadows(), [])

    def test_imports_name_the_file_and_size(self):
        self.write('AGENTS.md', '`guide` @docs/rules.md.\n@missing.md @someone me@docs/rules.md\n'
                                '`@docs/code.md`\n```\n@docs/code.md\n```\n@../outside.md\n')
        self.write('docs/rules.md', 'x' * 9000 + '\n@more.md @../AGENTS.md\n')
        self.write('docs/more.md', 'More.')
        self.write('docs/code.md', 'Code.')
        self.write('../outside.md', 'Outside.')
        size = (self.root / 'docs/rules.md').stat().st_size
        self.assertEqual([item['message'] for item in self.warnings('importedFiles')],
                         [f'AGENTS.md:1: imports docs/rules.md ({size} B), which the root budget does not count',
                          'docs/rules.md:2: imports docs/more.md (5 B), which the root budget does not count'])

    def test_first_import_site_follows_the_leaf(self):
        self.write('AGENTS.md', '@a.md\n@b.md\n`guide`')
        self.write('leaf.md', 'Leaf.')
        for first in ['a.md', 'b.md']:
            self.write('a.md', '@leaf.md' if first == 'a.md' else 'Nothing.')
            self.write('b.md', '@leaf.md' if first == 'b.md' else 'Nothing.')
            items = self.warnings('importedFiles')
            self.assertEqual([(w['file'], w['line']) for w in items],
                             [('AGENTS.md', 1), ('AGENTS.md', 2), (first, 1)])
            self.assertIn('imports leaf.md (5 B)', items[-1]['message'])

        self.write('a.md', '@leaf.md')
        self.assertEqual([w['file'] for w in self.warnings('importedFiles')], ['AGENTS.md', 'AGENTS.md', 'a.md'])

    def test_import_through_missing_directory_uses_native_lookup(self):
        self.write('AGENTS.md', '`guide`\n@./absent/../rules.md\n')
        self.write('rules.md', 'Rules.')
        expected = 'import' if (self.root / 'absent/../rules.md').is_file() else 'missingImport'
        items = self.warnings('importedFiles', 'missingImports')
        self.assertEqual([w['kind'] for w in items], [expected])

    def test_missing_imports_are_explicit_and_independent(self):
        parent = self.write('docs', 'Regular file.')
        self.write('AGENTS.md', '`guide`\n@./docs/page.md\n')
        items = self.warnings('missingImports')
        self.assertEqual(items, [{'kind': 'missingImport', 'file': 'AGENTS.md', 'line': 2,
                                  'message': 'AGENTS.md:2: missing import @./docs/page.md'}])
        parent.unlink()

        self.write('AGENTS.md', '\ufeff@./rules.md\n`guide`\n')
        rules = self.write('rules.md', 'Rules.')
        items = self.warnings('importedFiles', 'missingImports')
        self.assertEqual(items, [{'kind': 'import', 'file': 'AGENTS.md', 'line': 1,
                                  'message': 'AGENTS.md:1: imports rules.md (6 B), which the root budget does not count'}])
        rules.unlink()
        items = self.warnings('missingImports')
        self.assertEqual([(w['kind'], w['file'], w['line']) for w in items], [('missingImport', 'AGENTS.md', 1)])

        self.write('AGENTS.md', '`guide`\n@./rules.md\n@./docs\n@../outside.md\n'
                                'See @./example.md here.\n@reader\n@bare.md\n@docs/a.md.\n')
        self.write('docs/a.md', 'Start `code\n@./code.md\nend` <!-- note\n@./comment.md\n-->\n'
                                '  @../gone.md  \n@../AGENTS.md\n')
        rules = self.write('rules.md', 'Rules.')
        self.assertEqual([w['line'] for w in self.warnings('missingImports')], [6])
        rules.unlink()
        self.assertEqual([w['kind'] for w in self.warnings('importedFiles')], ['import'])
        self.assertEqual(self.warnings(), [])
        items = self.warnings('missingImports')
        self.assertEqual([(w['kind'], w['file'], w['line'], w['message']) for w in items], [
            ('missingImport', 'AGENTS.md', 2, 'AGENTS.md:2: missing import @./rules.md'),
            ('missingImport', 'docs/a.md', 6, 'docs/a.md:6: missing import @../gone.md')])

    def test_shadow_message_names_a_working_fix(self):
        for name, remedy in [('CLAUDE.md', '@AGENTS.md,'), ('.claude/CLAUDE.md', '@../AGENTS.md,'),
                             ('AGENTS.override.md', '(remove the override or')]:
            with self.subTest(name=name):
                path = self.write(name, 'Local.\n')
                self.assertIn(remedy, self.warnings('shadowedInstructions')[0]['message'])
                path.unlink()

    def test_commented_import_does_not_count(self):
        for text in ['Local.\n<!-- @AGENTS.md -->\n', 'Local. <!-- @AGENTS.md -->\n', 'Local. <!--\n@AGENTS.md\n-->\n']:
            with self.subTest(text=text):
                self.write('CLAUDE.md', text)
                self.assertEqual(self.shadows(), ['CLAUDE.md'])
        self.write('CLAUDE.md', 'Local. <!-- note -->\n@AGENTS.md\n')
        self.assertEqual(self.shadows(), [])

    def test_hard_link_to_the_kernel_does_not_shadow(self):
        try:
            os.link(self.root / 'AGENTS.md', self.root / 'AGENTS.override.md')
        except (OSError, NotImplementedError):
            self.skipTest('hard links unavailable')
        self.assertEqual(self.shadows(), [])
        (self.root / 'AGENTS.override.md').unlink()
        self.write('AGENTS.override.md', (self.root / 'AGENTS.md').read_text())
        self.assertEqual(self.shadows(), ['AGENTS.override.md'])

    def test_inline_code_does_not_span_blocks(self):
        self.write('more.md', 'More.')
        for text, count in [('# A \\`\n@more.md\n# B \\`\n', 1), ('# A `\n@more.md\n# B `\n', 1),
                            ('A ` @more.md `\n', 0), ('A \\` @more.md \\`\n', 1)]:
            with self.subTest(text=text):
                self.write('AGENTS.md', text + '\n`guide`\n')
                self.assertEqual(len(self.warnings('importedFiles')), count)

    def test_mounted_kernel_accepts_backslashes(self):
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.write('modules/kb/rules/AGENTS.md', '`inner`\n@more.md\n@./gone.md\n')
        self.write('modules/kb/rules/more.md', 'More.')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/wiki/inner.md', '# Inner\n')
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        for kernel in ['rules/AGENTS.md', 'rules\\AGENTS.md']:
            with self.subTest(kernel=kernel):
                self.write('modules/kb/wiki/ai-context.json', json.dumps({
                    'rootInstructions': kernel, 'warnings': {'importedFiles': True, 'missingImports': True},
                    'topics': {'inner': {'sources': [{'path': 'wiki/inner.md'}]}}}))
                result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
                items = json.loads(result.stdout)['mounts'][0]['warnings']
                self.assertEqual([(w['kind'], w['file'], w['line']) for w in items],
                                 [('import', kernel, 2), ('missingImport', kernel, 3)])

    def test_unknown_keys_suggest_a_known_one(self):
        self.cfg.update(stripFrontMatter=True, budgets={'defaultTopicMaxByte': 10}, zzz=1)
        self.cfg['topics']['guide']['maxByte'] = 10
        self.cfg['topics']['guide']['sources'][0]['headings'] = 'Guide'
        self.assertEqual([item['message'] for item in self.warnings('unknownKeys')], [
            'config: unknown key stripFrontMatter (did you mean stripFrontmatter?)',
            'config: unknown key zzz',
            'config: unknown key budgets.defaultTopicMaxByte (did you mean defaultTopicMaxBytes?)',
            'config: unknown key topics.guide.maxByte (did you mean maxBytes?)',
            'config: unknown key topics.guide.sources[0].headings (did you mean heading?)'])

    def test_known_keys_are_accepted(self):
        self.cfg.update(rootInstructions='AGENTS.md', wikiDir='wiki', historyDir='wiki/history',
                        routerFile='wiki/README.md', indexed=[], skipDirs=[], unrouted={}, mounts={},
                        stripFrontmatter=False, compactPathLinks=False, okfReservedPages=False,
                        budgets={'rootInstructionsMaxBytes': 8192, 'defaultTopicMaxBytes': 16384})
        self.cfg['topics']['guide'].update(description='Guide', maxBytes=100)
        self.cfg['topics']['guide']['sources'][0].update(heading='Guide', frontmatter=True, stripFrontmatter=True)
        self.assertEqual(self.warnings('unknownKeys'), [])

    def test_topics_missing_from_the_router_file(self):
        self.write('wiki/README.md', 'guide\n')
        self.assertEqual(self.warnings('routerTopics'),
                         [{'kind': 'router', 'topic': 'guide', 'file': 'wiki/README.md',
                           'message': 'guide: not listed in wiki/README.md'}])
        self.write('wiki/README.md', '| `guide` |\n')
        self.assertEqual(self.warnings('routerTopics'), [])
        (self.root / 'wiki/README.md').unlink()
        self.assertEqual(self.warnings('routerTopics', code=1), [])

    def test_a_mount_uses_its_own_settings(self):
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.write('modules/kb/AGENTS.md', '`inner`\n')
        self.write('modules/kb/CLAUDE.md', 'Rules.\n')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/pkg/AGENTS.md', '# Inner\n')
        self.write('modules/kb/pkg/AGENTS.override.md', 'Override.\n')
        self.write('modules/kb/wiki/ai-context.json', json.dumps({
            'topics': {'inner': {'sources': [{'path': 'pkg/AGENTS.md'}]}},
            'warnings': {'shadowedInstructions': True, 'scopedOverrides': True, 'routerTopics': True}}))
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        data = json.loads(result.stdout)
        self.assertEqual(data['warnings'], [])
        self.assertEqual([(item['kind'], item['file'], item.get('topic')) for item in data['mounts'][0]['warnings']],
                         [('shadow', 'CLAUDE.md', None), ('shadow', 'pkg/AGENTS.override.md', None),
                          ('router', 'wiki/README.md', 'kb/inner')])


if __name__ == '__main__':
    unittest.main()
