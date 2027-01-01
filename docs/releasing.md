---
description: How the repository, plugins, skill and router share one version, which commit types trigger a release, and how to publish one.
---

# Versioning and releases

The repository, native plugins, Pi package, skill and bundled router share one
SemVer version. `package.json` records the source version;
`.release-please-manifest.json` tracks it for Release Please. Releases follow
the policy below.

`release-please-config.json` lists the other version fields under `extra-files`.
Release Please updates them in the same Release PR. Keep the annotated version
lines in the skill, Hermes manifest and both router copies so they update too.
Run `python3 scripts/check-version.py` to detect missing markers or version drift.

The project skill `agents-context-router-release` walks through preparation,
review and publication. Set up this and the review skill with the Skillshare
commands in the README's Contributing section. Maintainer skills are separate
from the public router skill and follow the checked-out repository revision.

## Contributions

Use English Conventional Commit subjects for PR titles and commits:

- `fix:` for corrections, including corrections to skill behavior.
- `feat:` for new behavior in the skill or router, or a new supported agent.
- `docs:` for explanatory or formatting changes that leave behavior unchanged.
- Use `!` or a `BREAKING CHANGE:` footer for incompatible changes.

Merge PRs with squash so Release Please records each change once. Use the PR
title as the squash commit subject and preserve release footers in its body.

Fixes bump the patch; features bump the minor. While below `1.0.0`, breaking
changes bump the minor; from `1.0.0`, they bump the major. Docs, tests and chores
alone do not create a release. Skill instructions are product behavior even
though they are Markdown, so classify their changes by effect.

For an explicit next version, add a `Release-As: X.Y.Z` footer to the final
pending commit. Preserve it in the squash commit message when merging.
Review the proposed version before merging the Release PR.

## Release flow

1. A push to `main` runs the reusable Check workflow, then Release Please opens
   or updates a Release PR with the version changes and changelog.
2. Review the version, changes and checks. With the default `GITHUB_TOKEN`,
   bot-created PRs may not trigger another workflow. Run the Check workflow
   manually against the Release PR branch before merging it.
3. Squash-merge the Release PR when ready. The `main` workflow runs checks before
   Release Please creates its `vX.Y.Z` tag and a GitHub
   **draft** release. Tag creation is explicit so later releases can find it.
4. Review and edit the draft notes into a concise user-facing description,
   including contributor credit where appropriate. Confirm the tag points to
   the approved revision, then publish the draft manually on GitHub. This also
   starts the Publish workflow.

Tags are usable for pinned Git installs as soon as step 3 completes. No workflow
publishes the draft. Once it is published, `publish.yml` pushes that version to
npm. Pi installs from npm or Git, and OpenCode installs from Git.

Repository setup requires **Settings → Actions → General → Workflow permissions →
Allow GitHub Actions to create and approve pull requests**. The workflows declare
their own permissions; no PAT is required. If repository rules require PR checks,
make sure the manually dispatched Check run on the Release PR branch satisfies
those rules before merging.

npm accepts a trusted publisher only for an existing package, so first run
`npm publish` once by hand from a checkout of the latest release tag. Then, just
before publishing the next draft, create the trusted publisher with npm 11.15 or
later and two-factor authentication on:

```sh
npm trust github agents-context-router --file publish.yml --repo runkids/agents-context-router --allow-publish
```

Don't create it earlier: a new trusted publisher expires unless it publishes
within 2 days. To replace an expired one, find its ID with
`npm trust list agents-context-router`, run
`npm trust revoke agents-context-router --id <id>`, and create it again. Then
publish the draft, or rerun the failed Publish run, within 2 days.

## Local checks

```sh
python3 scripts/check-version.py
python3 -m unittest discover -s tests
python3 -m unittest discover -s evals -p 'test_*.py'
python3 evals/fixtures/routed/scripts/ai-context.py check
```

Use `python` or `py -3` instead of `python3` on Windows. CI checks Python 3.8 on
Linux and Python 3.15 on Linux and Windows.

## Installed copies

Run `python3 scripts/ai-context.py --version` in a routed repository to identify
the release its copied script came from. This command does not require a config.
Updating the installed skill does not update existing copied scripts. Compare
local customizations before replacing a copied router; retain the repository's
config and documentation.

## Native package checks

DeepSeek Harness uses the `dsh.bundle` entry in `package.json` and `cordis.patch.yml`,
which points dsh's own filesystem skill provider at the same `skills/` directory. To test
a checkout, run `dsh plugin --profile web add /path/to/agents-context-router` and confirm
`dsh --profile web --dump-config` shows the `agents-context-router` layer.

Pi uses `package.json` and its `pi.skills` entry; no extension or startup hook is
required. To test a checkout, run `pi -e /path/to/agents-context-router` and confirm
`agents-context-router` appears in the available skills.

Oh My Pi uses `.omp-plugin/marketplace.json` and the same `skills/` directory. To test
a checkout, run `omp plugin marketplace add /path/to/agents-context-router`, then
`omp plugin install agents-context-router@agents-context-router`. Confirm
`omp plugin list` shows the plugin at the package version and
`agents-context-router` appears in the available skills.

Antigravity uses the root `plugin.json` and the same `skills/` directory.
Validate a checkout with `agy plugin validate /path/to/agents-context-router --strict`.
After installing, use `agy plugin list --json` to confirm the plugin and skill.

OpenCode uses `package.json` `exports` and `.opencode/plugins/agents-context-router.js`,
which registers the same `skills/` directory. To test a checkout, list its absolute path
under `plugin` in an `opencode.json` and confirm `agents-context-router` appears in the
available skills. `tests/test_opencode_plugin.py` drives the plugin through `node`.

The shared layout is based on the [Agent Skills specification](https://agentskills.io/specification),
[Pi packages](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/packages.md)
and [Antigravity plugins](https://antigravity.google/docs/plugins).
