"""Literal discovery stays inside the sections the router can load."""
import json
import os
from unittest.mock import patch
import test_ai_context_mounts as mounts
from fixture_helpers import run_router


class FindTests(mounts.MountFixture):
    def test_routed_fixture_and_newly_selected_section(self):
        root = mounts.SKILL / 'evals/fixtures/routed'
        log = self.parent / 'loads.jsonl'
        env = {'AI_CONTEXT_ROOT': str(root), 'AI_CONTEXT_LOG': str(log)}
        first = 'debugging  wiki/debugging.md:16  Failure codes\n'
        result = run_router(mounts.SCRIPT, '--find', 'E_CAPTCHA', overrides=env)
        self.assertEqual((result.returncode, result.stderr, result.stdout), (0, '', first))

        cfg = json.loads((root / 'wiki/ai-context.json').read_text(encoding='utf-8'))
        cfg['topics']['backoff'] = {'sources': [{'path': 'notes/retry-policy.md', 'heading': 'Backoff'}]}
        env['AI_CONTEXT_CONFIG'] = str(self.write('search.json', json.dumps(cfg)))
        result = run_router(mounts.SCRIPT, '--find', 'E_CAPTCHA', overrides=env)
        self.assertEqual(result.stdout, first + 'backoff  notes/retry-policy.md:9  Backoff\n')
        for query in ('store_rows', 'E.CAPTCHA', 'e_captcha'):
            result = run_router(mounts.SCRIPT, '--find', query, overrides=env)
            self.assertEqual((result.returncode, result.stderr, result.stdout), (0, '', ''))
        self.assertFalse(log.exists())

    def test_first_hit_per_topic_in_catalog_order_including_shared_sources(self):
        self.write('wiki/guide.md', 'Intro\n## Guide\n### 中文\n```\n# Example\nGuide\n```\n')
        self.cfg['topics']['also'] = {'sources': [{'path': 'wiki/guide.md', 'heading': '中文'},
                                                  {'path': 'wiki/guide.md'}]}
        self.save_configs()
        result = self.cli('--find', 'Guide')
        self.assertEqual(result.stdout, 'guide  wiki/guide.md:2  Guide\n'
                         'also  wiki/guide.md:6  中文\n'
                         'kb/guide  modules/kb-core/wiki/guide.md:1  Guide\n')

    def test_reported_path_reaches_the_match_after_a_directory_symlink(self):
        self.write('wiki/tree/guide.md', '# Selected\nTarget\n')
        sub = self.root / 'wiki/tree/sub'
        sub.mkdir()
        self.symlink(self.root / 'wiki/alias', sub, directory=True)
        self.symlink(self.root / 'wiki/direct.md', sub.parent / 'guide.md')
        if (self.root / 'wiki/alias/../guide.md').resolve() != sub.parent / 'guide.md':
            self.skipTest('platform resolves .. before following directory symlinks')
        self.cfg['topics']['guide']['sources'] = [{'path': 'wiki/alias/../guide.md'}]
        self.cfg['topics']['direct'] = {'sources': [{'path': 'wiki/direct.md'}]}
        self.save_configs()
        result = self.cli('--find', 'Target')
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertEqual(result.stdout, 'guide  wiki/tree/guide.md:2  Selected\n'
                         'direct  wiki/direct.md:2  Selected\n')

    def test_external_alias_to_contained_source_prints_only_the_contained_path(self):
        alias = self.parent / 'alias.md'
        self.symlink(alias, self.root / 'wiki/guide.md')
        self.cfg['topics']['guide']['sources'] = [{'path': str(alias)}]
        self.save_configs()
        result = self.cli('--find', 'Local.')
        self.assertEqual(result.stdout, 'guide  wiki/guide.md:2  Guide\n')

    def test_frontmatter_defaults_overrides_and_original_offsets(self):
        page = '---\n# Metadata\nkey: value\n---\n\nBody\n'
        self.write('wiki/guide.md', page)
        self.write('modules/kb-core/wiki/guide.md', page)
        self.cfg['stripFrontmatter'] = True
        self.cfg['topics']['raw'] = {'sources': [{'path': 'wiki/guide.md', 'frontmatter': True,
                                                  'stripFrontmatter': False}]}
        self.save_configs()
        self.assertEqual(self.cli('--find', 'value').stdout, 'raw  wiki/guide.md:3\n'
                         'kb/guide  modules/kb-core/wiki/guide.md:3  Metadata\n')
        self.assertEqual(self.cli('--find', 'Body').stdout, 'guide  wiki/guide.md:6\n'
                         'raw  wiki/guide.md:6\nkb/guide  modules/kb-core/wiki/guide.md:6  Metadata\n')

    def test_late_source_failure_even_after_a_match(self):
        self.inner_cfg['topics']['guide']['sources'].append({'path': 'wiki/missing.md'})
        self.save_configs()
        for query in ('Guide', 'absent'):
            result = self.cli('--find', query)
            self.assert_failure(result, 'kb/guide', 'missing.md')
            self.assertEqual(result.stdout, '')

    def test_missing_mount_blocks_incomplete_search(self):
        self.cfg['mounts']['other'] = {'root': 'modules/missing'}
        self.save_configs()
        result = self.cli('--find', 'Guide')
        self.assert_failure(result, 'other', 'missing root')
        self.assertEqual(result.stdout, '')

    def test_one_nonempty_query_unless_flag_is_a_topic(self):
        for args in [(), ('',), ('a', 'b')]:
            result = self.cli('--find', *args)
            self.assert_failure(result, '--find requires one nonempty query')
            self.assertEqual(result.stdout, '')
        result = self.cli('--find', '--cout', 'E_CAPTCHA')
        self.assert_failure(result, '--find', 'unknown option', '--cout', '--count')
        self.assertEqual(result.stdout, '')
        self.cfg['topics']['--find'] = self.cfg['topics']['guide']
        self.save_configs()
        self.assertEqual(self.cli('--find', 'guide').stdout, self.cli('guide', 'guide').stdout)

    def test_best_effort_skips_failed_topics_and_mounts(self):
        self.cfg['topics']['old'] = {'sources': [{'path': 'wiki/guide.md', 'heading': 'Renamed'}]}
        self.cfg['mounts']['other'] = {'root': 'modules/missing'}
        self.inner_cfg['topics']['guide']['sources'].append({'path': 'wiki/missing.md'})
        self.inner_cfg['topics']['healthy'] = self.config('Healthy')['topics']['guide']
        self.save_configs()
        self.assert_failure(self.cli('--find', 'Guide'), 'old', 'Renamed')
        result = self.cli('--find', '--best-effort', 'Guide')
        self.assert_failure(result, 'old', 'Renamed', 'kb/guide', 'missing.md', 'other', 'missing root')
        self.assertEqual(result.stdout, 'guide  wiki/guide.md:1  Guide\n'
                         'kb/healthy  modules/kb-core/wiki/guide.md:1  Guide\n')
        result = self.cli('--find', '--best-effort', 'absent')
        self.assert_failure(result, 'old', 'kb/guide', 'other')
        self.assertEqual(result.stdout, '')

    def test_best_effort_excludes_local_topics_shadowed_by_a_mount(self):
        self.cfg['topics']['kb/debug'] = self.cfg['topics']['guide']
        self.save_configs()
        result = self.cli('--find', '--best-effort', '--bytes', '--json', 'Local.')
        self.assert_failure(result, 'mount kb:', 'collision')
        matches = json.loads(result.stdout)['matches']
        self.assertEqual([match['topic'] for match in matches], ['guide'])

    def test_json_fields_and_literal_last_argument(self):
        self.write('wiki/two  words.md', '--json\n# Team  Guide\nE_BLUE\n#\nE_EMPTY\n')
        self.cfg['topics']['guide']['sources'] = [{'path': 'wiki/two  words.md'}]
        self.save_configs()
        self.assertEqual(self.cli('--find', '--json').stdout, 'guide  wiki/two  words.md:1\n')
        for query, fields in [('--cout', None), ('--json', {'line': 1}), ('E_BLUE', {'line': 3, 'heading': 'Team  Guide'}),
                              ('E_EMPTY', {'line': 5, 'heading': ''}), ('absent', None)]:
            result = self.cli('--find', '--json', query)
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            matches = [dict(topic='guide', path='wiki/two  words.md', **fields)] if fields else []
            self.assertEqual(json.loads(result.stdout), dict(schemaVersion=1, version=mounts.router.VERSION,
                                                             ok=True, matches=matches, problems=[]))
        result = self.cli('--find', '--json', '')
        self.assert_failure(result, 'query')
        self.assertEqual(result.stdout, '')

    def test_json_failures_distinguish_topics_from_rejected_mounts(self):
        self.write('wiki/guide.md', '# Guide\nE_BLUE\n')
        guide = self.cfg['topics']['guide']
        self.cfg['topics']['guide'] = dict(guide, sources={})
        self.save_configs()
        result = self.cli('--find', 'E_BLUE')
        self.assert_failure(result, 'topics.guide.sources: expected a list')
        self.assertEqual(result.stdout, '')

        self.cfg['topics']['broken'] = self.cfg['topics']['guide']
        self.cfg['topics']['guide'] = guide
        self.inner_cfg['topics']['broken'] = {'sources': {}}
        self.save_configs()
        result = self.cli('--find', '--json', 'Guide')
        self.assert_failure(result, 'broken')
        self.assertEqual(result.stdout, '')
        result = self.cli('--find', '--json', '--best-effort', 'Guide')
        self.assert_failure(result, 'broken', 'mount kb')
        data = json.loads(result.stdout)
        self.assertFalse(data['ok'])
        self.assertEqual([hit['topic'] for hit in data['matches']], ['guide'])
        topic, mount = data['problems']
        self.assertEqual((topic['kind'], topic['topic']), ('source', 'broken'))
        self.assertEqual((mount['kind'], mount['mount']), ('mount', 'kb'))
        for problem in data['problems']:
            self.assertIn('topics.broken.sources: expected a list', problem['message'])
            self.assertIn(problem['message'], result.stderr)

    def test_nfc_compares_both_spellings_without_changing_labels(self):
        composed, decomposed = 'Café', 'Cafe\u0301'
        self.write('wiki/guide.md', f'# {decomposed}\n')
        self.write('modules/kb-core/wiki/guide.md', f'# {composed}\n')
        self.cfg['topics'][decomposed] = self.cfg['topics'].pop('guide')
        self.save_configs()
        local = f'{decomposed}  wiki/guide.md:1  {decomposed}\n'
        mounted = f'kb/guide  modules/kb-core/wiki/guide.md:1  {composed}\n'
        for query, expected in [(composed, mounted), (decomposed, local)]:
            self.assertEqual(self.cli('--find', query).stdout, expected)
            self.assertEqual(self.cli('--find', '--nfc', query).stdout, local + mounted)
        result = self.cli('--find', '--nfc', 'café')
        self.assertEqual((result.returncode, result.stderr, result.stdout), (0, '', ''))

    def test_bytes_match_individual_previews_without_logging(self):
        self.write('wiki/guide.md', '# Guide\nCafé\n# Details\nMore.\n')
        self.cfg['topics']['short'] = {'sources': [{'path': 'wiki/guide.md', 'heading': 'Guide'}]}
        self.save_configs()
        log = self.parent / 'loads.jsonl'
        result = run_router(mounts.SCRIPT, '--find', '--bytes', '--json', 'Guide',
                            overrides={'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_LOG': str(log)})
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertFalse(log.exists())
        hits = json.loads(result.stdout)['matches']
        self.assertEqual([hit['topic'] for hit in hits], ['guide', 'short', 'kb/guide'])
        for hit in hits:
            preview = self.cli('--preview', '--json', hit['topic'])
            self.assertEqual(hit['bytes'], json.loads(preview.stdout)['bytes'])
        self.assertGreater(hits[0]['bytes'], hits[1]['bytes'])
        with patch.object(mounts.router, 'render', wraps=mounts.router.render) as render:
            self.assertEqual(self.call_main('--find', 'Guide')[0], 0)
            self.assertEqual(self.call_main('--find', '--bytes', 'absent')[0], 0)
            render.assert_not_called()

    def test_bytes_use_the_same_read_as_the_hit(self):
        del self.cfg['mounts']
        self.save_configs()
        size = json.loads(self.cli('--preview', '--json', 'guide').stdout)['bytes']
        with patch.object(mounts.router, 'source_lines', wraps=mounts.router.source_lines) as read:
            code, output, errors = self.call_main('--find', '--bytes', 'Local.')
        self.assertEqual((code, errors), (0, ''))
        self.assertEqual(output, f'guide  wiki/guide.md:2  Guide  bytes={size}\n')
        read.assert_called_once()

    def test_count_accepts_the_same_paths_as_plain_search(self):
        self.assert_search_path('wiki/guide.md/')

        with self.subTest(path='long symlink chain'):
            page = target = self.root / 'wiki/guide.md'
            for i in range(50):
                link = self.root / f'wiki/link{i}'
                self.symlink(link, target)
                target = link
            if target.resolve() != page.resolve():
                self.skipTest('long symlink chains unsupported')
            self.assert_search_path('wiki/link49')

    def assert_search_path(self, name):
        self.cfg['topics']['guide']['sources'] = [{'path': name}]
        self.save_configs()
        for flags in ((), ('--count',), ('--count', '--best-effort')):
            with self.subTest(name=name, flags=flags):
                result = self.cli('--find', '--json', *flags, 'Local.')
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                hit = dict(topic='guide', path='wiki/guide.md', line=2, heading='Guide')
                if flags:
                    hit['count'] = 1
                self.assertEqual(json.loads(result.stdout)['matches'], [hit])

    def test_save_before_open_counts_the_file_read_and_its_hard_link_once(self):
        page = self.root / 'wiki/guide.md'
        replacement = self.write('wiki/new.md', '# Saved\nUpdated.\n')
        try:
            os.link(replacement, self.root / 'wiki/hard.md')
        except (OSError, NotImplementedError):
            self.skipTest('hard links unavailable')
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/hard.md'})
        self.save_configs()
        real_open = open

        def save_before_open(path, *args, **kwargs):
            if path == str(page):
                replacement.replace(page)
            return real_open(path, *args, **kwargs)

        with patch('builtins.open', side_effect=save_before_open):
            result = self.call_main('--find', '--count', 'Updated.')
        self.assertEqual(result, (0, 'guide  wiki/guide.md:2  Saved  count=1\n', ''))

    def test_save_after_either_overlapping_read_keeps_one_location(self):
        del self.cfg['mounts']
        page = self.root / 'wiki/guide.md'
        self.symlink(self.root / 'wiki/alias.md', page)
        self.cfg['topics']['guide']['sources'].insert(0, {'path': 'wiki/alias.md', 'heading': 'Guide'})
        self.save_configs()
        read = mounts.router.source_lines
        updated = '# Guide\nLocal. Updated.\n'

        def save_after_read(src, *args):
            result = read(src, *args)
            if src['path'] == save_after:
                self.write('wiki/new.md', updated).replace(page)
                saved_after.append(src['path'])
            return result

        for save_after in ('wiki/alias.md', 'wiki/guide.md'):
            with self.subTest(save_after=save_after), patch.object(mounts.router, 'source_lines', save_after_read):
                self.write('wiki/guide.md', '# Guide\nLocal.\n')
                saved_after = []
                result = self.call_main('--find', '--count', 'Local.')
                self.assertEqual(saved_after, [save_after])
                self.assertEqual(page.read_text(encoding='utf-8'), updated)
                self.assertEqual(result, (0, 'guide  wiki/alias.md:2  Guide  count=1\n', ''))

    def test_count_shared_lines_once_and_keep_first_alias(self):
        self.write('wiki/guide.md', '# Guide\nE_RATE\nE_RATE\n')
        self.symlink(self.root / 'wiki/alias.md', self.root / 'wiki/guide.md')
        self.cfg['topics']['guide']['sources'].insert(0, {'path': 'wiki/alias.md'})
        self.save_configs()
        result = self.cli('--find', '--count', 'E_RATE')
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        self.assertEqual(result.stdout, 'guide  wiki/alias.md:2  Guide  count=2\n')

    def test_count_distinct_selected_lines_and_keep_first_hit(self):
        self.write('wiki/guide.md', '# Summary\nE_RATE E_RATE Café\n# Recovery\nE_RATE: Retry. Cafe\u0301\n'
                   '# Archive\nE_RATE Café\n')
        self.cfg['topics']['guide']['sources'] = [
            {'path': 'wiki/guide.md', 'heading': heading} for heading in ('Summary', 'Recovery', 'Summary')]
        self.save_configs()
        first = 'guide  wiki/guide.md:2  Summary'
        self.assertEqual(self.cli('--find', 'E_RATE').stdout, first + '\n')
        self.assertEqual(self.cli('--find', '--count', 'E_RATE').stdout, first + '  count=2\n')
        size = json.loads(self.cli('--preview', '--json', 'guide').stdout)['bytes']
        self.assertEqual(self.cli('--find', '--bytes', '--count', 'E_RATE').stdout,
                         f'{first}  count=2  bytes={size}\n')
        for query in ('Café', 'Cafe\u0301'):
            result = self.cli('--find', '--count', '--json', '--bytes', '--nfc', '--best-effort', query)
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            self.assertEqual(json.loads(result.stdout)['matches'], [
                dict(topic='guide', path='wiki/guide.md', line=2, heading='Summary', count=2, bytes=size)])
