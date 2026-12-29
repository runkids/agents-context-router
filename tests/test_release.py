"""Release metadata and copied-router regressions, using only the standard library."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        config = json.loads((ROOT / 'release-please-config.json').read_text(encoding='utf-8'))
        self.entries = config['packages']['.']['extra-files']
        paths = ['package.json', '.release-please-manifest.json',
                 'release-please-config.json', 'scripts/check-version.py']
        for path in paths + [entry['path'] for entry in self.entries]:
            dest = self.root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, dest)

    def check_versions(self):
        return subprocess.run([sys.executable, str(self.root / 'scripts/check-version.py')],
                              capture_output=True, encoding='utf-8')

    def test_versions_match(self):
        result = self.check_versions()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_examples_are_not_discoverable_skills(self):
        public = ROOT / 'skills' / 'agents-context-router'
        self.assertFalse((public / 'evals').exists())
        self.assertEqual(list((ROOT / 'skills').rglob('SKILL.md')), [public / 'SKILL.md'])
        self.assertEqual(list((ROOT / 'evals').rglob('SKILL.md')), [])

    def test_public_skill_requires_explicit_invocation(self):
        public = ROOT / 'skills' / 'agents-context-router'
        frontmatter = (public / 'SKILL.md').read_text(encoding='utf-8').split('---', 2)[1]
        self.assertIn('disable-model-invocation: true', frontmatter.splitlines())
        self.assertNotIn('user-invocable: false', frontmatter.splitlines())
        policy = (public / 'agents/openai.yaml').read_text(encoding='utf-8')
        self.assertRegex(policy, r'(?m)^policy:\n  allow_implicit_invocation: false$')

    @unittest.skipUnless(shutil.which('npm'), 'npm is not installed')
    def test_npm_pack_contains_only_the_public_skill(self):
        result = subprocess.run([shutil.which('npm'), 'pack', '--dry-run', '--ignore-scripts', '--json'],
                                env=dict(os.environ, npm_config_cache=str(self.root / 'npm-cache')),
                                cwd=ROOT, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        files = {item['path'] for item in json.loads(result.stdout)[0]['files']}
        self.assertEqual({f for f in files if f.endswith('/SKILL.md')},
                         {'skills/agents-context-router/SKILL.md'})
        self.assertFalse({f for f in files if f.startswith(('tests/', 'evals/', 'legacy/', '.skillshare/'))})
        for path in ['skills/agents-context-router/scripts/ai-context.py',
                     'skills/agents-context-router/agents/openai.yaml', 'cordis.patch.yml',
                     '.opencode/plugins/agents-context-router.js']:
            self.assertIn(path, files)

    def test_drift_in_each_release_target_fails(self):
        version = json.loads((self.root / 'package.json').read_text(encoding='utf-8'))['version']
        for name in ['.release-please-manifest.json'] + [entry['path'] for entry in self.entries]:
            with self.subTest(path=name):
                path = self.root / name
                original = path.read_text(encoding='utf-8')
                # The schema URL can contain the same version as the plugin.
                pattern = rf"""(['"]){re.escape(version)}\1"""
                changed = re.sub(pattern, r'\g<1>99.98.97\1', original, count=1)
                path.write_text(changed, encoding='utf-8')
                result = self.check_versions()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)
                path.write_text(original, encoding='utf-8')

    def test_missing_update_marker_fails(self):
        for entry in self.entries:
            if entry['type'] != 'generic':
                continue
            with self.subTest(path=entry['path']):
                path = self.root / entry['path']
                original = path.read_text(encoding='utf-8')
                path.write_text(original.replace('x-release-please-version', 'removed-marker'), encoding='utf-8')
                result = self.check_versions()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(entry['path'], result.stderr)
                path.write_text(original, encoding='utf-8')

    def test_copied_router_version_needs_no_config(self):
        version = json.loads((self.root / 'package.json').read_text(encoding='utf-8'))['version']
        env = dict(os.environ, AI_CONTEXT_ROOT=str(self.root),
                   AI_CONTEXT_CONFIG=str(self.root / 'missing.json'))
        for entry in self.entries:
            if not entry['path'].endswith('/ai-context.py'):
                continue
            with self.subTest(path=entry['path']):
                result = subprocess.run([sys.executable, str(self.root / entry['path']), '--version'],
                                        env=env, capture_output=True, encoding='utf-8')
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (0, f'agents-context-router {version}\n', ''))


if __name__ == '__main__':
    unittest.main()
