"""A preview describes the requested load without printing or logging it."""
import json
import os
from unittest.mock import patch

import test_ai_context_mounts as mounts
from fixture_helpers import run_router


class PreviewTests(mounts.MountFixture):
    def preview(self, *args):
        log = self.parent / 'loads.jsonl'
        result = run_router(mounts.SCRIPT, '--preview', '--json', *args, overrides={
            'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_LOG': str(log)})
        self.assertFalse(log.exists())
        return result

    def test_routed_fixture_matches_load_with_mount_and_repetition(self):
        script = mounts.SKILL / 'evals/fixtures/routed/scripts/ai-context.py'
        local = {'path': 'wiki/build-and-deploy.md', 'startLine': 1, 'endLine': 16, 'omitted': False}
        mounted = {'path': 'modules/kb-core/wiki/guide.md', 'startLine': 1, 'endLine': 3, 'omitted': False}
        for source, name in [(local, 'build-deploy'), (mounted, 'kb/guide')]:
            block = run_router(script, name, encoding=None).stdout
            source['bytes'] = len(block) - len(os.linesep)
        names = ['build-deploy', 'kb/guide']
        for args in [names, names + names[:1], ['--dedupe'] + names + names[:1]]:
            with self.subTest(args=args):
                load = run_router(script, *args, encoding=None)
                result = run_router(script, '--preview', '--json', *args)
                self.assertEqual((load.returncode, result.returncode, result.stderr), (0, 0, ''))
                size = len(load.stdout)
                topics = [{'name': 'build-deploy', 'sources': [local]},
                          {'name': 'kb/guide', 'sources': [mounted]}]
                if len(args) > 2:
                    last = dict(local, omitted=args[0] == '--dedupe')
                    if last['omitted']:
                        last['bytes'] = 0
                    topics.append({'name': 'build-deploy', 'sources': [last]})
                self.assertEqual(json.loads(result.stdout), {
                    'schemaVersion': 1, 'version': mounts.router.VERSION,
                    'ok': True, 'problems': [], 'bytes': size, 'topics': topics})

    def test_original_lines_and_utf8_size_after_stripping_and_compaction(self):
        self.write('wiki/guide.md', '---\n## 選擇\n---\n\n# Guide\n## 選擇\n'
                   '[wiki/guide.md](guide.md)\n### Child\n秘密\n\n## Other\n')
        self.cfg.update(stripFrontmatter=True, compactPathLinks=True)
        self.cfg['topics']['guide']['sources'] = [{'path': 'wiki/guide.md', 'heading': '選擇'}]
        self.cfg['topics']['broken'] = {'sources': [{'path': 'missing.md'}]}
        self.save_configs()
        result = self.preview('guide')
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        data = json.loads(result.stdout)
        expected = '<!-- wiki/guide.md § 選擇 -->\n## 選擇\n`wiki/guide.md`\n### Child\n秘密\n'
        size = len(expected.replace('\n', os.linesep).encode())
        self.assertEqual(data['bytes'], size)
        self.assertEqual(data['topics'], [{'name': 'guide', 'sources': [
            {'path': 'wiki/guide.md', 'heading': '選擇', 'startLine': 6, 'endLine': 9, 'omitted': False,
             'bytes': size - len(os.linesep)}]}])

    def test_source_costs_follow_utf8_bodies(self):
        self.cfg['topics']['guide']['sources'].append({'path': 'wiki/b.md'})
        self.save_configs()
        extra = len(os.linesep) - 1
        for a, b, costs in [('a', '界', [87, 211]), ('界', 'b', [215, 83])]:
            self.write('wiki/guide.md', a * 64)
            self.write('wiki/b.md', b * 64)
            data = json.loads(self.preview('guide').stdout)
            self.assertEqual(data['bytes'], 301 + 5 * extra)
            self.assertEqual([s['bytes'] for s in data['topics'][0]['sources']], [n + extra for n in costs])

    def test_limit_matches_native_output_before_printing_or_logging(self):
        self.write('wiki/b.md', 'b' * 174)
        for name in ['a', 'c']:
            self.write(f'wiki/{name}.md', name * 25)
            self.cfg['topics'][name] = {'maxBytes': 256, 'sources': [
                {'path': 'wiki/b.md'}, {'path': f'wiki/{name}.md'}]}
        self.cfg['topics']['empty'] = {'sources': []}
        self.save_configs()
        log = self.parent / 'loads.jsonl'
        for flags, names in [([], ['a', 'c']), (['--dedupe'], ['a', 'c']), ([], ['empty', 'a'])]:
            load = run_router(mounts.SCRIPT, *flags, *names, encoding=None,
                              overrides={'AI_CONTEXT_ROOT': str(self.root)})
            size = len(load.stdout)
            args = [*flags, '--max-bytes', str(size), *names]
            capped = run_router(mounts.SCRIPT, *args, encoding=None, overrides={'AI_CONTEXT_ROOT': str(self.root)})
            self.assertEqual((capped.returncode, capped.stdout), (0, load.stdout))
            self.assertEqual(json.loads(self.preview(*args).stdout)['bytes'], size)
            for prefix in [[], ['--preview', '--json', '--explain']]:
                result = run_router(mounts.SCRIPT, *prefix, *flags, '--max-bytes', str(size - 1), *names,
                                    overrides={'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_LOG': str(log)})
                self.assertEqual((result.returncode, result.stdout), (1, ''))
                self.assertIn(f'{size} B > {size - 1} B', result.stderr)
                self.assertFalse(log.exists())

    def test_limit_arguments(self):
        invalid = ['', '-1', '+1', '1.0', ' 1', '１２']
        for args in [()] + [(value, 'guide') for value in invalid]:
            result = self.preview('--max-bytes', *args)
            self.assertEqual((result.returncode, result.stdout), (1, ''))
            self.assertEqual(result.stderr, '--max-bytes requires a nonnegative decimal integer\n')
        self.assertIn('> 0 B', self.cli('--max-bytes', '0', 'guide').stderr)

    def test_limit_ignores_leading_zeros(self):
        for run in (self.cli, self.preview):
            with self.subTest(command=run.__name__):
                result = run('--max-bytes', '0' * 4301 + '999', 'guide')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, run('guide').stdout)

    def test_whole_file_ranges_after_frontmatter_and_blank_lines(self):
        self.cfg['stripFrontmatter'] = True
        self.save_configs()
        for body, start, end in [('\n# Guide\ntext\n\n', 5, 6), (' \n', None, None)]:
            self.write('wiki/guide.md', '---\ntitle: T\n---\n' + body)
            result = self.preview('guide')
            self.assertEqual(result.returncode, 0, result.stderr)
            source = json.loads(result.stdout)['topics'][0]['sources'][0]
            self.assertEqual((source['startLine'], source['endLine']), (start, end))

    def test_containment_only_uses_kept_ranges_from_earlier_topics(self):
        self.write('wiki/guide.md', '# Guide\n## Build\nCompile first.\n## Ship\nPublish.\n')
        whole = {'path': 'wiki/guide.md'}
        build = dict(whole, heading='Build')
        self.cfg['topics'].update(build={'sources': [build]}, both={'sources': [whole, build]})
        self.cfg['topics']['alias'] = {'sources': [{'path': 'wiki/retired/../guide.md'}]}
        self.cfg['topics']['outer'] = {'sources': [{'path': 'modules/kb-core/wiki/guide.md'}]}
        self.save_configs()
        for args, expected in [
                (['--dedupe', 'guide', 'build'], [None, 'guide']),
                (['guide', 'alias'], [None, 'guide']),
                (['outer', 'kb/guide'], [None, None]),
                (['build', 'guide'], [None, None]),
                (['both', 'guide', 'build'], [None, None, 'both', 'both']),
                (['--dedupe', 'guide', 'guide'], [None, None]),
                (['kb/guide', 'kb/guide'], [None, 'kb/guide'])]:
            result = self.preview('--explain', *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            topics = json.loads(result.stdout)['topics']
            self.assertEqual([s.get('containedIn') for t in topics for s in t['sources']], expected)
        plain = json.loads(self.preview('guide', 'build').stdout)['topics']
        self.assertEqual([(s['startLine'], s['endLine']) for t in plain for s in t['sources']], [(1, 5), (2, 3)])
        self.assertNotIn('containedIn', plain[1]['sources'][0])
        self.write('wiki/guide.md', '  ')
        topics = json.loads(self.preview('--explain', 'guide', 'guide').stdout)['topics']
        self.assertNotIn('containedIn', topics[1]['sources'][0])

    def test_containment_across_case_aliases_of_a_mount(self):
        if not (self.root / 'modules/KB-CORE').is_dir():
            self.skipTest('requires a case-insensitive filesystem')
        self.cfg['mounts']['alias'] = {'root': 'modules/KB-CORE'}
        self.save_configs()
        result = self.preview('--explain', 'kb/guide', 'alias/guide')
        self.assertEqual(result.returncode, 0, result.stderr)
        second = json.loads(result.stdout)['topics'][1]['sources'][0]
        self.assertEqual(second.get('containedIn'), 'kb/guide')

    def test_explain_kernel_replaced_between_topics(self):
        kernel = self.root / 'AGENTS.md'
        try:
            os.link(kernel, self.root / 'old.md')
        except (OSError, NotImplementedError) as error:
            self.skipTest('hard links unavailable: ' + str(error))
        self.write('new.md', 'New kernel.')
        self.cfg['topics']['after'] = {'sources': [{'path': 'old.md'}, {'path': 'AGENTS.md'}]}
        self.save_configs()
        render = mounts.router.render

        def replace_after_first(cfg, name, **kwargs):
            result = render(cfg, name, **kwargs)
            if name == 'guide':
                (self.root / 'new.md').replace(kernel)
            return result

        with patch.object(mounts.router, 'render', side_effect=replace_after_first):
            code, out, err = self.call_main('--preview', '--json', '--explain', 'guide', 'after')
        self.assertEqual(code, 0, err)
        sources = json.loads(out)['topics'][1]['sources']
        self.assertEqual([s.get('kernel') for s in sources], [None, True])

    def test_explain_uses_the_file_read_before_replacement(self):
        self.write('AGENTS.md', '# Guide\nLocal.\n')
        self.cfg['topics']['kernel'] = {'sources': [{'path': 'AGENTS.md'}]}
        self.save_configs()
        kernel = (self.root / 'AGENTS.md').stat()
        read = mounts.router.source_lines

        def replace_after_read(src, *args):
            result = read(src, *args)
            if src['path'] == 'wiki/guide.md':
                (self.root / 'AGENTS.md').replace(self.root / 'wiki/guide.md')
            return result

        with patch.object(mounts.router, 'source_lines', side_effect=replace_after_read):
            code, out, err = self.call_main('--preview', '--json', '--explain', 'kernel', 'guide')
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.samestat(kernel, (self.root / 'wiki/guide.md').stat()))
        first, second = json.loads(out)['topics']
        self.assertIs(first['sources'][0]['kernel'], True)
        source = second['sources'][0]
        self.assertNotIn('kernel', source)
        self.assertNotIn('containedIn', source)

    def test_explain_kernel_per_owner(self):
        self.cfg['topics']['guide']['sources'] = [{'path': 'AGENTS.md'}]
        self.inner_cfg['rootInstructions'] = 'wiki/guide.md'
        self.save_configs()
        for flags in [[], ['--explain']]:
            topics = json.loads(self.preview(*flags, 'guide', 'kb/guide').stdout)['topics']
            self.assertEqual([t['sources'][0].get('kernel') for t in topics],
                             [True, True] if flags else [None, None])
        self.cfg['rootInstructions'] = []
        self.save_configs()
        self.assertNotIn('kernel', json.loads(self.preview('--explain', 'guide').stdout)['topics'][0]['sources'][0])

        with self.subTest(rootInstructions='alias/../AGENTS.md'):
            self.symlink(self.root / 'alias', self.module_root / 'wiki', directory=True)
            if not (self.root / 'alias/../AGENTS.md').samefile(self.module_root / 'AGENTS.md'):
                self.skipTest('filesystem resolves parent steps before symlinks')
            self.cfg['rootInstructions'] = 'alias/../AGENTS.md'
            self.cfg['topics']['guide']['sources'] = [{'path': 'AGENTS.md'}, {'path': 'modules/kb-core/AGENTS.md'}]
            self.save_configs()
            sources = json.loads(self.preview('--explain', 'guide').stdout)['topics'][0]['sources']
            self.assertEqual([s.get('kernel') for s in sources], [None, True])

    def test_explain_kernel_for_mounts_sharing_a_root(self):
        self.write('modules/kb-core/OTHER.md', '`guide`\n')
        self.cfg['mounts'] = {}
        self.inner_cfg['topics']['guide']['sources'] = [{'path': 'AGENTS.md'}, {'path': 'OTHER.md'}]
        for name, kernel in [('one', 'AGENTS.md'), ('two', 'OTHER.md')]:
            config = f'wiki/{name}.json'
            self.cfg['mounts'][name] = {'root': 'modules/kb-core', 'config': config}
            self.write(f'modules/kb-core/{config}', json.dumps(dict(self.inner_cfg, rootInstructions=kernel)))
        self.save_configs()

        for names in [('one/guide', 'two/guide'), ('two/guide', 'one/guide')]:
            with self.subTest(names=names):
                topics = json.loads(self.preview('--explain', *names).stdout)['topics']
                self.assertEqual([topic['name'] for topic in topics], list(names))
                for topic in topics:
                    sources = topic['sources']
                    index = {'one/guide': 0, 'two/guide': 1}[topic['name']]
                    self.assertNotIn('kernel', sources[1 - index])
                    self.assertIs(sources[index]['kernel'], True)

    def test_no_partial_preview_or_log_on_late_failure(self):
        (self.module_root / 'wiki/guide.md').write_bytes(b'\xff')
        for args, error in [(('guide', 'kb/guide'), 'utf-8'), (('guide', 'missing'), 'missing'),
                            ((), 'requires at least one topic'), (('--dedupe',), 'requires at least one topic'),
                            (('--max-bytes', '1'), '--max-bytes requires at least one topic'),
                            (('--explain',), '--explain requires at least one topic')]:
            result = self.preview(*args)
            self.assertEqual((result.returncode, result.stdout), (1, ''))
            self.assertIn(error, result.stderr)

    def test_omitted_source_still_validated(self):
        read = mounts.router.source_lines

        def remove_after_read(*args):
            lines = read(*args)
            (self.root / 'wiki/guide.md').unlink()
            return lines

        with patch.object(mounts.router, 'source_lines', side_effect=remove_after_read):
            code, out, err = self.call_main('--preview', '--json', '--dedupe', 'guide', 'guide')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('guide.md', err)

    def test_only_the_preview_json_prefix_is_special(self):
        flags = ['--preview', '--max-bytes', '--explain']
        for flag in flags:
            self.cfg['topics'][flag] = self.cfg['topics']['guide']
        self.save_configs()
        self.assertEqual(self.cli('--preview').stdout, self.cli('guide').stdout)
        for flag in flags:
            result = self.preview(flag)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['topics'][0]['name'], flag)

    def test_both_literal_topics_keep_normal_output_and_logging(self):
        self.cfg['topics']['--preview'] = self.cfg['topics']['guide']
        self.cfg['topics']['--json'] = self.cfg['topics']['guide']
        self.save_configs()
        for args in [('--preview', '--json'), ('--preview', '--json', 'guide')]:
            with self.subTest(args=args):
                log = self.parent / f'loads-{len(args)}.jsonl'
                result = run_router(mounts.SCRIPT, *args, overrides={
                    'AI_CONTEXT_ROOT': str(self.root), 'AI_CONTEXT_LOG': str(log)})
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                self.assertEqual(result.stdout, self.cli(*(['guide'] * len(args))).stdout)
                rows = log.read_text(encoding='utf-8').splitlines()
                self.assertEqual([json.loads(row)['topic'] for row in rows], list(args))
