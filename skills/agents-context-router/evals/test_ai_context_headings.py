"""Heading selection follows Markdown blocks, through the real CLI."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/ai-context.py'
sys.dont_write_bytecode = True
from fixture_helpers import run_router, write_fixture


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
                      '> ## Rollback\n']:
            with self.subTest(block=block):
                self.assert_sections('## Deploy\n\n' + block + '\nThen check the logs.\n')

    def test_underlined_heading_is_text(self):
        self.assert_sections('## Deploy\n\nNotes\n-----\n\nThen check the logs.\n')


if __name__ == '__main__':
    unittest.main()
