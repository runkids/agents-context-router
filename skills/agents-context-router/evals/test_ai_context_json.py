"""Structured router output retains the text commands' checks and status."""
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import patch

from fixture_helpers import run_router, write_fixture

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'


class JsonTests(unittest.TestCase):
    def write_listings(self, row):
        for path in ('AGENTS.md', 'wiki/README.md'):
            self.write(path, row + '\n')

    def listings(self, row):
        self.write_listings(row)
        return run_router(self.script, 'check', '--strict')

    def test_only_active_exact_listings_count(self):
        self.cfg['warnings'] = {'routerTopics': True}
        self.save()
        visible = ['| `guide` |', 'old <!--\n\n`guide` -->', '`<!--` `guide` `-->`',
                   '<!--\n```\n-->\n`guide`', '``guide``']
        for row in [r'\`guide`', '[link](https://example.org "`guide`")', 'Use `<?` <!-- ?> `guide` -->',
                    '``a`guide`b``', 'old <!--\n`guide` -->', '<!-- `guide` -->',
                    'old <!-- `guide` --> row', '<!--\n`guide`\n-->', '<!-- old --> <!-- removed:\n`guide`\n-->',
                    '```\n`guide`\n```', '| guide |', '| `guide ` |', '`gui<!-- -->de`'] + visible:
            with self.subTest(row=row):
                self.write_listings(row)
                data = json.loads(run_router(self.script, 'check', '--json').stdout)
                for field in ('problems', 'warnings'):
                    self.assertEqual([item['topic'] for item in data[field]], [] if row in visible else ['guide'])

    def test_listing_repairs_round_trip(self):
        self.cfg['warnings'] = {'routerTopics': True}
        topic = self.cfg['topics']['guide']
        for name, spelling in [('', '``'), ('a`b', '``a`b``'), ('`edge', '`` `edge ``'),
                               (' a`b ', '``  a`b  ``'), ('a``b`', '``` a``b` ```'),
                               ('Map<T>', '`Map<T>`'), ('a|b', '`a|b`')]:
            with self.subTest(name=name):
                self.cfg['topics'] = {name: topic}
                self.save()
                missing = self.listings('none')
                self.assertEqual(missing.stdout.count(f'Add {spelling} in backticks.'), 2)
                result = self.listings('Use ' + spelling if name else f'| {spelling} |')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        self.cfg['topics'] = dict.fromkeys(('guide', '`guide`', ''), topic)
        self.save()
        self.write_listings('`` `guide` ``')
        data = self.run_json('check')
        for field in ('problems', 'warnings'):
            self.assertEqual([item['topic'] for item in data[field]], ['guide', ''])

    def test_multiline_key_requires_literal_listing(self):
        name = 'a\nb'
        self.cfg['warnings'] = {'routerTopics': True}
        self.cfg['topics'] = {name: self.cfg['topics']['guide']}
        self.save()
        result = self.listings(r'`a\x0ab`')
        self.assertEqual(result.stdout.splitlines()[2:-1], [
            r'FAIL a\x0ab: not listed in AGENTS.md (agents will not know it exists). Rename the topic.',
            r'WARN a\x0ab: not listed in wiki/README.md. Rename the topic.'])
        data = self.run_json('check')
        for field in ('problems', 'warnings'):
            self.assertEqual(data[field][0]['topic'], name)
        self.assertEqual(self.listings(f'`{name}`').returncode, 0)

    def test_list_distinguishes_exact_names_before_padding(self):
        names = ['guide', 'guide ', "'guide '", ' guide', 'a\nb', r'a\nb', 'a"b']
        self.write('wiki/guide.md', '# Start\nDeploy\n# Undo\nRollback\n')
        self.cfg['topics'] = {
            name: {'description': 'Work', 'sources': [
                {'path': 'wiki/guide.md', 'heading': 'Undo' if name == 'guide ' else 'Start'}]}
            for name in names}
        self.save()
        rows = run_router(self.script, 'list').stdout.splitlines()
        labels = ['guide'] + list(map(repr, names[1:]))
        self.assertEqual(rows, [f'{label:18} Work' for label in labels])
        budgets = run_router(self.script, 'check').stdout.splitlines()[1:1 + len(names)]
        self.assertEqual([row[:18] for row in budgets], [f'{label:18}' for label in labels])
        self.assertEqual([t['name'] for t in self.run_json('list')['topics']], names)
        self.assertEqual(run_router(self.script, 'guide').stdout, '<!-- wiki/guide.md § Start -->\n# Start\nDeploy\n')
        self.assertEqual(run_router(self.script, 'guide ').stdout, '<!-- wiki/guide.md § Undo -->\n# Undo\nRollback\n')

    def test_one_line_text_preserves_json(self):
        description = 'Deploy\nRollback\u2028steps\u2029'
        self.cfg['topics']['guide']['description'] = description
        self.cfg['bad\nkey\u2028'] = True
        self.cfg['warnings'] = {'unknownKeys': True}
        self.save()
        self.assertEqual(run_router(self.script, 'list').stdout,
                         'guide              Deploy\\x0aRollback\\u2028steps\\u2029\n')
        self.assertEqual(self.run_json('list')['topics'][0]['description'], description)
        path = 'wiki/old\u2028page.md' if os.name == 'nt' else 'wiki/old\npage.md'
        self.write(path, '# Old\n')
        data = self.run_json('check')
        self.assertEqual(data['problems'][0]['file'], path)
        self.assertEqual(data['warnings'][0]['message'], 'config: unknown key bad\\x0akey\u2028')
        lines = run_router(self.script, 'check').stdout.splitlines()
        escaped = r'wiki/old\u2028page.md' if os.name == 'nt' else r'wiki/old\x0apage.md'
        self.assertIn(f'FAIL {escaped}:', lines[-3])
        self.assertEqual(lines[-2], 'WARN config: unknown key bad\\x0akey\\u2028')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.script = self.root / 'scripts/ai-context.py'
        self.script.parent.mkdir()
        shutil.copy2(SCRIPT, self.script)
        self.cfg = {'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/README.md', '# Router\n')
        self.write('wiki/guide.md', '---\ndescription: A guide\n---\n# Guide\n')
        self.save()

    def write(self, path, text):
        write_fixture(self.root, path, text)

    def save(self):
        self.write('wiki/ai-context.json', json.dumps(self.cfg))

    def run_json(self, command):
        result = run_router(self.script, command, '--json')
        self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, run_router(self.script, command).returncode)
        self.assertEqual(data['schemaVersion'], 1)
        self.assertEqual(data['version'], run_router(self.script, '--version').stdout.split()[-1])
        return data

    def test_success_and_list_descriptions(self):
        data = self.run_json('check')
        self.assertTrue(data['ok'])
        self.assertEqual(data['rootInstructions']['bytes'], 8)
        self.assertEqual(data['topics'][0]['sources'], [{'path': 'wiki/guide.md'}])
        self.assertEqual(data['topics'][0]['description'], 'A guide')
        self.assertEqual(self.run_json('list')['topics'], [{'name': 'guide', 'description': 'A guide'}])

    def test_source_paths_use_forward_slashes(self):
        self.cfg['topics']['guide']['sources'][0]['path'] = 'wiki\\guide.md'
        self.save()
        self.assertEqual(self.run_json('check')['topics'][0]['sources'], [{'path': 'wiki/guide.md'}])

    def test_config_errors_in_checks(self):
        for field, value in (('indexed', 'x'), ('skipDirs', 'x')):
            with self.subTest(field=field):
                self.cfg[field] = value
                self.save()
                self.assertIn({'kind': 'config', 'message': f'{field}: expected a list of strings'},
                              self.run_json('check')['problems'])
                del self.cfg[field]

    def test_mount_config_path_error(self):
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.save()
        self.write('modules/kb/AGENTS.md', '`guide`\n')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/wiki/guide.md', '# Guide\n')
        self.write('modules/kb/wiki/ai-context.json', json.dumps(
            {'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}))
        (self.root / 'outside').mkdir()
        try:
            os.symlink(self.root / 'outside', self.root / 'modules/kb/wiki/history', target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        problems = self.run_json('check')['mounts'][0]['problems']
        self.assertTrue(any(p['kind'] == 'config' and 'file' not in p for p in problems), problems)

    def test_heading_source(self):
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Guide'
        self.save()
        topic = self.run_json('check')['topics'][0]
        self.assertEqual(topic['sources'], [{'path': 'wiki/guide.md', 'heading': 'Guide'}])
        self.assertEqual(topic['cap'], 16384)

    def test_comment_opener_in_attribute_after_closed_comment(self):
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Guide'
        self.save()
        self.write('wiki/guide.md', '<!-- old --> <span title="<!--">\n'
                   '# Guide\n[Bad](missing.md)\n# Next\n')
        with self.subTest(command='guide'):
            topic = run_router(self.script, 'guide')
            self.assertEqual(topic.returncode, 0, topic.stderr)
            self.assertEqual(topic.stdout, '<!-- wiki/guide.md § Guide -->\n# Guide\n[Bad](missing.md)\n')
        with self.subTest(command='check'):
            check = run_router(self.script, 'check', '--strict')
            self.assertIn("FAIL wiki/guide.md:3: relative link 'missing.md'", check.stdout)
            self.assertEqual(check.returncode, 1)

    def test_routed_fixture(self):
        fixture = Path(__file__).parent / 'fixtures/routed/scripts/ai-context.py'
        result = run_router(fixture, 'check', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data['ok'])
        self.assertEqual([topic['name'] for topic in data['topics']],
                         ['build-deploy', 'debugging', 'ai-context', 'ai-context-mounts'])
        self.assertEqual(data['mounts'][0]['topics'][0]['name'], 'kb/guide')

    def test_config_validation_errors(self):
        self.cfg['okfReservedPages'] = 'yes'
        self.save()
        for command in ('list', 'check'):
            result = run_router(self.script, command, '--json')
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, '')
            self.assertIn('FAIL okfReservedPages:', result.stderr)

    def test_failures(self):
        self.cfg['budgets'] = {'rootInstructionsMaxBytes': 1}
        self.cfg['topics']['guide']['sources'][0]['heading'] = 'Missing'
        self.write('AGENTS.md', 'no topics\n')
        self.write('wiki/orphan.md', '[bad](missing.md)\n')
        self.write('wiki/history/old.md', '# Old\n')
        self.save()
        data = self.run_json('check')
        self.assertFalse(data['ok'])
        self.assertIsNone(data['topics'][0]['bytes'])
        self.assertEqual(data['problems'], [
            {'kind': 'orphan', 'file': 'wiki/orphan.md',
             'message': 'wiki/orphan.md: wiki page no topic loads (map it, or list it under "unrouted" with a reason)'},
            {'kind': 'orphan', 'file': 'wiki/history/old.md',
             'message': 'wiki/history/old.md: history file not indexed in wiki/README.md'},
            {'kind': 'link', 'file': 'wiki/orphan.md', 'line': 1,
             'message': "wiki/orphan.md:1: relative link 'missing.md' is not a file inside repo"},
            {'kind': 'budget', 'file': 'AGENTS.md', 'message': 'AGENTS.md 10 B > 1'},
            {'kind': 'unlisted', 'topic': 'guide',
             'message': 'guide: not listed in AGENTS.md (agents will not know it exists). Add `guide` in backticks.'},
            {'kind': 'source', 'topic': 'guide',
             'message': "guide: wiki/guide.md: heading 'Missing' found 0x"},
        ])
        check = run_router(self.script, 'check')
        self.assertEqual((check.stdout, check.stderr, check.returncode), (
            'AGENTS.md              10 B  (cap 1)\n'
            'FAIL wiki/orphan.md: wiki page no topic loads (map it, or list it under "unrouted" with a reason)\n'
            'FAIL wiki/history/old.md: history file not indexed in wiki/README.md\n'
            "FAIL wiki/orphan.md:1: relative link 'missing.md' is not a file inside repo\n"
            'FAIL AGENTS.md 10 B > 1\n'
            'FAIL guide: not listed in AGENTS.md (agents will not know it exists). Add `guide` in backticks.\n'
            "FAIL guide: wiki/guide.md: heading 'Missing' found 0x\n"
            '6 problem(s)\n', '', 1))

    def test_root_links_belong_to_each_owner(self):
        self.write('AGENTS.md', '`guide`\n[Rollback](missing.md)\n')
        self.write('modules/kb/AGENTS.md', '`guide`\n\n![Outside](../../AGENTS.md)\n')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/wiki/guide.md', '# Guide\n')
        self.write('modules/kb/wiki/ai-context.json', json.dumps(self.cfg))
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.save()

        check = run_router(self.script, 'check')
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn("FAIL AGENTS.md:2: relative link 'missing.md'", check.stdout)
        self.assertIn("FAIL mount kb: AGENTS.md:3: relative link '../../AGENTS.md'", check.stdout)
        data = self.run_json('check')
        self.assertFalse(data['ok'])
        self.assertEqual(data['mounts'][0]['mount'], 'kb')
        for owner, line in [(data, 2), (data['mounts'][0], 3)]:
            self.assertEqual([(p['kind'], p['file'], p['line']) for p in owner['problems']],
                             [('link', 'AGENTS.md', line)])

    def test_configured_root_links_use_their_own_directory_once(self):
        self.cfg['rootInstructions'] = 'docs/AGENTS.md'
        (self.root / 'AGENTS.md').unlink()
        self.write('docs/AGENTS.md', '`guide`\n[Local](run.md)\n```\n[Example](missing.md)\n```\n')
        self.write('docs/run.md', '# Run\n')
        self.save()
        self.assertTrue(self.run_json('check')['ok'])

        (self.root / 'docs/run.md').unlink()
        for routed in (False, True):
            with self.subTest(routed=routed):
                if routed:
                    self.cfg['topics']['guide']['sources'].append({'path': './docs/AGENTS.md'})
                    self.save()
                data = self.run_json('check')
                self.assertEqual([(p['kind'], p['file'], p['line']) for p in data['problems']],
                                 [('link', 'docs/AGENTS.md', 2)])

    @unittest.skipUnless(os.name == 'posix', 'POSIX resolves symlinks before parent components')
    def test_parent_after_symlink_keeps_kernel_and_router_distinct(self):
        (self.root / 'AGENTS.md').unlink()
        (self.root / 'nested/child').mkdir(parents=True)
        (self.root / 'alias').symlink_to('nested/child', target_is_directory=True)
        self.cfg['rootInstructions'] = 'alias/../wiki/README.md'
        self.write('nested/wiki/README.md', '`guide`\n')
        self.write('wiki/README.md', '[Bad](missing.md)\n')
        self.save()
        data = self.run_json('check')
        self.assertEqual([(p['kind'], p['file'], p['line']) for p in data['problems']],
                         [('link', 'wiki/README.md', 1)])

        (self.root / 'alias').unlink()
        problems = self.run_json('check')['problems']
        self.assertTrue(any(p['kind'] == 'root' for p in problems))
        self.assertTrue(any(p['kind'] == 'link' and p['file'] == 'wiki/README.md' for p in problems))

    @unittest.skipUnless(os.name == 'posix', 'POSIX resolves symlinks before parent components')
    def test_parent_after_symlink_checks_kernel_in_its_own_directory(self):
        (self.root / 'AGENTS.md').unlink()
        (self.root / 'nested/child').mkdir(parents=True)
        (self.root / 'alias').symlink_to('nested/child', target_is_directory=True)
        self.cfg['rootInstructions'] = 'alias/../KERNEL.md'
        self.write('nested/KERNEL.md', '`guide`\n[Good](local.md)\n[Bad](missing.md)\n')
        self.write('nested/local.md', '# Local\n')
        self.save()
        data = self.run_json('check')
        self.assertEqual([(p['kind'], p['file'], p['line']) for p in data['problems']],
                         [('link', 'nested/KERNEL.md', 3)])

    def symlink_external_root(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / 'external.md'
        target.write_text('`guide`\n', encoding='utf-8')
        kernel = self.root / 'AGENTS.md'
        kernel.unlink()
        try:
            kernel.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')

    def test_outer_root_on_another_drive(self):
        with patch.dict(os.environ, {'AI_CONTEXT_ROOT': str(self.root)}):
            router = runpy.run_path(str(self.script))
        external = str(Path(router['ROOT']).parent / 'shared.md')
        self.cfg['rootInstructions'] = external
        relpath = os.path.relpath

        def cross_drive(path, start=os.curdir):
            if path == external:
                raise ValueError('path is on another drive')
            return relpath(path, start)

        with patch('os.path.relpath', cross_drive):
            self.assertEqual(router['link_problems'](self.cfg, root_text='`guide`'), [])

    @unittest.skipUnless(os.name == 'posix', 'requires POSIX parent traversal')
    def test_missing_root_parent_preserves_router_read_error(self):
        self.cfg['rootInstructions'] = 'missing/../wiki/README.md'
        (self.root / 'wiki/README.md').write_bytes(b'\xff')
        self.save()
        problems = self.run_json('check')['problems']
        self.assertTrue(any(p['kind'] == 'root' for p in problems))
        self.assertTrue(any(p['kind'] == 'link' and p['file'] == 'wiki/README.md' for p in problems))

    @unittest.skipUnless(os.name == 'posix', 'requires POSIX parent traversal')
    def test_missing_root_parent_does_not_check_normalized_file(self):
        self.cfg['rootInstructions'] = 'missing/../KERNEL.md'
        self.write('KERNEL.md', '[broken](missing.md)')
        self.save()
        data = self.run_json('check')
        self.assertTrue(any(p['kind'] == 'root' for p in data['problems']))
        self.assertFalse(any(p['kind'] == 'link' for p in data['problems']))

    def test_outer_root_can_symlink_outside_repo(self):
        self.symlink_external_root()
        data = self.run_json('check')
        self.assertTrue(data['ok'], data['problems'])

    def test_root_also_used_as_wiki_page_cannot_escape_through_symlink(self):
        self.symlink_external_root()
        page = 'wiki/shared.md'
        (self.root / 'AGENTS.md').rename(self.root / page)
        self.cfg['rootInstructions'] = page
        self.cfg['unrouted'] = {page: 'Always loaded'}
        self.save()
        data = self.run_json('check')
        self.assertFalse(data['ok'])
        self.assertEqual([(p['kind'], p['file']) for p in data['problems']], [('link', page)])

    def test_root_also_used_as_router_cannot_escape_through_symlink(self):
        self.symlink_external_root()
        self.cfg['routerFile'] = 'AGENTS.md'
        (self.root / 'wiki/README.md').unlink()
        self.save()
        data = self.run_json('check')
        self.assertFalse(data['ok'])
        self.assertEqual(data['rootInstructions']['bytes'], 8)
        self.assertEqual([(p['kind'], p['file']) for p in data['problems']], [('link', 'AGENTS.md')])

    def test_unreadable_root_is_not_a_link_problem(self):
        (self.root / 'AGENTS.md').write_bytes(b'\xff')
        data = self.run_json('check')
        self.assertEqual([p['kind'] for p in data['problems'] if p.get('file') == 'AGENTS.md'],
                         ['root'])

    def test_missing_root(self):
        (self.root / 'AGENTS.md').unlink()
        data = self.run_json('check')
        self.assertIsNone(data['rootInstructions']['bytes'])
        self.assertTrue(any(p['kind'] == 'root' and p.get('file') == 'AGENTS.md'
                            for p in data['problems']))

    def test_flag_wins_over_topic(self):
        self.cfg['topics']['--json'] = self.cfg['topics']['guide']
        self.save()
        self.assertIn('topics', self.run_json('list'))
        self.assertIn('topics', self.run_json('check'))

    def test_topic_over_budget(self):
        self.cfg['topics']['guide']['maxBytes'] = 1
        self.save()
        data = self.run_json('check')
        topic = data['topics'][0]
        self.assertGreater(topic['bytes'], topic['cap'])
        self.assertTrue(any(p['kind'] == 'budget' and p.get('topic') == 'guide'
                            for p in data['problems']))

    def test_mounts_and_text(self):
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.save()
        for case in ('missing', 'healthy', 'orphan', 'invalid'):
            with self.subTest(case=case):
                shutil.rmtree(self.root / 'modules', ignore_errors=True)
                if case != 'missing':
                    self.write('modules/kb/AGENTS.md', '`guide`\n')
                    self.write('modules/kb/wiki/README.md', '# Router\n')
                    self.write('modules/kb/wiki/guide.md', '# Guide\n')
                    config = {'topics': {'guide': {'description': 'Inner', 'sources': [{'path': 'wiki/guide.md'}]}}}
                    self.write('modules/kb/wiki/ai-context.json', json.dumps(config if case != 'invalid' else {}))
                if case == 'missing':
                    self.assertEqual(len(self.run_json('list')['notices']), 1)
                    data = self.run_json('check')
                    self.assertFalse(data['ok'])
                    self.assertEqual(run_router(self.script, 'check', '--json').returncode, 1)
                    mount = data['mounts'][0]
                    self.assertEqual((mount['mount'], mount['root']), ('kb', 'modules/kb'))
                    self.assertEqual(mount['problems'][0]['kind'], 'mount')
                elif case == 'healthy':
                    topic = self.run_json('list')['topics'][1]
                    self.assertEqual(topic, {'name': 'kb/guide', 'description': 'Inner',
                                             'mount': 'kb', 'root': 'modules/kb'})
                    mount = self.run_json('check')['mounts'][0]
                    self.assertEqual((mount['mount'], mount['root']), ('kb', 'modules/kb'))
                    mounted_topic = mount['topics'][0]
                    self.assertEqual(mounted_topic['name'], 'kb/guide')
                    self.assertEqual(mounted_topic['bytes'], 30)
                    self.assertEqual(mounted_topic['cap'], 16384)
                elif case == 'orphan':
                    self.write('modules/kb/wiki/orphan.md', '# Orphan\n')
                    data = self.run_json('check')
                    self.assertFalse(data['ok'])
                    self.assertEqual(run_router(self.script, 'check', '--json').returncode, 1)
                    self.assertEqual(data['problems'], [])
                    self.assertEqual(data['mounts'][0]['problems'][0]['kind'], 'orphan')
                else:
                    data = self.run_json('list')
                    self.assertFalse(data['ok'])
                    self.assertEqual(run_router(self.script, 'list', '--json').returncode, 1)
                    self.assertEqual(data['problems'][0]['kind'], 'mount')


if __name__ == '__main__':
    unittest.main()
