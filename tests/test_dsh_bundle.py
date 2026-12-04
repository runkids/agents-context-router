"""The DeepSeek Harness bundle points at files and a package name that exist."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DshBundleTests(unittest.TestCase):
    def test_patch_resolves_this_package(self):
        package = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))
        patch = (ROOT / package['dsh']['bundle']['patch']).read_text(encoding='utf-8')
        # The patch finds skills/ through the installed package, so it must name the package.
        self.assertIn(f".resolve('{package['name']}/package.json'), '..', 'skills')", patch)
        self.assertTrue((ROOT / 'skills' / 'agents-context-router' / 'SKILL.md').is_file())


if __name__ == '__main__':
    unittest.main()
