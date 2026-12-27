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

    def test_indented_first_line_counts_toward_preview_and_budget(self):
        body = '    # compile\n    make all'
        self.write('wiki/guide.md', ' \n\n' + body + '\n\t\n')
        expected = '<!-- wiki/guide.md -->\n' + body + '\n'
        self.assertEqual(self.cli('guide').stdout, expected)
        data = json.loads(self.preview('guide').stdout)
        self.assertEqual(data['bytes'], len(expected.replace('\n', os.linesep).encode()))
        source = data['topics'][0]['sources'][0]
        self.assertEqual((source['startLine'], source['endLine']), (3, 4))

        size = len(expected.rstrip('\n').encode())
        self.cfg['topics']['guide']['maxBytes'] = size - 1
        self.save_configs()
        self.assertIn(f'guide: {size} B > {size - 1}', self.cli('check').stdout)

    def test_final_padding_is_excluded_from_load_preview_and_budget(self):
        self.write('wiki/guide.md', 'Hello   \n')
        self.cfg['topics']['guide']['maxBytes'] = 28
        self.save_configs()
        result = self.cli('check')
        self.assertEqual(result.returncode, 0, result.stdout)
        expected = '<!-- wiki/guide.md -->\nHello\n'
        self.assertEqual(self.cli('guide').stdout, expected)
        data = json.loads(self.preview('guide').stdout)
        self.assertEqual(data['bytes'], len(expected.replace('\n', os.linesep).encode()))

    def test_whole_file_ranges_after_frontmatter_and_blank_lines(self):
        self.cfg['stripFrontmatter'] = True
        self.save_configs()
        for body, start, end in [('\n# Guide\ntext\n\n', 5, 6), (' \n', None, None)]:
            self.write('wiki/guide.md', '---\ntitle: T\n---\n' + body)
            result = self.preview('guide')
            self.assertEqual(result.returncode, 0, result.stderr)
            source = json.loads(result.stdout)['topics'][0]['sources'][0]
            self.assertEqual((source['startLine'], source['endLine']), (start, end))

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
