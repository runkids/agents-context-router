"""A broken main config fails with one line that names the file or field."""
import json
from pathlib import Path
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
from fixture_helpers import SCRIPT, run_router, write_fixture


class ConfigErrorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        write_fixture(self.root, 'AGENTS.md', '`guide` `other`\n')
        write_fixture(self.root, 'wiki/README.md', '# Topics\n')
        write_fixture(self.root, 'wiki/guide.md', '# Guide\n')
        self.config = self.root / 'wiki/ai-context.json'
        self.topic = {'sources': [{'path': 'wiki/guide.md'}]}

    def cli(self, *args):
        return run_router(SCRIPT, *args, overrides={'AI_CONTEXT_ROOT': str(self.root)})

    def assert_one_line(self, args, *details):
        result = self.cli(*args)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertEqual(len(output.splitlines()), 1, output)
        for detail in (str(self.config), *details):
            self.assertIn(detail, output)
        if args == ('check',):
            self.assertEqual(result.stderr, '')
        else:
            self.assertEqual(result.stdout, '')

    def test_unreadable_config_names_the_file(self):
        for content, reason in [(b'{"topics": {},}', 'invalid JSON'),
                                (b'\xef\xbb\xbf{"topics": {}}', 'BOM'),
                                (b'\xff', 'invalid UTF-8')]:
            self.config.write_bytes(content)
            for args in [('list',), ('check',), ('check', '--json'), ('guide',)]:
                with self.subTest(reason=reason, args=args):
                    self.assert_one_line(args, reason)
        self.config.unlink()
        self.config.mkdir()
        for args in [('list',), ('check',)]:
            self.assert_one_line(args, f'config {self.config}:')

    def test_check_rejects_reserved_topic_names_only(self):
        for name in ('check', 'list', '--version', '-h', '--help', '--find'):
            with self.subTest(name=name):
                write_fixture(self.root, 'AGENTS.md', f'`{name}`\n')
                self.config.write_text(json.dumps({'topics': {name: self.topic}}), encoding='utf-8')
                if name in ('check', 'list', '--version'):
                    self.assert_one_line(('check',), repr(name), 'reserved')
                else:
                    self.assertEqual(self.cli('check').returncode, 0)
                    self.assertIn('# Guide', self.cli(name).stdout)

    def test_check_flags_edge_whitespace_without_changing_lookup(self):
        for name in ('guide ', ' guide', 'guide\t'):
            with self.subTest(name=name):
                write_fixture(self.root, 'AGENTS.md', f'`guide` `{name}`\n')
                topics = {'guide': self.topic, name: self.topic}
                self.config.write_text(json.dumps({'topics': topics}), encoding='utf-8')
                self.assert_one_line(('check',), repr(name), 'whitespace')
                self.assertIn('# Guide', self.cli(name).stdout)

    def test_duplicate_key_names_the_key(self):
        topic = json.dumps(self.topic)
        self.config.write_text('{"topics": {"guide": %s, "guide": %s}}' % (topic, topic), encoding='utf-8')
        for args in [('list',), ('check',), ('check', '--json'), ('guide',)]:
            with self.subTest(args=args):
                self.assert_one_line(args, "duplicate key 'guide'")

    def test_wrong_shape_names_the_field(self):
        good = {'guide': self.topic}
        for cfg, field in [([], 'expected an object'), ({}, 'topics:'), ({'topics': []}, 'topics:'),
                           ({'topics': {'guide': 'wiki/guide.md'}}, 'topics.guide:'),
                           ({'topics': {'guide': {}}}, 'topics.guide.sources:'),
                           ({'topics': {'guide': {'sources': ['wiki/guide.md']}}}, 'topics.guide.sources:'),
                           ({'topics': {'guide': {'sources': [{}]}}}, 'topics.guide.sources.path:'),
                           ({'topics': {'guide': dict(self.topic, maxBytes='9')}}, 'topics.guide.maxBytes:'),
                           ({'topics': good, 'budgets': []}, 'budgets:'),
                           ({'topics': good, 'budgets': {'defaultTopicMaxBytes': '9'}},
                            'budgets.defaultTopicMaxBytes:'),
                           ({'topics': good, 'budgets': {'defaultTopicMaxBytes': False}},
                            'budgets.defaultTopicMaxBytes:'),
                           ({'topics': good, 'unrouted': []}, 'unrouted:'),
                           ({'topics': good, 'wikiDir': 1}, 'wikiDir:')]:
            with self.subTest(cfg=cfg):
                self.config.write_text(json.dumps(cfg), encoding='utf-8')
                self.assert_one_line(('check',), field)

    def test_bad_topic_does_not_block_other_topics(self):
        for bad in ['wiki/guide.md', None, 5]:
            with self.subTest(bad=bad):
                self.config.write_text(json.dumps({'topics': {'other': bad, 'guide': self.topic}}),
                                       encoding='utf-8')
                self.assertEqual(self.cli('list').returncode, 0)
                self.assertEqual(self.cli('guide').returncode, 0)
                self.assert_one_line(('other',), 'topics.other:')

    def test_loose_values_that_worked_still_work(self):
        self.config.write_text(json.dumps({'topics': {'guide': dict(self.topic, description=1, maxBytes=9e3)},
                                           'budgets': {'rootInstructionsMaxBytes': 8192.0}}), encoding='utf-8')
        result = self.cli('check')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
