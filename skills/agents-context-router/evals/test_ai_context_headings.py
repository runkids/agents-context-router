"""Heading selection follows Markdown blocks, through the real CLI."""
import json
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'
sys.dont_write_bytecode = True
from fixture_helpers import run_router, write_fixture


spec = importlib.util.spec_from_file_location('headings_ai_context', SCRIPT)
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


class HeadingBlockTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.script = self.root / 'scripts/ai-context.py'
        self.script.parent.mkdir()
        shutil.copy2(SCRIPT, self.script)
        write_fixture(self.root, 'AGENTS.md', '`deploy` `rollback`\n')
        write_fixture(self.root, 'wiki/README.md', '# Topics\n')
        write_fixture(self.root, 'wiki/ai-context.json', json.dumps({'topics': {
            name.lower(): {'sources': [{'path': 'wiki/guide.md', 'heading': name}]}
            for name in ('Deploy', 'Rollback')}}))

    def assert_sections(self, deploy, rollback='## Rollback\n\nRestore the last backup.\n'):
        write_fixture(self.root, 'wiki/guide.md', deploy + '\n' + rollback)
        check = run_router(self.script, 'check')
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        for name, body in [('Deploy', deploy), ('Rollback', rollback)]:
            result = run_router(self.script, name.lower())
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            self.assertEqual(result.stdout, f'<!-- wiki/guide.md § {name} -->\n{body.strip()}\n')

    def test_blocks_do_not_leak_into_the_next_section(self):
        for block in ['- ```sh\n  make deploy\n  ```\n',
                      '- ```sh\n  make deploy\n',
                      '1. Build:\n\n   ```sh\n   make deploy\n    ```\n',
                      '``` not a `fence`\n']:
            with self.subTest(block=block):
                self.assert_sections('## Deploy\n\n' + block)

    def test_indented_heading_is_a_boundary(self):
        self.assert_sections('## Deploy\n\nmake deploy\n', '   ## Rollback\n\nRestore.\n')

    def test_hashes_inside_blocks_do_not_end_a_section(self):
        for block in ['<pre>\n# build first\nmake build\n</pre>\n',
                      '<details>\n<summary>More</summary>\n## Rollback\n</details>\n',
                      '- item\n\n  ## Rollback\n',
                      '- Verify the release\nbefore proceeding.\n  ## Internal\n  Keep this step.\n',
                      '> ## Rollback\n']:
            with self.subTest(block=block):
                self.assert_sections('## Deploy\n\n' + block + '\nThen check the logs.\n')

    def test_only_spaces_and_tabs_are_markdown_whitespace(self):
        for space in ['\u00a0', '\u3000']:
            for block in ['##' + space + 'Notes\nAfter.\n',
                          '```text\nExample\n```' + space + '\n## Sample\n``` \t\nRun tests.\n']:
                with self.subTest(block=block):
                    self.assert_sections('## Deploy\n\n' + block)

    def test_a_page_is_scanned_once_for_all_its_sections(self):
        text = ''.join(f'## S{i}\nBody {i}.\n' for i in range(20))
        write_fixture(self.root, 'wiki/many.md', text)
        router.page_headings.cache_clear()
        # The temporary root can be on another drive than the script's own root on Windows.
        with patch.object(router, 'ROOT', str(self.root)), \
                patch.object(router, 'scan_headings', wraps=router.scan_headings) as scanned:
            for i in range(20):
                topic = {'sources': [{'path': 'wiki/many.md', 'heading': f'S{i}'}]}
                match = router.first_match(f'Body {i}.', {'topics': {'guide': topic}}, 'guide')
                self.assertEqual(match, f'wiki/many.md:{2 * i + 2}  S{i}')
        self.assertEqual(scanned.call_count, 1)

    def test_skipping_plain_lines_keeps_block_state(self):
        for lines, expected in [(['- item', 'lazy', '# A'], [(2, 1, 'A')]),
                                (['> quote', 'lazy', '', '# A'], [(3, 1, 'A')]),
                                (['```', 'text', '# A', '```', '# B'], [(4, 1, 'B')]),
                                (['<div>', 'text', '# A', '', '# B'], [(4, 1, 'B')]),
                                (['text', '    # A', '', '    # B'], [])]:
            with self.subTest(lines=lines):
                self.assertEqual(list(router.headings(lines)), expected)

    def test_underlined_heading_is_text(self):
        self.assert_sections('## Deploy\n\nNotes\n-----\n\nThen check the logs.\n')


if __name__ == '__main__':
    unittest.main()
