"""Opt-in warnings use the same synthetic roots as the other router checks."""
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import time
import unittest
from unittest.mock import patch

from fixture_helpers import run_router, write_fixture

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'
RULE = 'Never commit directly to main.'


class WarningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.script = self.root / 'scripts/ai-context.py'
        self.script.parent.mkdir()
        shutil.copy2(SCRIPT, self.script)
        self.cfg = {'topics': {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}}
        self.write('AGENTS.md', '`guide`\n- ' + RULE + '\n')
        self.write('wiki/README.md', '# Router\n')
        self.write('wiki/guide.md', '# Guide\n')
        self.save()

    def write(self, path, content):
        return write_fixture(self.root, path, content)

    def save(self, **warnings):
        if warnings:
            self.cfg['warnings'] = warnings
        self.write('wiki/ai-context.json', json.dumps(self.cfg))

    def make_old(self, *paths):
        old = time.time() - 100 * 86400
        for path in paths:
            os.utime(path, (old, old))

    def run_check(self, *args):
        return run_router(self.script, 'check', *args)

    def data(self, *args):
        result = self.run_check('--json', *args)
        self.assertEqual(result.stderr, '')
        return json.loads(result.stdout)

    def add_mount(self):
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.mounted = {'topics': {}, 'warnings': {'backtickedPaths': True}}
        self.write('modules/kb/AGENTS.md', '`missing/file.md`\n')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/wiki/ai-context.json', json.dumps(self.mounted))

    def old_guide(self):
        self.save(sourceMaxAgeDays=90)
        self.make_old(self.root / 'wiki/guide.md')

    def last_line(self, *args):
        result = self.run_check(*args)
        return result.stdout.splitlines()[-1], result.returncode

    def test_no_warnings_strict_passes(self):
        self.assertEqual(self.data()['warnings'], [])
        self.assertEqual(self.run_check('--strict').returncode, 0)

    def test_warning_alone_passes_with_summary(self):
        self.old_guide()
        self.assertEqual(self.last_line(), ('ok, 1 warning(s)', 0))

    def test_strict_fails_on_a_warning(self):
        self.old_guide()
        self.assertEqual(self.last_line('--strict'), ('1 warning(s)', 1))

    def test_strict_json_is_not_ok_on_a_warning(self):
        self.old_guide()
        strict = self.run_check('--strict', '--json')
        self.assertEqual((strict.returncode, json.loads(strict.stdout)['ok']), (1, False))

    def test_summary_counts_problems_and_warnings(self):
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/missing.md'})
        self.old_guide()
        self.assertIn('problem(s), 1 warning(s)', self.run_check().stdout)

    def test_mount_summary_totals_warnings(self):
        self.add_mount()
        self.save(sourceMaxAgeDays=90, backtickedPaths=True)
        self.make_old(self.root / 'wiki/guide.md')
        self.write('AGENTS.md', '`guide`\n`missing/outer.md`\n')
        self.assertEqual(len(self.data()['warnings']), 2)
        self.assertEqual(self.last_line(), ('ok, 3 warning(s)', 0))

    def test_strict_mount_summary_counts_failed_roots(self):
        self.add_mount()
        self.save(backtickedPaths=True)
        self.write('AGENTS.md', '`guide`\n`missing/outer.md`\n')
        self.assertEqual(self.last_line('--strict'), ('2 root(s) failed, 2 warning(s)', 1))

    def test_fractional_age_limit(self):
        router = runpy.run_path(str(self.script))
        modified = 1_700_000_000
        os.utime(self.root / 'wiki/guide.md', (modified, modified))
        for limit, age, elapsed, unit, cutoff in (
                (0.499999, 43199.95, '12', 'hours', '11.999976'),
                (0.500001, 43200.1, '12.000027777751287', 'hours', '12.000024'),
                (0.666, 15.9843 * 3600, '15.9843', 'hours', '15.984'),
                (0.7, 18 * 3600, '18', 'hours', '16.8'),
                (0.4999999999999, 18 * 3600, '18', 'hours', '11.9999999999976'),
                (0.5, 18 * 3600, '18', 'hours', '12'),
                (0.5, 30 * 3600, '1.25', 'days', '0.5'),
                (0.5, 6 * 3600, None, None, None),
                (0.5, 12 * 3600, None, None, None)):
            with self.subTest(limit=limit, age=age):
                self.cfg['warnings'] = {'sourceMaxAgeDays': limit}
                with patch('time.time', return_value=modified + age):
                    data = router['collect_check'](self.cfg, root=str(self.root))
                if elapsed is None:
                    self.assertEqual(data['warnings'], [])
                    continue
                warning, = data['warnings']
                self.assertEqual(warning['message'], f'wiki/guide.md: last modified about {elapsed} {unit} ago (exceeded limit of {cutoff} {unit})')

    def test_budget_boundaries(self):
        (self.root / 'AGENTS.md').write_bytes(b'`guide`\n' + b'x' * 8168)
        self.assertEqual(self.data()['warnings'], [])
        self.save(budgetPercent=99.5, unknownKeys=True)
        data = self.data()
        self.assertTrue(data['ok'])
        self.assertEqual(data['warnings'], [{'kind': 'budget', 'file': 'AGENTS.md',
                                             'message': 'AGENTS.md: 8176/8192 B (16 B left)'}])

        for size, cap, percent, left in (
                (90, 100, 90, None), (100, 100, 90, 0), (100, 100, 100, None),
                (101, 100, 90, None), (8, 100, 0, 92),
                (14, 22.4, 62.5, None), (14, 14.1, 90, 0.1),
                (1000, 1001, 99.9000999000999, 1), (1000, 9000, 11.11111111111111, 8000)):
            with self.subTest(size=size, cap=cap, percent=percent):
                self.cfg['budgets'] = {'rootInstructionsMaxBytes': cap}
                (self.root / 'AGENTS.md').write_bytes(b'`guide`\n' + b'x' * (size - 8))
                self.save(budgetPercent=percent)
                result = self.run_check('--strict', '--json')
                data = json.loads(result.stdout)
                self.assertEqual(result.returncode, int(size > cap or left is not None))
                self.assertEqual(data['ok'], size <= cap and left is None)
                messages = [w['message'] for w in data['warnings'] if w.get('file') == 'AGENTS.md']
                self.assertEqual(messages, [] if left is None else
                                 [f'AGENTS.md: {size}/{cap} B ({left} B left)'])

        self.cfg['budgets'] = {'rootInstructionsMaxBytes': 0}
        self.write('AGENTS.md', '')
        self.save(budgetPercent=0)
        data = self.data()
        self.assertEqual(data['rootInstructions']['bytes'], 0)
        self.assertEqual([(w['kind'], w['topic']) for w in data['warnings']], [('budget', 'guide')])

        self.cfg['budgets'] = {'rootInstructionsMaxBytes': 100}
        (self.root / 'AGENTS.md').write_bytes(b'`guide`\n')
        (self.root / 'wiki/guide.md').unlink()
        self.save(budgetPercent=0)
        data = self.data()
        self.assertIsNone(data['topics'][0]['bytes'])
        self.assertEqual([(w['kind'], w['file']) for w in data['warnings']], [('budget', 'AGENTS.md')])

    def test_age(self):
        self.cfg['topics']['guide']['sources'] += [{'path': 'wiki/guide.md', 'heading': 'Guide'},
                                                   {'path': 'wiki/missing.md'}]
        self.save(sourceMaxAgeDays=90)
        self.make_old(self.root / 'wiki/guide.md', self.root / 'AGENTS.md')
        data = self.data()
        self.assertEqual([(w['kind'], w['file']) for w in data['warnings']], [('age', 'wiki/guide.md')])
        self.assertTrue(any(p['kind'] == 'source' and 'missing.md' in p['message'] for p in data['problems']))
        os.utime(self.root / 'wiki/guide.md', None)
        self.assertEqual(self.data()['warnings'], [])
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / 'x.md'
        target.write_text('# X\n')
        self.make_old(target, self.root / 'wiki/guide.md')
        try:
            os.symlink(target, self.root / 'wiki/out.md')
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable: outside-root source case not run')
        self.cfg['topics']['guide']['sources'] = [{'path': 'wiki/guide.md'}, {'path': 'wiki/out.md'}]
        self.save(sourceMaxAgeDays=90)
        data = self.data()
        self.assertEqual([(w['kind'], w['file']) for w in data['warnings']], [('age', 'wiki/guide.md')])
        self.assertTrue(any(p['kind'] == 'source' and 'out.md' in p['message'] for p in data['problems']))

    def test_paths_filters_and_code_blocks(self):
        self.save(backtickedPaths=True)
        self.write('existing/file.md', 'ok')
        self.write('docs/x.md', 'ok')
        self.write('AGENTS.md', '`guide` `docs/moved.md` `existing/file.md` `existing/`\n'
                   '`*.md` `wiki/<page>.md` `https://a/b.md` `/abs/x.md` `~/x.md` '
                   '`a b.md` `../x.md` `name` `scripts/x.py:3` `docs/x.md#sec` '
                   '`client/server` `read/write` `application/json` '
                   '`docs/missing/` `scripts/gone.py`\n'
                   '```\n`docs/fenced.md`\n```\n`nul\x00/x.md`\n')
        self.write('wiki/guide.md', '\n\n    `docs/indented.md`\n\nplain\n')
        warnings = self.data()['warnings']
        self.assertEqual([w['message'] for w in warnings],
                         ["AGENTS.md: backticked path 'docs/moved.md' does not exist",
                          "AGENTS.md: backticked path 'docs/missing/' does not exist",
                          "AGENTS.md: backticked path 'scripts/gone.py' does not exist"])

    def test_repeated_lines(self):
        quoted = 'a quoted line that is repeated in both files'
        self.save(repeatedLines=True)
        self.write('AGENTS.md', '`guide`\n- ' + RULE + '\n- ' + quoted + '\n')
        self.write('wiki/guide.md', '# Guide\nSome prose.\n2. NEVER  COMMIT DIRECTLY TO MAIN.\n> ' + quoted + '\n')
        self.assertEqual([w['message'] for w in self.data()['warnings']],
                         ['repeated line in AGENTS.md, wiki/guide.md: ' + RULE,
                          'repeated line in AGENTS.md, wiki/guide.md: ' + quoted])
        ignored = ('# A heading that is repeated many times\n'
                   '| a repeated table row with a long enough value |\n'
                   '```\na repeated fenced line that is long enough\n```\n'
                   'too short to repeat\n')
        self.write('AGENTS.md', '`guide`\n' + ignored)
        self.write('wiki/guide.md', ignored)
        self.assertEqual(self.data()['warnings'], [])
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/guide.md', 'a repeated line within a single source only\n' * 2)
        self.assertEqual(self.data()['warnings'], [])

    def test_kernel_routed_as_source_is_not_a_repeat(self):
        self.cfg['topics']['guide']['sources'] = [{'path': 'AGENTS.md', 'heading': 'Kernel'},
                                                  {'path': 'AGENTS.md'}]
        self.save(backtickedPaths=True, repeatedLines=True)
        self.write('AGENTS.md', '# Kernel\n- ' + RULE + ' Always, for every change.\n`docs/moved.md`\n')
        self.assertEqual([w['kind'] for w in self.data()['warnings']], ['path'])

    def assert_alias_is_not_a_repeat(self, alias, make):
        self.write('AGENTS.md', '`guide` `alias`\n')
        self.write('wiki/guide.md', '# Guide\n- ' + RULE + '\n')
        try:
            make(self.root / alias)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f'{alias} unavailable: {error}')
        self.cfg['topics']['alias'] = {'sources': [{'path': alias}]}
        self.save(repeatedLines=True)
        self.assertEqual(self.data()['warnings'], [])

    def test_hard_link_is_not_a_repeat(self):
        self.assert_alias_is_not_a_repeat('wiki/hard.md', lambda path: os.link(self.root / 'wiki/guide.md', path))

    def test_symlink_is_not_a_repeat(self):
        self.assert_alias_is_not_a_repeat('wiki/soft.md', lambda path: os.symlink('guide.md', path))

    def test_case_alias_is_not_a_repeat(self):
        if not os.path.exists(self.root / 'WIKI/GUIDE.MD'):
            self.skipTest('case-sensitive filesystem: case alias not run')
        self.assert_alias_is_not_a_repeat('WIKI/GUIDE.MD', lambda path: None)

    def test_repeated_rules_and_breaks_are_skipped(self):
        breaks = '=' * 30 + '\n' + '-' * 30 + '\n' + '* ' * 15 + '\n' + '_' * 30 + '\n'
        self.save(repeatedLines=True)
        self.write('AGENTS.md', '`guide`\nA setext heading that is long enough\n' + breaks)
        self.write('wiki/guide.md', '# Guide\n\nA setext heading that is long enough\n' + breaks)
        self.assertEqual([w['message'] for w in self.data()['warnings']],
                         ['repeated line in AGENTS.md, wiki/guide.md: A setext heading that is long enough'])

    def test_trailing_slash_path_must_be_a_directory(self):
        self.save(backtickedPaths=True)
        self.write('docs/real.md', 'ok')
        self.write('AGENTS.md', '`guide` `docs/real.md` `docs/` `docs/real.md/`\n')
        self.assertEqual([w['message'] for w in self.data()['warnings']],
                         ["AGENTS.md: backticked path 'docs/real.md/' does not exist"])

    def test_validation(self):
        for value, field in [([], 'warnings:'), ({'sourceMaxAgeDays': True}, 'warnings.sourceMaxAgeDays:'),
                             ({'sourceMaxAgeDays': -1}, 'warnings.sourceMaxAgeDays:'),
                             ({'budgetPercent': True}, 'warnings.budgetPercent:'),
                             ({'budgetPercent': -1}, 'warnings.budgetPercent:'),
                             ({'budgetPercent': 100.1}, 'warnings.budgetPercent:'),
                             ({'budgetPercent': '90'}, 'warnings.budgetPercent:'),
                             ({'budgetPercent': None}, 'warnings.budgetPercent:'),
                             ({'backtickedPaths': 1}, 'warnings.backtickedPaths:'),
                             ({'repeatedLines': 'yes'}, 'warnings.repeatedLines:')]:
            with self.subTest(value=value):
                self.cfg['warnings'] = value
                self.save()
                result = self.run_check()
                self.assertEqual(result.returncode, 1)
                self.assertIn('FAIL ' + field, result.stdout)

    def test_mounts(self):
        self.add_mount()
        self.save(backtickedPaths=True)
        data = self.data()
        self.assertEqual(len(data['warnings']), 0)
        self.assertEqual(len(data['mounts'][0]['warnings']), 1)
        self.assertIn('WARN mount kb:', self.run_check().stdout)
        self.mounted['warnings'] = {'backtickedPaths': 'bad'}
        self.write('modules/kb/wiki/ai-context.json', json.dumps(self.mounted))
        mount = self.data()['mounts'][0]
        self.assertEqual((mount['warnings'], mount['problems'][0]['kind']), ([], 'mount'))


if __name__ == '__main__':
    unittest.main()
