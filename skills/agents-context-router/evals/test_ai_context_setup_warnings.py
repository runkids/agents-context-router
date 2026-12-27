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

    def test_duplicate_keys_preserve_last_value(self):
        self.write('wiki/guide.md', '# One\nFirst\n# Two\nLast\n')
        config = r'''{"warnings":{"unknownKeys":true},"topics":{
            "guide":{"sources":[{"path":"wiki/guide.md","heading":"One"}]},
            "gu\u0069de":{"sources":[{"path":"wiki/guide.md","heading":"Two"}]}}}'''
        env = {'AI_CONTEXT_ROOT': str(self.root)}
        self.write('wiki/ai-context.json', config)
        self.assertEqual(run_router(SCRIPT, 'check', '--strict', overrides=env).returncode, 0)
        self.write('wiki/ai-context.json', config.replace('"unknownKeys"', '"duplicateKeys":true,"unknownKeys"'))
        result = run_router(SCRIPT, 'check', '--strict', overrides=env)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stdout.endswith('WARN config: duplicate key guide\n1 warning(s)\n'))
        body = run_router(SCRIPT, 'guide', overrides=env).stdout
        self.assertIn('Last', body)
        self.assertNotIn('First', body)

    def test_duplicates_are_local_to_each_object_and_mount(self):
        self.write('wiki/ai-context.json', '{"topics":{},"topics":{},"mounts":{"kb":{"root":"kb"}}}')
        (self.root / 'wiki/guide.md').unlink()
        self.write('kb/AGENTS.md', '')
        self.write('kb/wiki/README.md', '')
        self.write('kb/wiki/ai-context.json', '{"topics":{},"warnings":{"duplicateKeys":false,"duplicateKeys":true},'
                   '"a":{"key":1},"b":{"key":2}}')
        result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        report = json.loads(result.stdout)
        self.assertEqual(report['warnings'], [])
        self.assertEqual(report['mounts'][0]['warnings'],
                         [{'kind': 'key', 'message': 'config: duplicate key duplicateKeys'}])

    def test_final_duplicate_setting_must_be_boolean(self):
        self.write('wiki/ai-context.json', '{"topics":{},"warnings":{"duplicateKeys":true,"duplicateKeys":1}}')
        result = run_router(SCRIPT, 'check', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        self.assertEqual((result.returncode, result.stdout),
                         (1, 'FAIL warnings.duplicateKeys: expected a boolean\n'))

    def test_values_must_be_booleans(self):
        for name in ['shadowedInstructions', 'importedFiles', 'unknownKeys', 'routerTopics']:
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
                         [f'AGENTS.md: imports docs/rules.md ({size} B), which its budget does not count',
                          'AGENTS.md: imports docs/more.md (5 B), which its budget does not count'])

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
        self.write('modules/kb/rules/AGENTS.md', '`inner`\n@more.md\n')
        self.write('modules/kb/rules/more.md', 'More.')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/wiki/inner.md', '# Inner\n')
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        for kernel in ['rules/AGENTS.md', 'rules\\AGENTS.md']:
            with self.subTest(kernel=kernel):
                self.write('modules/kb/wiki/ai-context.json', json.dumps({
                    'rootInstructions': kernel, 'warnings': {'importedFiles': True},
                    'topics': {'inner': {'sources': [{'path': 'wiki/inner.md'}]}}}))
                result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
                self.assertEqual([item['kind'] for item in json.loads(result.stdout)['mounts'][0]['warnings']], ['import'])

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
        self.write('modules/kb/wiki/inner.md', '# Inner\n')
        self.write('modules/kb/wiki/ai-context.json', json.dumps({
            'topics': {'inner': {'sources': [{'path': 'wiki/inner.md'}]}},
            'warnings': {'shadowedInstructions': True, 'routerTopics': True}}))
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        result = run_router(SCRIPT, 'check', '--json', overrides={'AI_CONTEXT_ROOT': str(self.root)})
        data = json.loads(result.stdout)
        self.assertEqual(data['warnings'], [])
        self.assertEqual([(item['kind'], item['file'], item.get('topic')) for item in data['mounts'][0]['warnings']],
                         [('shadow', 'CLAUDE.md', None), ('router', 'wiki/README.md', 'kb/inner')])


if __name__ == '__main__':
    unittest.main()
