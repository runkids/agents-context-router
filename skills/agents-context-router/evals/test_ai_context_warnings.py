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
        self.write('AGENTS.md', '`guide`\n- ' + RULE + '\n`docs/moved.md`\n')
        self.write('wiki/README.md', '# Router\n')
        self.write('wiki/guide.md', '# Guide\n> NEVER  COMMIT DIRECTLY TO MAIN.\n')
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

    def test_default_and_strict_are_unchanged(self):
        self.make_old(self.root / 'wiki/guide.md')
        result = self.run_check()
        self.assertEqual((result.stdout, result.stderr, result.returncode), (
            'AGENTS.md              57 B  (cap 8192)\n'
            'guide                  64 B  (cap 16384)\n'
            'ok\n', '', 0))
        strict = self.run_check('--strict')
        self.assertEqual((strict.stdout, strict.stderr, strict.returncode),
                         (result.stdout, result.stderr, result.returncode))
        self.assertEqual(self.data()['warnings'], [])

    def test_age_and_strict(self):
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/guide.md', 'heading': 'Guide'})
        self.save(sourceMaxAgeDays=90)
        self.make_old(self.root / 'wiki/guide.md', self.root / 'AGENTS.md')
        self.assertEqual([(w['kind'], w['file']) for w in self.data()['warnings']], [('age', 'wiki/guide.md')])
        result = self.run_check()
        self.assertEqual((result.stdout.splitlines()[-1], result.returncode), ('ok, 1 warning(s)', 0))
        self.assertTrue(self.run_check('--strict').stdout.endswith('1 warning(s)\n'))
        strict = self.run_check('--strict', '--json')
        self.assertEqual((strict.returncode, json.loads(strict.stdout)['ok']), (1, False))
        self.assertEqual(json.loads(strict.stdout), self.data('--strict'))
        os.utime(self.root / 'wiki/guide.md', None)
        self.assertEqual(self.data()['warnings'], [])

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

    def test_age_with_missing_sibling_and_outside_source(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / 'x.md'
        target.write_text('# X\n')
        self.make_old(target, self.root / 'wiki/guide.md')
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/missing.md'})
        try:
            os.symlink(target, self.root / 'wiki/out.md')
            self.cfg['topics']['guide']['sources'].append({'path': 'wiki/out.md'})
        except (OSError, NotImplementedError):
            pass
        self.save(sourceMaxAgeDays=90)
        data = self.data()
        self.assertTrue(any(p['kind'] == 'source' for p in data['problems']))
        self.assertEqual([(w['kind'], w['file']) for w in data['warnings']],
                         [('age', 'wiki/guide.md')])
        self.assertIn('problem(s), 1 warning(s)', self.run_check().stdout)

    def test_repeated_lines(self):
        self.save(repeatedLines=True)
        self.write('wiki/guide.md', '# Guide\nSome prose.\n2. NEVER  COMMIT DIRECTLY TO MAIN.\n')
        self.assertEqual([w['message'] for w in self.data()['warnings']],
                         ['repeated line in AGENTS.md, wiki/guide.md: ' + RULE])
        self.write('AGENTS.md', '`guide`\n')
        self.write('wiki/guide.md', '# A heading that is repeated many times\n'
                   '# A heading that is repeated many times\n'
                   '| a repeated table row with a long enough value |\n'
                   '| a repeated table row with a long enough value |\n'
                   '```\na repeated fenced line that is long enough\n```\n'
                   'a repeated line within a single source only\n'
                   'a repeated line within a single source only\n')
        self.assertEqual(self.data()['warnings'], [])

    def test_aliases_of_one_file_are_not_repeats(self):
        self.write('AGENTS.md', '`guide` `hard` `soft` `alias`\n')
        os.link(self.root / 'wiki/guide.md', self.root / 'wiki/hard.md')
        self.cfg['topics']['hard'] = {'sources': [{'path': 'wiki/hard.md'}]}
        try:
            os.symlink('guide.md', self.root / 'wiki/soft.md')
            self.cfg['topics']['soft'] = {'sources': [{'path': 'wiki/soft.md'}]}
        except (OSError, NotImplementedError):
            pass
        if os.path.exists(self.root / 'WIKI/GUIDE.MD'):  # case-insensitive filesystem
            self.cfg['topics']['alias'] = {'sources': [{'path': 'WIKI/GUIDE.MD'}]}
        self.save(repeatedLines=True)
        self.assertEqual(self.data()['warnings'], [])

    def test_kernel_routed_as_source_is_not_a_repeat(self):
        self.cfg['topics']['guide']['sources'] = [{'path': 'AGENTS.md', 'heading': 'Kernel'},
                                                  {'path': 'AGENTS.md'}]
        self.save(backtickedPaths=True, repeatedLines=True)
        self.write('AGENTS.md', '# Kernel\n- ' + RULE + ' Always, for every change.\n`docs/moved.md`\n')
        self.assertEqual([w['kind'] for w in self.data()['warnings']], ['path'])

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

    def test_mounts_and_summary(self):
        self.cfg['mounts'] = {'kb': {'root': 'modules/kb'}}
        self.save(backtickedPaths=True)
        mounted = {'topics': {}, 'warnings': {'backtickedPaths': True}}
        self.write('modules/kb/AGENTS.md', '`missing/file.md`\n')
        self.write('modules/kb/wiki/README.md', '# Router\n')
        self.write('modules/kb/wiki/ai-context.json', json.dumps(mounted))
        data = self.data()
        self.assertEqual(len(data['warnings']), 1)
        self.assertEqual(len(data['mounts'][0]['warnings']), 1)
        result = self.run_check()
        self.assertIn('WARN mount kb:', result.stdout)
        self.assertTrue(result.stdout.endswith('ok, 2 warning(s)\n'))
        self.assertTrue(self.run_check('--strict').stdout.endswith('2 root(s) failed, 2 warning(s)\n'))
        mounted['warnings'] = {'backtickedPaths': 'bad'}
        self.write('modules/kb/wiki/ai-context.json', json.dumps(mounted))
        mount = self.data()['mounts'][0]
        self.assertEqual((mount['warnings'], mount['problems'][0]['kind']), ([], 'mount'))
        self.assertTrue(self.run_check().stdout.endswith('1 root(s) failed, 1 warning(s)\n'))


if __name__ == '__main__':
    unittest.main()
