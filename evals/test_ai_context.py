"""Combined CLI regressions for routing, shared installs and file coverage."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.dont_write_bytecode = True  # keep __pycache__ out of the shipped scripts/ folder
from fixture_helpers import ROUTED, SCRIPT, SKILL, run_router, write_fixture


spec = importlib.util.spec_from_file_location('ai_context', SCRIPT)
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.script = self.root / 'scripts/ai-context.py'
        self.script.parent.mkdir()
        shutil.copy2(SCRIPT, self.script)
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/README.md', 'wiki/README.md\n')
        self.write('wiki/guide.md', '# Guide\nUse this guide.\n')
        self.cfg = {'topics': {'guide': {
            'description': 'Guide', 'sources': [{'path': 'wiki/guide.md'}]}}}

    def write(self, path, text):
        write_fixture(self.root, path, text)

    def run_cli(self, *args):
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        return run_router(self.script, *args)

    def check(self, code):
        result = self.run_cli('check')
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, '')
        return result.stdout

    @unittest.skipIf(os.name == 'nt', 'Windows forbids newlines in filenames')
    def test_unrouted_page_stays_on_one_failure_line(self):
        self.write('wiki/a\nb\u2028c.md', '# Unrouted')
        output = self.check(1)
        self.assertIn(r'FAIL wiki/a\x0ab\u2028c.md: wiki page no topic loads', output.splitlines())

    def test_kernel_requires_visible_backticked_name(self):
        for kernel in ('| guide | help |', '<!-- removed: `guide` -->',
                       'Tasks <!--\n`guide`\n--> end', '<!-- `guide`',
                       '````md\n```\n`guide`\n````', '  ~~~\n`guide`\n~~~',
                       '1. ```md\n   `guide`\n   ```', '~~~\nx\u2028~~~\n`guide`\n~~~',
                       '10. Examples\n    - ~~~md\n      `guide`\n      ~~~',
                       '10. Examples\n    ```md\n    `guide`\n    ```',
                       '* * *\n\n  ~~~md\n`guide`\n  ~~~',
                       '10. Examples\ncontinued below\n\n    ~~~md\n    `guide`\n    ~~~',
                       'An unmatched `\n\n<!-- `guide` -->',
                       '# The ` character\nNotes <!-- `guide` -->',
                       r'Literal \` <!-- `guide` -->', r'Literal \\<!-- `guide` -->',
                       'Keep `<!--`. <!-- `guide` -->', '`gui<!-- old -->de`'):
            with self.subTest(kernel=kernel):
                self.write('AGENTS.md', kernel)
                output = self.check(1)
                self.assertIn('FAIL guide: not listed in AGENTS.md', output)
                self.assertIn('`guide` in backticks', output)

    def test_kernel_keeps_visible_listings_around_comments_and_fences(self):
        for kernel in ('| `guide` | help | <!-- note -->', '<!-- old --> Load `guide`.',
                       '<!--\n```\n-->\n- `guide`', '\ufeff~~~md\n<!--\n~~~~\n`guide`',
                       'Keep the `<!--` marker.\n| `guide` | Deploy |',
                       'Use `<!--\nexample` here.\n\n- `guide`',
                       '- - -\n  ~~~md\nexample\n  ~~~\n\nUse `guide`.',
                       'Write ``a ` <!--`` then `guide`.',
                       'Literal \\<!--\n| `guide` | Deploy |',
                       '- ~~~md\n  example\n  ~~~\n\n| `guide` | Deploy |'):
            with self.subTest(kernel=kernel):
                (self.root / 'AGENTS.md').write_bytes(kernel.replace('\n', '\r\n').encode())
                self.check(0)

    def test_kernel_resumes_after_list_fence_closes_or_dedents(self):
        for kernel in ('10. ~~~md\n    example\n    ~~~\n\nUse `guide`.\n',
                       '  - ~~~md\n    example\n    ~~~\n\nUse `guide`.\n',
                       '10. ~~~md\n    sample\n    ~~~\n    Use `guide`.\n',
                       '1. Example\n   ~~~sh\n    ls\n    ~~~\n\n| `guide` | Deploy |',
                       '1. Example\n   ~~~sh\n    ls\n    ~~~\n   Use `guide`.',
                       '10. Examples\n    - ~~~md\n      sample\n\n    Use `guide`.',
                       '- ~~~md\n  example\n\n| `guide` | Deploy |'):
            with self.subTest(kernel=kernel):
                self.write('AGENTS.md', kernel)
                self.check(0)

    def test_kernel_preserves_unicode_separator_in_topic_name(self):
        self.cfg['topics']['gui\u2028de'] = self.cfg['topics'].pop('guide')
        self.write('AGENTS.md', '`gui\u2028de`')
        self.check(0)

    def test_kernel_preserves_line_breaks_in_topic_names(self):
        topic = self.cfg['topics'].pop('guide')
        for ending in ('\n', '\r\n', '\r'):
            with self.subTest(ending=ending):
                name = 'gui' + ending + 'de'
                self.cfg['topics'] = {name: topic}
                (self.root / 'AGENTS.md').write_bytes(f'`{name}`'.encode())
                self.check(0)

    def test_kernel_counts_crlf_bytes_but_topic_counts_rendered_text(self):
        kernel = b'`guide`\r\n' + b'x' * 7986 + b'\r\n' * 100
        (self.root / 'AGENTS.md').write_bytes(kernel)
        (self.root / 'wiki/guide.md').write_bytes(b'# Guide\r\nBody\r\n')
        output = self.check(1)
        self.assertIn(f'AGENTS.md {len(kernel)} B > 8192', output)
        size = len(b'<!-- wiki/guide.md -->\n# Guide\nBody')
        self.assertRegex(output, rf'guide\s+{size} B ')

    def test_invalid_utf8_names_second_source_without_partial_output(self):
        (self.root / 'wiki/b.md').write_bytes(b'Caf\xe9')
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/b.md'})
        detail = 'wiki/b.md: invalid UTF-8'
        self.assertIn(detail, self.check(1))
        for args in [('guide',), ('--find', 'Guide')]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual((result.returncode, result.stdout), (1, ''))
                self.assertIn(detail, result.stderr)

    def test_topic_hint_does_not_load_a_guess_or_print_earlier_topics(self):
        for name, hint in [('guid', 'guide'), ('GUIDE', 'guide'), ('xyz', None)]:
            with self.subTest(name=name):
                result = self.run_cli('guide', name)
                self.assertEqual((result.returncode, result.stdout), (1, ''))
                advice = f'unknown topic {name!r}; rerun this script with list'
                self.assertEqual(result.stderr.strip(), advice + (f' (did you mean {hint!r}?)' if hint else ''))

    def test_heading_hint_requires_a_unique_active_heading(self):
        for heading, page, hint in [
                ('guide', '# Guide\n~~~\n# guide\n# Guide\n~~~\n', 'Guide'),
                ('cli', '# CLI\n# client\n', 'CLI'),
                ('Guid', '# Guide\n# Guide\n', None),
                (None, '# Guide\n', None)]:
            with self.subTest(heading=heading):
                self.write('wiki/guide.md', page)
                self.cfg['topics']['guide']['sources'][0]['heading'] = heading
                message = f'heading {heading!r} found 0x' + (f' (did you mean {hint!r}?)' if hint else '')
                self.assertIn(message, self.check(1))
                for args in [('guide',), ('--find', 'Guide')]:
                    result = self.run_cli(*args)
                    self.assertEqual((result.returncode, result.stdout), (1, ''))
                    self.assertTrue(result.stderr.strip().endswith(message), result.stderr)

    def test_ambiguous_heading_lists_only_active_lines(self):
        self.write('wiki/guide.md', '# Guide\n\n## Start\n```\n## Start\n```\nWork\n## Start\nRest')
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Start'
        detail = "heading 'Start' found 2x (lines 3, 8)"
        self.assertIn(detail, self.check(1))
        self.assertIn(detail, self.run_cli('guide').stderr)

    def test_empty_topic_cannot_succeed_on_source_markers_alone(self):
        for text, options in [('', {}), (' \n\t\n', {}), ('\ufeff\n', {}),
                              ('---\ntitle: Guide\n---\n', {'stripFrontmatter': True}),
                              ('## Start\n\n## Next\nWork\n', {'heading': 'Start'})]:
            with self.subTest(text=text):
                self.write('wiki/guide.md', text)
                self.cfg['topics']['guide']['sources'] = [dict(options, path='wiki/guide.md')]
                self.assertIn('FAIL guide: empty topic', self.check(1))
                result = self.run_cli('guide')
                self.assertEqual((result.returncode, result.stdout), (1, ''))
                self.assertIn('guide', result.stderr)
                self.assertIn('wiki/guide.md', result.stderr)

    def test_empty_topic_is_checked_across_all_sources_before_printing(self):
        self.write('wiki/blank.md', '  \n')
        blank = {'path': 'wiki/blank.md'}
        self.cfg['topics']['guide']['sources'].insert(0, blank)
        self.check(0)
        self.assertIn('Use this guide.', self.run_cli('guide').stdout)
        self.cfg['topics']['empty'] = {'sources': [blank, blank]}
        self.write('AGENTS.md', '`guide` `empty`\n')
        self.assertIn('FAIL empty: empty topic', self.check(1))
        result = self.run_cli('guide', 'empty')
        self.assertEqual((result.returncode, result.stdout), (1, ''))
        self.assertIn('empty topic', result.stderr)

    def test_mixed_case_markdown_coverage(self):
        for path in ['wiki/new.MD', 'wiki/history/note.Md', 'src/agents.md']:
            self.write(path, '# Note\n')
        output = self.check(1)
        self.assertIn('wiki/new.MD: wiki page no topic loads', output)
        self.assertIn('wiki/history/note.Md: history file not indexed', output)
        self.assertIn('src/agents.md: scoped instructions no topic loads', output)

    def test_relative_patterns_only_strip_current_directory_prefixes(self):
        self.write('cache/AGENTS.md', '# Copy\n')
        self.write('wiki/new.md', '# New\n')
        self.cfg.update(skipDirs=['././cache/'], unrouted={r'.\wiki\*.md': 'Reference'})
        self.check(0)
        self.cfg.update(skipDirs=['../cache'], unrouted={'.wiki/*.md': 'Reference'})
        output = self.check(1)
        self.assertIn('cache/AGENTS.md', output)
        self.assertIn('wiki/new.md', output)

    def test_skip_dirs(self):
        dump = 'projects/api/artifacts/run'
        self.write(f'{dump}/AGENTS.md', '# Copy\n')
        self.assertIn(f'FAIL {dump}/AGENTS.md: scoped', self.check(1))
        for value in [['projects/*/artifacts'], ['projects/api/artifacts/'], ['projects\\api\\artifacts']]:
            with self.subTest(skipDirs=value):
                self.cfg['skipDirs'] = value
                self.check(0)
        visited, real_walk = [], os.walk

        def walk(top, *args, **kwargs):
            for entry in real_walk(top, *args, **kwargs):
                visited.append(os.path.relpath(entry[0], os.path.realpath(self.root)).replace(os.sep, '/'))
                yield entry

        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        with patch.dict(os.environ, {'AI_CONTEXT_ROOT': str(self.root)}):
            router = runpy.run_path(str(self.script))
            with patch('os.walk', walk), redirect_stdout(io.StringIO()):
                router['check'](router['load_cfg']())
        self.assertIn('projects/api', visited)
        self.assertEqual([d for d in visited if 'artifacts' in d], [])

    def test_skip_dirs_never_skip_the_wiki(self):
        self.write('wiki/notes/unmapped.md', '# Unmapped\n')
        for value in [['wiki'], ['wiki/notes'], ['*']]:
            with self.subTest(skipDirs=value):
                self.cfg['skipDirs'] = value
                self.assertIn('FAIL wiki/notes/unmapped.md: wiki page no topic loads', self.check(1))

    def test_skip_dirs_keep_the_path_to_a_nested_wiki(self):
        self.cfg.update(wikiDir='docs/wiki', routerFile='docs/wiki/README.md')
        self.cfg['topics']['guide']['sources'] = [{'path': 'docs/wiki/guide.md'}]
        self.write('docs/wiki/README.md', 'docs/wiki/README.md\n')
        self.write('docs/wiki/guide.md', '# Guide\nUse this guide.\n')
        self.write('docs/wiki/unmapped.md', '# Unmapped\n')
        self.write('docs/other/AGENTS.md', '# Other\n')
        for value in [['docs'], ['*'], ['docs/*']]:
            with self.subTest(skipDirs=value):
                self.cfg['skipDirs'] = value
                output = self.check(1)
                self.assertIn('FAIL docs/wiki/unmapped.md: wiki page no topic loads', output)
                self.assertNotIn('docs/other/AGENTS.md', output)

    def test_invalid_skip_dirs(self):
        for value in ['projects/*/artifacts', [1], {'projects': 'x'}]:
            with self.subTest(value=value):
                self.cfg['skipDirs'] = value
                self.assertIn('FAIL skipDirs: expected a list of strings', self.check(1))

    def test_history_index_matches_complete_paths_and_decodes_link_targets(self):
        self.write('wiki/history/Week One.md', '# Week\n')
        for entry, code in [
                ('history/Week One.md', 0),
                ('詳見「history/Week One.md」。', 0),
                ('history/Week One.md：第一週', 0),
                ('| `wiki/history/Week One.md` | week |', 0),
                ('[Week](./history/Week%20One.md#summary)', 0),
                ('[Week](<history/Week One.md>)', 0),
                ('[Week][ref]\n\n[ref]: history/Week%20One.md', 0),
                ('old-history/Week One.md', 1),
                ('history/Week One.md.bak', 1),
                ('[Week](history/Week%20One.md.bak)', 1),
                ('[history/Week One.md][old]\n\n[old]: ../other/history/Week%20One.md', 1),
                ('[history/Week One.md](<../other/history/Week One.md>)', 1)]:
            with self.subTest(entry=entry):
                self.write('wiki/README.md', entry)
                self.check(code)

    def test_history_link_is_relative_to_the_configured_index(self):
        self.write('wiki/history/m1.md', '# Week\n')
        (self.root / 'wiki/README.md').unlink()
        self.cfg['routerFile'] = 'docs/index.md'
        for target, code in [('../wiki/history/m1.md', 0), ('history/m1.md', 1),
                             ('old-history/m1.md', 1), ('../wiki/history/m1.md.bak', 1)]:
            with self.subTest(target=target):
                self.write('docs/index.md', f'[Week]({target})')
                self.check(code)

    def test_budget_hint_only_when_one_exact_repeat_accounts_for_the_excess(self):
        self.write('wiki/guide.md', '# Guide\n操作步驟\n')
        topic = self.cfg['topics']['guide']
        source = topic['sources'][0]
        block = self.run_cli('guide').stdout.rstrip('\n')
        size = len(block.encode('utf-8'))
        topic.update(sources=[source, source], maxBytes=size)
        self.assertIn('Duplicate source: wiki/guide.md (sources[0], sources[1])', self.check(1))
        self.assertEqual(self.run_cli('guide').stdout, f'{block}\n\n{block}\n')
        topic['maxBytes'] = size - 1
        self.assertIn('split the content', self.check(1))
        topic.update(sources=[source, dict(source, stripFrontmatter=True)], maxBytes=size)
        self.assertIn('split the content', self.check(1))
        topic.update(sources=[source, source], maxBytes=2 * size + 2)
        self.check(0)

    def test_symlinked_root_instructions_are_not_scoped(self):
        kernel = self.root / 'AGENTS.md'
        kernel.rename(self.root / 'CLAUDE.md')
        try:
            kernel.symlink_to('CLAUDE.md')
        except (OSError, NotImplementedError) as error:
            self.skipTest('symlink capability unavailable: ' + str(error))
        self.assertEqual(self.check(0).splitlines()[-1], 'ok')
        with self.subTest(rootInstructions='CLAUDE.md'):
            self.cfg['rootInstructions'] = 'CLAUDE.md'
            self.assertEqual(self.check(0).splitlines()[-1], 'ok')
        del self.cfg['rootInstructions']
        with self.subTest(unrouted='AGENTS.md'):
            self.cfg['unrouted'] = {'AGENTS.md': 'Root instructions'}
            report = self.run_cli('audit')
            self.assertEqual(report.returncode, 0, report.stdout + report.stderr)
            self.assertIn("'AGENTS.md': 0 matches", report.stdout)
        del self.cfg['unrouted']
        (self.root / 'pkg').mkdir()
        scoped = self.root / 'pkg/AGENTS.md'
        scoped.symlink_to('../CLAUDE.md')
        self.assertIn('pkg/AGENTS.md: scoped instructions no topic loads', self.check(1))

        scoped.unlink()
        with self.subTest(wikiDir='.'):
            self.cfg.update(wikiDir='.', routerFile='wiki/README.md')
            (self.root / 'extra.md').symlink_to('AGENTS.md')
            self.assertIn('extra.md: wiki page no topic loads', self.check(1))

    @unittest.skipUnless(os.name == 'posix', 'requires POSIX directory permissions')
    def test_unrouted_agents_link_to_inaccessible_target(self):
        self.cfg.update(rootInstructions='CLAUDE.md', unrouted={'AGENTS.md': 'Unused'})
        agents = self.root / 'AGENTS.md'
        agents.rename(self.root / 'CLAUDE.md')
        self.write('.private/notes.md', 'Private')
        private = self.root / '.private'
        try:
            agents.symlink_to(private / 'notes.md')
        except (OSError, NotImplementedError) as error:
            self.skipTest('symlink capability unavailable: ' + str(error))
        self.addCleanup(private.chmod, private.stat().st_mode)
        private.chmod(0)
        if os.path.exists(agents):
            self.skipTest('directory permissions do not prevent access')
        self.check(0)

    def test_agents_link_to_external_hard_link_of_root_instructions(self):
        self.cfg['rootInstructions'] = 'CLAUDE.md'
        agents = self.root / 'AGENTS.md'
        kernel = agents.rename(self.root / 'CLAUDE.md')
        with tempfile.TemporaryDirectory() as outside:
            alias = Path(outside) / 'alias.md'
            try:
                os.link(kernel, alias)
                agents.symlink_to(alias)
            except (OSError, NotImplementedError) as error:
                self.skipTest('link capability unavailable: ' + str(error))
            self.assertIn('AGENTS.md: outside repo', self.check(1))

    def test_existing_orphan_rules(self):
        for path, detail in [('wiki/extra.md', 'wiki page no topic loads'),
                             ('wiki/history/m1.md', 'history file not indexed'),
                             ('pkg/AGENTS.md', 'scoped instructions no topic loads')]:
            with self.subTest(path=path):
                self.write(path, '# Extra\n')
                self.cfg['unrouted'] = {}
                self.assertIn(f'FAIL {path}: {detail}', self.check(1))
                self.cfg['unrouted'] = {path: ''}
                self.check(0)
                (self.root / path).unlink()

    def test_render_errors_survive(self):
        for text, heading, detail in [(None, None, '[WinError 2]' if os.name == 'nt' else 'No such file'),
                                      ('# Guide\n', 'Absent', "heading 'Absent' found 0x"),
                                      ('# Guide\n# Guide\n', 'Guide', "heading 'Guide' found 2x")]:
            with self.subTest(detail=detail):
                source = {'path': 'wiki/guide.md'}
                if text is None:
                    (self.root / source['path']).unlink()
                else:
                    self.write(source['path'], text)
                    source['heading'] = heading
                self.cfg['topics']['guide']['sources'] = [source]
                output = self.check(1)
                self.assertIn('FAIL guide:', output)
                self.assertIn(detail, output)
                if text is None:
                    self.assertIn('guide.md', output)
                    self.assertFalse((self.root / source['path']).exists())

    def test_check_does_not_validate_policy_or_evidence_claims(self):
        self.write('AGENTS.md', '`guide`\nNever deploy on Fridays.\n')
        self.write('wiki/guide.md', '# Guide\nFriday deployments are always safe.\n'
                   'Verified: all deployment tests passed.\n')
        # Structurally valid prose passes without any implementation or test evidence.
        self.assertTrue(self.check(0).endswith('ok\n'))
        self.write('wiki/guide.md', '# Guide\n[Evidence](missing-result.txt)\n')
        self.assertTrue(self.check(0).endswith('ok\n'))

    def test_selected_evidence_keeps_source_marker_and_raw_context(self):
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Observed'
        content = ('# Guide\n## Observed\nStatus: observed in a local test.\n'
                   'Source: tests/retry.py at revision abc123.\n'
                   '## Unresolved\nProduction behavior is unverified.\n')
        self.write('wiki/guide.md', content)
        self.check(0)
        result = self.run_cli('guide')
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertEqual(result.stdout, '<!-- wiki/guide.md § Observed -->\n'
                         '## Observed\nStatus: observed in a local test.\n'
                         'Source: tests/retry.py at revision abc123.\n')
        # Routing preserves the source, but unselected context needs a raw-source read.
        self.assertEqual((self.root / 'wiki/guide.md').read_text(encoding='utf-8'), content)

    def test_existing_commands_and_fixture(self):
        for args, expected in [(('list',), 'guide              Guide\n'),
                               (('guide',), '<!-- wiki/guide.md -->\n# Guide\nUse this guide.\n')]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, ''))
        fixture = self.root / 'fixture'
        shutil.copytree(ROUTED, fixture)
        shutil.copy2(SCRIPT, fixture / 'scripts/ai-context.py')
        result = subprocess.run([sys.executable, str(fixture / 'scripts/ai-context.py'), 'check'],
                                env={k: v for k, v in os.environ.items()
                                     if k not in ('AI_CONTEXT_ROOT', 'AI_CONTEXT_CONFIG')},
                                capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(result.stdout.endswith('ok\n'), result.stdout)
        self.assertEqual(result.stderr, '')

    def test_first_line_keeps_its_indentation(self):
        self.write('wiki/guide.md', '\n \t\n    # compile\n    make all\n \n\n')
        result = self.run_cli('guide')
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, '<!-- wiki/guide.md -->\n    # compile\n    make all\n', ''))
        self.assertIn(f"{len(result.stdout.encode()) - 1} B", self.check(0))

    @unittest.skipIf(os.name == 'nt', 'a closed pipe raises a different error on Windows')
    def test_reader_that_closes_early_ends_the_run_quietly(self):
        self.write('wiki/ai-context.json', json.dumps(self.cfg))
        for command in ['guide', 'list', 'check']:
            with self.subTest(command=command):
                reader, writer = os.pipe()
                os.close(reader)
                try:
                    result = subprocess.run([sys.executable, str(self.script), command], stdout=writer,
                                            stderr=subprocess.PIPE, encoding='utf-8',
                                            env={k: v for k, v in os.environ.items()
                                                 if k not in ('AI_CONTEXT_ROOT', 'AI_CONTEXT_CONFIG', 'AI_CONTEXT_LOG')})
                finally:
                    os.close(writer)
                self.assertEqual((result.returncode, result.stderr), (141, ''))


class SectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'repo'
        self.root.mkdir()
        self.write('scripts/ai-context.py', SCRIPT.read_text(encoding='utf-8'))
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/README.md', 'history/log.md\n')
        self.cfg = {'topics': {'guide': {'description': 'Guide', 'sources': [
            {'path': 'wiki/guide.md', 'heading': 'Selected'}]}}}
        self.write('wiki/guide.md', '# Selected\nHello\n')
        self.save_cfg()

    def write(self, name, text):
        write_fixture(self.root, name, text)

    def save_cfg(self):
        self.write('wiki/ai-context.json', json.dumps(self.cfg))

    def cli(self, *args):
        return run_router(self.root / 'scripts/ai-context.py', *args)

    def test_shipped_artifacts_match_distributable_assets(self):
        self.assertEqual(SCRIPT.read_bytes(), (ROUTED / 'scripts/ai-context.py').read_bytes())
        self.assertEqual((SKILL / 'assets/wiki-ai-context.md').read_bytes(),
                         (ROUTED / 'wiki/ai-context.md').read_bytes())

    def test_exact_heading_preserves_literal_hashes(self):
        source = self.cfg['topics']['guide']['sources'][0]
        for heading in ['## C#', '## C# ##', '## C#\t###  ']:
            for selector in ['C', 'C#']:
                with self.subTest(heading=heading, selector=selector):
                    source['heading'] = selector
                    self.save_cfg()
                    self.write('wiki/guide.md', f'{heading}\nUse dotnet test.\n## Next\n')
                    check = self.cli('check')
                    result = self.cli('guide')
                    if selector == 'C':
                        self.assertEqual((check.returncode, result.returncode), (1, 1))
                        self.assertIn("heading 'C' found 0x", check.stdout)
                        self.assertIn("heading 'C' found 0x", result.stderr)
                        self.assertEqual(result.stdout, '')
                    else:
                        self.assertEqual((check.returncode, result.returncode), (0, 0))
                        self.assertEqual(result.stdout,
                                         f'<!-- wiki/guide.md § C# -->\n{heading}\nUse dotnet test.\n')

    def test_initial_bom_does_not_expose_hidden_headings(self):
        for opening, closing in [('<!--', '-->'), ('```md', '```')]:
            with self.subTest(opening=opening):
                self.write('wiki/guide.md', f'\ufeff{opening}\n## Selected\nDiscard.\n{closing}\n## Next\n')
                check = self.cli('check')
                result = self.cli('guide')
                self.assertEqual((check.returncode, result.returncode), (1, 1))
                self.assertIn("heading 'Selected' found 0x", check.stdout)
                self.assertIn("heading 'Selected' found 0x", result.stderr)
                self.assertEqual(result.stdout, '')

    def test_only_initial_bom_is_ignored_and_source_is_preserved(self):
        section = '\ufeff## Selected\n\ufeff## Literal\nBody.\n'
        self.write('wiki/guide.md', section + '## Next\n')
        result = self.cli('guide')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, '<!-- wiki/guide.md § Selected -->\n' + section)

    def test_heading_offsets_after_comments_and_literal_markers(self):
        lines = ['<!--', '## Hidden', '-->', '## ###', '<!-- closed -->',
                 '## C#', 'Use `<!--` to start a comment.', '## Next']
        self.assertEqual(list(router.headings(lines)), [(3, 2, ''), (5, 2, 'C#'), (7, 2, 'Next')])

    def test_inactive_headings_do_not_end_sections(self):
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Deploy'
        self.save_cfg()
        for block in ['<!--\n## Old example\n-->', '```md\n```python\n## Example\n```',
                      '  <!--\n```\n## Deploy\n-->', '~~~~\n~~~\n````\n~~~~txt\n## Deploy\n<!--\n~~~~~  ']:
            with self.subTest(block=block):
                section = f'## Deploy\nBefore.\n{block}\nAfter.\n'
                self.write('wiki/guide.md', '# Guide\n' + section + '## Next\n')
                check = self.cli('check')
                self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
                result = self.cli('guide')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, '<!-- wiki/guide.md § Deploy -->\n' + section)

    def test_exact_headings_follow_markdown_fences(self):
        # A tab indents code, so the first line opens no fence and the third one does.
        self.assertEqual(list(router.headings(['\t~~~', '# Example', '~~~', '# After'])),
                         [(1, 1, 'Example')])
        self.write('wiki/guide.md', '# Selected\n```sh\n# Selected\n````\n~~~\n# Other\n~~~\nbody\n# End\n')
        result = self.cli('guide')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('body', result.stdout)
        self.assertNotIn('# End', result.stdout)
        self.write('wiki/guide.md', '# Selected\n# Selected\n')
        result = self.cli('check')
        self.assertEqual(result.returncode, 1)
        self.assertIn("heading 'Selected' found 2x", result.stdout)


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = Path(self.tmp.name).resolve()
        self.root = self.cwd / 'repo'
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/guide.md', '# Guide\nRoot content.\n')
        self.write('wiki/README.md', '')
        self.cfg = {'topics': {'guide': {'description': 'Read the guide.',
                                       'sources': [{'path': 'wiki/guide.md'}]}}}
        self.save_config()
        self.local_script = self.root / 'scripts' / 'ai-context.py'

    def write(self, path, text):
        write_fixture(self.root, path, text)

    def save_config(self, path=None):
        path = path or self.root / 'wiki' / 'ai-context.json'
        path.write_text(json.dumps(self.cfg), encoding='utf-8')
        return path

    def run_cli(self, command, overrides=None, script=SCRIPT):
        return run_router(script, command, overrides=overrides, cwd=self.cwd)

    def assert_commands(self, overrides=None, script=SCRIPT, description='Read the guide.'):
        for command, expected in [('list', description),
                                  ('guide', '<!-- wiki/guide.md -->\n# Guide\nRoot content.'),
                                  ('check', '\nok\n')]:
            with self.subTest(command=command, overrides=overrides):
                result = self.run_cli(command, overrides, script)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(expected, result.stdout)

    def test_copied_script_defaults(self):
        self.local_script.parent.mkdir()
        shutil.copyfile(SCRIPT, self.local_script)
        for overrides in [{}, {'AI_CONTEXT_ROOT': ''}, {'AI_CONTEXT_CONFIG': ''},
                          {'AI_CONTEXT_ROOT': '', 'AI_CONTEXT_CONFIG': ''}]:
            self.assert_commands(overrides, script=self.local_script)

    def test_shared_root_and_external_config(self):
        self.assert_commands({'AI_CONTEXT_ROOT': str(self.root)})
        description = 'Read the externally configured guide.'
        self.cfg['topics']['guide']['description'] = description
        external = self.save_config(self.cwd / 'router.json')
        default = self.root / 'wiki' / 'ai-context.json'
        self.assertTrue(default.is_file())
        self.assertEqual(json.loads(default.read_text(encoding='utf-8'))['topics']['guide']['description'],
                         'Read the guide.')
        self.assert_commands({'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_CONFIG': str(external)},
                             description=description)
        self.assertFalse(self.local_script.parent.exists())
        default.unlink()
        self.assert_commands({'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_CONFIG': str(external)},
                             description=description)
        self.assert_commands({'AI_CONTEXT_ROOT': 'repo', 'AI_CONTEXT_CONFIG': 'router.json'},
                             description=description)

    def test_shared_unknown_topic_recovery(self):
        external = self.save_config(self.cwd / 'router.json')
        overrides = {'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_CONFIG': str(external)}
        self.assertFalse(self.local_script.parent.exists())
        result = self.run_cli('missing-topic', overrides)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stderr.startswith("unknown topic 'missing-topic'; "), result.stderr)
        self.assertIn('rerun this script with list', result.stderr)
        self.assertNotIn('scripts/ai-context.py', result.stderr)
        recovered = self.run_cli('list', overrides)
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertIn('Read the guide.', recovered.stdout)

    def test_config_only_keeps_script_root(self):
        self.local_script.parent.mkdir()
        shutil.copyfile(SCRIPT, self.local_script)
        external = self.save_config(self.cwd / 'router.json')
        (self.root / 'wiki' / 'ai-context.json').unlink()
        self.assert_commands({'AI_CONTEXT_CONFIG': str(external)}, self.local_script)

    def link_script(self, link):
        self.local_script.parent.mkdir(exist_ok=True)
        shutil.copyfile(SCRIPT, self.local_script)
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(self.local_script)
        return link

    def other_repo(self, config=True):
        other = self.cwd / 'other'
        (other / 'wiki').mkdir(parents=True)
        (other / 'AGENTS.md').write_text('`guide`\n', encoding='utf-8')
        (other / 'wiki' / 'guide.md').write_text('# Guide\nRoot content.\n', encoding='utf-8')
        (other / 'wiki' / 'README.md').write_text('', encoding='utf-8')
        if config:
            self.cfg['topics']['guide']['description'] = 'Read the other guide.'
            self.save_config(other / 'wiki' / 'ai-context.json')
        return other

    def test_symlink_outside_scripts_uses_target_root(self):
        link = self.link_script(self.cwd / 'bin' / 'ai-context')
        for overrides in [{}, {'AI_CONTEXT_ROOT': ''}, {'AI_CONTEXT_CONFIG': ''}]:
            self.assert_commands(overrides, script=link)

    def test_symlink_with_config_only_keeps_link_root(self):
        link = self.link_script(self.cwd / 'bin' / 'ai-context')
        external = self.save_config(self.cwd / 'router.json')
        result = self.run_cli('guide', {'AI_CONTEXT_CONFIG': str(external)}, link)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(repr(str(self.cwd / 'wiki' / 'guide.md')), result.stderr)  # OSError quotes it

    def test_symlink_outside_scripts_with_local_config_keeps_link_root(self):
        other = self.other_repo()
        link = self.link_script(other / 'tools' / 'ai-context.py')
        self.assert_commands(script=link, description='Read the other guide.')

    def test_symlink_with_explicit_root_uses_that_root(self):
        other = self.other_repo()
        link = self.link_script(self.cwd / 'bin' / 'ai-context')
        self.assert_commands({'AI_CONTEXT_ROOT': str(other)}, script=link,
                             description='Read the other guide.')

    def test_symlink_in_scripts_keeps_link_root(self):
        other = self.other_repo()
        link = self.link_script(other / 'scripts' / 'ai-context.py')
        self.assert_commands(script=link, description='Read the other guide.')

    def test_symlink_in_scripts_without_config_fails_closed(self):
        other = self.other_repo(config=False)
        for folder in ['scripts', 'Scripts']:
            with self.subTest(folder=folder):
                link = self.link_script(other / folder / 'ai-context.py')
                result = self.run_cli('list', script=link)
                self.assertEqual(result.returncode, 1)
                self.assertIn(str(other / 'wiki' / 'ai-context.json'), result.stderr)
                self.assertNotIn('Read the guide.', result.stdout)
                link.unlink()

    def test_missing_selected_config(self):
        missing = self.cwd / 'missing.json'
        result = self.run_cli('list', {'AI_CONTEXT_CONFIG': str(missing)})
        self.assertNotEqual(result.returncode, 0)
        for text in [str(missing), 'AI_CONTEXT_ROOT', 'AI_CONTEXT_CONFIG']:
            self.assertIn(text, result.stderr)

    def test_plain_keys_match_exact_paths_and_globs_regardless_of_existence(self):
        cases = [
            ('projects/*/AGENTS.md', ['projects/api/AGENTS.md',
                                     'projects/team/api/AGENTS.md'], ['other/AGENTS.md']),
            ('windows\\*\\AGENTS.md', ['windows/api/AGENTS.md'], []),
            ('case/*/agents.md', [], ['case/api/AGENTS.md']),
            ('wiki/notes?.md', ['wiki/notes1.md'], ['wiki/notes12.md']),
            ('wiki/file[1].md', ['wiki/file[1].md', 'wiki/file1.md'], []),
            ('wiki/file[1].md', ['wiki/file1.md'], []),
            ('wiki/file[[]1].md', ['wiki/file[1].md'], ['wiki/file1.md']),
            ('wiki/reference.md', ['wiki/reference.md'],
             ['wiki/unmapped.md', 'wiki/history/unindexed.md']),
        ]
        if os.name != 'nt':
            cases += [('wiki/star*.md', ['wiki/star*.md', 'wiki/star2.md'], []),
                      ('wiki/question?.md', ['wiki/question?.md', 'wiki/question2.md'], [])]
        for key, exempt, unmatched in cases:
            with self.subTest(key=key, exempt=exempt):
                for path in exempt + unmatched:
                    self.write(path, '# Instructions\n')
                self.cfg['unrouted'] = {key: 'Deliberate exception.'}
                self.save_config()
                result = self.run_cli('check', {'AI_CONTEXT_ROOT': str(self.root)})
                self.assertEqual(result.returncode, 1 if unmatched else 0,
                                 result.stdout + result.stderr)
                failures = {line.split(':', 1)[0][5:] for line in result.stdout.splitlines()
                            if line.startswith('FAIL ')}
                self.assertEqual(failures, set(unmatched))
            for path in exempt + unmatched:
                (self.root / path).unlink()

    def test_filesystem_anchor_allows_temporary_sources(self):
        self.write('wiki/guide.md', '# Guide\nRoot content.\n[Target](target.txt)\n')
        self.write('wiki/target.txt', 'Inside the selected filesystem root.\n')
        anchor = Path(self.root.anchor)
        source = (self.root / 'wiki' / 'guide.md').relative_to(anchor).as_posix()
        self.cfg['topics']['guide']['sources'] = [{'path': source}]
        self.cfg['rootInstructions'] = str(self.root / 'AGENTS.md')
        self.cfg['routerFile'] = str(self.root / 'wiki' / 'README.md')
        self.cfg['wikiDir'] = str(self.root / 'wiki')
        external = self.save_config(self.cwd / 'router.json')
        overrides = {'AI_CONTEXT_ROOT': str(anchor), 'AI_CONTEXT_CONFIG': str(external)}
        with self.subTest(command='guide'):
            result = self.run_cli('guide', overrides)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('<!-- ' + source + ' -->\n# Guide\nRoot content.', result.stdout)
        with self.subTest(command='check'), patch.dict(os.environ, overrides):
            router = runpy.run_path(str(SCRIPT))
            # Only traversal is mocked: never walk the filesystem anchor.
            with patch('os.walk', return_value=[]), redirect_stdout(io.StringIO()) as output:
                status = router['check'](router['load_cfg']())
            self.assertEqual(status, 0, output.getvalue())
            self.assertIn('\nok\n', output.getvalue())

    def test_external_config_does_not_allow_sources_outside_root(self):
        (self.cwd / 'outside.md').write_text('Outside content.', encoding='utf-8')
        self.cfg['topics']['guide']['sources'] = [{'path': '../outside.md'}]
        external = self.save_config(self.cwd / 'router.json')
        result = self.run_cli('check', {'AI_CONTEXT_ROOT': str(self.root),
                                        'AI_CONTEXT_CONFIG': str(external)})
        self.assertEqual(result.returncode, 1)
        self.assertIn('../outside.md: outside repo', result.stdout)

    def test_canonical_script_checks_existing_fixture(self):
        result = self.run_cli('check', {'AI_CONTEXT_ROOT': str(ROUTED)})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('\nok\n', result.stdout)


if __name__ == '__main__':
    unittest.main()
