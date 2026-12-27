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
        names = ['build-deploy', 'kb/guide']
        for args in [names, names + names[:1], ['--dedupe'] + names + names[:1]]:
            with self.subTest(args=args):
                load = run_router(script, *args)
                result = run_router(script, '--preview', '--json', *args)
                self.assertEqual((load.returncode, result.returncode, result.stderr), (0, 0, ''))
                # run_router decodes native stdout newlines as LF.
                size = len(load.stdout.replace('\n', os.linesep).encode())
                topics = [{'name': 'build-deploy', 'sources': [local]},
                          {'name': 'kb/guide', 'sources': [mounted]}]
                if len(args) > 2:
                    last = dict(local, omitted=args[0] == '--dedupe')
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
        self.assertEqual(data['bytes'], len(expected.replace('\n', os.linesep).encode()))
        self.assertEqual(data['topics'], [{'name': 'guide', 'sources': [
            {'path': 'wiki/guide.md', 'heading': '選擇', 'startLine': 6, 'endLine': 9, 'omitted': False}]}])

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
        self.save_configs()
        for args, expected in [
                (['--dedupe', 'guide', 'build'], [None, 'guide']),
                (['build', 'guide'], [None, None]),
                (['both', 'guide', 'build'], [None, None, 'both', 'both']),
                (['--dedupe', 'guide', 'guide'], [None, None]),
                (['kb/guide', 'kb/guide'], [None, 'kb/guide'])]:
            topics = json.loads(self.preview('--explain', *args).stdout)['topics']
            self.assertEqual([s.get('containedIn') for t in topics for s in t['sources']], expected)
        plain = json.loads(self.preview('guide', 'build').stdout)['topics']
        self.assertEqual([(s['startLine'], s['endLine']) for t in plain for s in t['sources']], [(1, 5), (2, 3)])
        self.assertNotIn('containedIn', plain[1]['sources'][0])
        self.assertEqual(self.cli('--dedupe', 'guide', 'build').stdout.count('Compile first.'), 2)
        self.write('wiki/guide.md', '  ')
        topics = json.loads(self.preview('--explain', 'guide', 'guide').stdout)['topics']
        self.assertNotIn('containedIn', topics[1]['sources'][0])

    def test_containment_tracks_physical_files_within_one_owner(self):
        path = self.module_root / 'wiki/guide.md'
        path.unlink()
        os.link(self.root / 'wiki/guide.md', path)
        self.cfg['topics']['alias'] = {'sources': [{'path': 'modules/kb-core/wiki/guide.md'}]}
        self.save_configs()
        topics = json.loads(self.preview('--explain', 'guide', 'alias', 'kb/guide').stdout)['topics']
        self.assertEqual([t['sources'][0].get('containedIn') for t in topics], [None, 'guide', None])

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

    def test_no_partial_preview_or_log_on_late_failure(self):
        (self.module_root / 'wiki/guide.md').write_bytes(b'\xff')
        for args, error in [(('guide', 'kb/guide'), 'utf-8'), (('guide', 'missing'), 'missing'),
                            ((), 'requires at least one topic'), (('--dedupe',), 'requires at least one topic')]:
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
        self.cfg['topics']['--preview'] = self.cfg['topics']['guide']
        self.save_configs()
        self.assertEqual(self.cli('--preview').stdout, self.cli('guide').stdout)
        self.assertEqual(self.preview('--preview').returncode, 0)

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
