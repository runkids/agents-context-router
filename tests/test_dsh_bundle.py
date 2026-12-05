"""The DeepSeek Harness bundle resolves this package's skills/ directory once installed."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

# Evaluates the patch's path expression the way dsh does, with baseUrl inside the install root.
SCRIPT = """
import { pathToFileURL } from 'node:url';
import path from 'node:path';
const [expr, installRoot] = process.argv.slice(1);
const baseUrl = pathToFileURL(path.join(installRoot, 'profile.yml')).href;
console.log(new Function('baseUrl', `return (${expr});`)(baseUrl));
"""


class DshBundleTests(unittest.TestCase):
    def setUp(self):
        self.package = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))
        self.patch = (ROOT / self.package['dsh']['bundle']['patch']).read_text(encoding='utf-8')

    def test_patch_names_this_package(self):
        self.assertIn(f".resolve('{self.package['name']}/package.json'), '..', 'skills')", self.patch)
        self.assertTrue((ROOT / 'skills' / 'agents-context-router' / 'SKILL.md').is_file())

    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_patch_resolves_skills_from_an_install(self):
        # Install this package.json (with any exports it declares) under node_modules, as dsh's pnpm does.
        exprs = re.findall(r'!!js "(.*)"', self.patch)
        self.assertEqual(len(exprs), 1)
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / 'node_modules' / self.package['name']
            installed.mkdir(parents=True)
            shutil.copy(ROOT / 'package.json', installed / 'package.json')
            result = subprocess.run(['node', '--input-type=module', '-e', SCRIPT, exprs[0], tmp],
                                    capture_output=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(Path(result.stdout.strip()).resolve(), (installed / 'skills').resolve())


if __name__ == '__main__':
    unittest.main()
