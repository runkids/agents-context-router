"""Opt-in warnings use the same synthetic roots as the other router checks."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest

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

    def test_strict_and_summary(self):
        self.assertEqual(self.data()['warnings'], [])
        self.assertEqual(self.run_check('--strict').returncode, 0)
        self.save(sourceMaxAgeDays=90)
        self.make_old(self.root / 'wiki/guide.md')
        result = self.run_check()
        self.assertEqual((result.stdout.splitlines()[-1], result.returncode), ('ok, 1 warning(s)', 0))
        strict = self.run_check('--strict')
        self.assertEqual((strict.stdout.splitlines()[-1], strict.returncode), ('1 warning(s)', 1))
        strict = self.run_check('--strict', '--json')
        self.assertEqual((strict.returncode, json.loads(strict.stdout)['ok']), (1, False))
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/missing.md'})
        self.save(sourceMaxAgeDays=90)
        self.assertIn('problem(s), 1 warning(s)', self.run_check().stdout)
        self.cfg['topics']['guide']['sources'].pop()
        self.add_mount()
        self.save(sourceMaxAgeDays=90, backtickedPaths=True)
        self.write('AGENTS.md', '`guide`\n`missing/outer.md`\n')
        self.assertEqual(len(self.data()['warnings']), 2)
        result = self.run_check()
        self.assertEqual((result.stdout.splitlines()[-1], result.returncode), ('ok, 3 warning(s)', 0))
        self.assertTrue(self.run_check('--strict').stdout.endswith('2 root(s) failed, 3 warning(s)\n'))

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

    def test_one_file_reached_twice_is_not_a_repeat(self):
        self.cfg['topics']['guide']['sources'] = [{'path': 'AGENTS.md', 'heading': 'Kernel'},
                                                  {'path': 'AGENTS.md'}]
        self.save(backtickedPaths=True, repeatedLines=True)
        self.write('AGENTS.md', '# Kernel\n- ' + RULE + ' Always, for every change.\n`docs/moved.md`\n')
        self.assertEqual([w['kind'] for w in self.data()['warnings']], ['path'])
        self.write('AGENTS.md', '`guide` `hard` `soft` `alias`\n')
        self.write('wiki/guide.md', '# Guide\n- ' + RULE + '\n')
        self.cfg['topics'] = {'guide': {'sources': [{'path': 'wiki/guide.md'}]}}
        unavailable = []
        try:
            os.link(self.root / 'wiki/guide.md', self.root / 'wiki/hard.md')
            self.cfg['topics']['hard'] = {'sources': [{'path': 'wiki/hard.md'}]}
        except (OSError, NotImplementedError):
            unavailable.append('hard links')
        try:
            os.symlink('guide.md', self.root / 'wiki/soft.md')
            self.cfg['topics']['soft'] = {'sources': [{'path': 'wiki/soft.md'}]}
        except (OSError, NotImplementedError):
            unavailable.append('symlinks')
        if os.path.exists(self.root / 'WIKI/GUIDE.MD'):  # case-insensitive filesystem
            self.cfg['topics']['alias'] = {'sources': [{'path': 'WIKI/GUIDE.MD'}]}
        self.save(repeatedLines=True)
        self.assertEqual(self.data()['warnings'], [])
        if unavailable:
            self.skipTest('unavailable, alias cases not run: ' + ', '.join(unavailable))

    def test_validation(self):
        for value, field in [([], 'warnings:'), ({'sourceMaxAgeDays': True}, 'warnings.sourceMaxAgeDays:'),
                             ({'sourceMaxAgeDays': -1}, 'warnings.sourceMaxAgeDays:'),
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
