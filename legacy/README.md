# 0.x router snapshot

This directory preserves the development copy immediately before the single-root rewrite. It includes local fixes on top of `a86d305`, so the version marker alone does not identify the snapshot. The old skill, its tests and fixtures, the five READMEs and the package metadata used by the tests are frozen together. Use a release tag for the exact published files.

The active skill is under the repository's top-level `skills/`. Git archives and npm packages exclude this directory. To inspect the snapshot, use a Git checkout. Do not install this directory as a plugin. For existing projects, see the [migration guide](../skills/agents-context-router/references/migration.md).

From the repository root, run the original router tests with:

```sh
python3 -m unittest discover -s legacy/0.x/skills/agents-context-router/evals -p 'test_*.py'
```
