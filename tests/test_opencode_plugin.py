"""The OpenCode plugin registers the repository's skills on OpenCode 1.x and 2.x."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

# Loads the plugin the way OpenCode does, through package.json, then drives both hosts' entry points.
SCRIPT = """
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const root = process.argv[1];
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
const entry = pkg.exports['.'];
if (path.normalize(pkg.main) !== path.normalize(entry)) throw new Error('package.json main and exports differ');
// Other installers (the dsh bundle) resolve the package's package.json; exports must keep it reachable.
createRequire(path.join(root, 'package.json')).resolve(`${pkg.name}/package.json`);
const plugin = await import(pathToFileURL(path.join(root, entry)));
const added = [];
await plugin.default.setup({ skill: { transform: async (edit) => edit({ add: (skill) => added.push(skill) }) } });
await plugin.default.setup({});
const v1 = {};
const hooks = await plugin.default.server({});
await hooks.config(v1);
await hooks.config(v1);
const v2 = { skills: [] };
await hooks.config(v2);
console.log(JSON.stringify({ id: plugin.default.id, added, v1, v2 }));
"""


@unittest.skipUnless(shutil.which('node'), 'node is not installed')
class OpenCodePluginTests(unittest.TestCase):
    def test_registers_both_skills_on_both_hosts(self):
        result = subprocess.run(['node', '--input-type=module', '-e', SCRIPT, str(ROOT)],
                                capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        out = json.loads(result.stdout)
        self.assertEqual(out['id'], 'agents-context-router')
        # OpenCode 2.x registers each SKILL.md, in filesystem order.
        self.assertCountEqual([skill['id'] for skill in out['added']],
                              ['agents-context-router', 'agents-context-router-okf'])
        for skill in out['added']:
            skill_md = ROOT / 'skills' / skill['id'] / 'SKILL.md'
            text = skill_md.read_text(encoding='utf-8')
            self.assertEqual(skill['name'], skill['id'])
            self.assertEqual(Path(skill['path']), skill_md)
            self.assertTrue(skill['description'])
            self.assertIn(f"description: {skill['description']}\n", text)
            content = skill['content'].replace('\r\n', '\n')  # a Windows checkout may use CRLF
            self.assertTrue(content.lstrip().startswith('# '))
            self.assertTrue(text.endswith(content))
        # OpenCode 1.x: the skills folder is a search path, added once; a 2.x config is left alone.
        self.assertEqual([Path(p) for p in out['v1']['skills']['paths']], [ROOT / 'skills'])
        self.assertEqual(out['v2'], {'skills': []})


if __name__ == '__main__':
    unittest.main()
