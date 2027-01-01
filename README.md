# agents-context-router

**English** | [日本語](README.ja.md) | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

**Keep shared rules in `AGENTS.md`. Load the right guide for each task.**

**agents-context-router** is a skill for coding agents. It turns lengthy project instructions into a short task table and on-demand guides called *topics*.

The agent chooses a topic from the table. A local Python script prints the selected files or Markdown sections. When a worker fails, the agent can read just the debugging steps and skip the deployment guide and old incident logs.

[Get started](#get-started) · [Install](#install) · [Try the example](#try-the-example) · [Migrate from 0.x](skills/agents-context-router/references/migration.md)

![For E_CAPTCHA the agent reads AGENTS.md (2,704 B) and debugging (790 B), totaling 3,494 B. Other topics stay closed.](assets/task-context.svg)

A [sample project](evals/fixtures/routed/) collects tide data. When a worker reports `E_CAPTCHA`, [`debugging`](evals/fixtures/routed/wiki/debugging.md) tells the agent to **pause collection for that harbor**.

| Task | Extra topics | Total (B) |
| --- | --- | ---: |
| Check allowed dev ports | None | 2,704 |
| A worker hit `E_CAPTCHA` | `debugging` | 3,494 |
| Diagnose failures and plan a rollback | `debugging` + `build-deploy` | 4,048 |

These totals add the shared file and the selected topic sizes reported by `check`. Actual token use depends on the client and what else it reads.

## Get started

Use this when your agent loads runbooks, reference tables or project history on unrelated tasks. If every line of your short instruction file applies to every task, keep it as it is.

[Install the skill](#install) and invoke it manually. In Codex, type `$` and select **agents-context-router**. With the Claude Code plugin, use `/agents-context-router:agents-context-router`. Then add your request.

> Use agents-context-router to review our AGENTS.md and CLAUDE.md. Keep shared rules and hard limits visible. Move task-specific instructions into topics if that reduces what we read. Show me the before and after for three real tasks.

The skill checks what each client loads, flags conflicting rules, preserves Claude-specific instructions and keeps history in its original language. It adds a local router and [maintenance guide](skills/agents-context-router/assets/wiki-ai-context.md) so the project keeps working after you remove the skill.

**Already using a copied router?** Read the [migration guide](skills/agents-context-router/references/migration.md) before replacing it. Each invocation handles one project root.

## Install

### Claude Code plugin

Run both commands in a Claude Code session.

```text
/plugin marketplace add runkids/agents-context-router
/plugin install agents-context-router@agents-context-router
```

### Codex plugin

Add the marketplace and launch Codex. In `/plugins`, install **agents-context-router**.

```bash
codex plugin marketplace add runkids/agents-context-router
codex
```

Start the skill from the `$` menu. Routine tasks still follow the project’s `AGENTS.md` table without starting this setup workflow. Other clients may handle manual invocation differently.

<details>
<summary>More installation options</summary>

### Antigravity

Run the Antigravity CLI installer.

```bash
agy plugin install https://github.com/runkids/agents-context-router
```

The root `plugin.json` exposes the same skills. Reinstall with the same command to update.

### Skillshare

Already use [Skillshare](https://github.com/runkids/skillshare)? Install it as a plain skill and sync it to all your targets.

```bash
skillshare install runkids/agents-context-router --global
skillshare sync
```

Or install the complete native plugin and sync it to Claude Code and Codex alongside your other agent plugins.

```bash
skillshare plugin add runkids/agents-context-router \
  --plugin agents-context-router \
  --target claude --target codex --global
skillshare sync plugins
```

Skillshare keeps complete native plugins in one place and shows each agent's install status. See the [plugin command guide](https://skillshare.runkids.cc/docs/reference/commands/plugin/).

### DeepSeek Harness

DeepSeek Harness (`dsh`) can register the skill directory as a bundle, with no extension code. Add it to the profile you use (`web` here), then restart that profile.

```bash
dsh plugin --profile web add github:runkids/agents-context-router
```

`dsh --profile web --dump-config` shows an `agents-context-router` layer once the bundle is registered. This was checked on the pre-release `@deepseek-ai/dsh` 0.2.2-rc.5, whose bundle format may still change. Skill discovery in a live session remains unverified.

### Pi

Pi loads the skill directly from `package.json` without an extension or startup hook.

```bash
pi install npm:agents-context-router
```

This follows published releases, while the next command follows the default branch. Keep only one installed. To switch from Git, run the npm command above first. Once it succeeds, run `pi remove git:github.com/runkids/agents-context-router`.

```bash
pi install git:github.com/runkids/agents-context-router
```

To pin a published release, append `@vX.Y.Z` to the Git source, replacing `vX.Y.Z` with an existing tag. Pinned tags stay pinned during updates.

### Oh My Pi

Oh My Pi reads the catalog in `.omp-plugin/marketplace.json` and loads the same `skills/` directory.

```bash
omp plugin marketplace add runkids/agents-context-router
omp plugin install agents-context-router@agents-context-router
```

To update, refresh the marketplace first, then upgrade the plugin and restart `omp`.

```bash
omp plugin marketplace update agents-context-router
omp plugin upgrade agents-context-router@agents-context-router
```

### Hermes, Kimi Code and Muse

Each client uses its own manifest from this repository.

```bash
# Hermes Agent
hermes plugins install runkids/agents-context-router --enable

# Muse
git clone https://github.com/runkids/agents-context-router.git
muse plugins install ./agents-context-router
muse plugins approve agents-context-router
```

```text
# Kimi Code
/plugins install https://github.com/runkids/agents-context-router
```

A Cursor manifest (`.cursor-plugin/plugin.json`) is also in the repository, but installing it in Cursor has not been verified.

### OpenCode

Add the plugin to `opencode.json` (global or in the project) and restart OpenCode.

```json
{
  "plugin": ["agents-context-router@git+https://github.com/runkids/agents-context-router.git"]
}
```

OpenCode 2.x also accepts the key `plugins`. The plugin only registers the skill with OpenCode's native `skill` tool. To load a checkout, list the absolute path of the repository folder instead.

### Other skill-compatible agents

Install it as a skill with [Vercel's Skills CLI](https://github.com/vercel-labs/skills).

```bash
npx skills add runkids/agents-context-router
```

</details>

<details>
<summary>Updating installed copies</summary>

The package, native plugins, skill and bundled router share one version. Published versions have Git tags and [release notes](https://github.com/runkids/agents-context-router/releases). Read the [release guide](docs/releasing.md) for contribution and release policy.

Copied routers retain their source version. Run `python3 scripts/ai-context.py --version` to identify it. Updating the skill leaves existing copies intact. `--help` lists the commands and options.

The marketplace catalog, the installed plugin and a router already copied into a project are updated separately. Use the commands for your client to update the plugin.

```bash
# Claude Code (restart the session afterwards)
claude plugin marketplace update agents-context-router
claude plugin update agents-context-router@agents-context-router

# Codex
codex plugin marketplace upgrade agents-context-router
codex plugin list
```

If `codex plugin list` still shows an older version, run `codex plugin add agents-context-router@agents-context-router` again. These commands were run on Claude Code 2.1.358 and Codex CLI 0.180.0 with the plugin already current. An update from an older version remains unverified.

</details>

## Try the example

From a checkout of **this repository**, run the bundled example with Python 3.8+ and the standard library. On Windows, use `py -3` or `python` in place of `python3`.

```sh
cd evals/fixtures/routed
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

In your own project, run the same commands from its root after setup. From `wiki/`, use `python3 ../scripts/ai-context.py list`.

| What you know | What to run |
| --- | --- |
| The task matches a row in `AGENTS.md` | Load that topic directly, e.g. `python3 scripts/ai-context.py debugging` |
| You need a list of tasks | `list` shows topic names and descriptions |
| You have an error code or symbol | `--find E_CAPTCHA` shows where it occurs in routed text |
| You changed the docs | Run `check` and read the affected topics |

`--find` searches for exact, case-sensitive text. It returns the first match per topic in catalog order, such as `debugging  wiki/debugging.md:16  Failure codes`. Load the topic separately. A miss returns no output and status 0. Read failures return status 1 with no partial matches.

### Verify and pack task context

For a single model call, run the router locally **before** sending the task. Pass the shared rules, the task and stdout to the model once. This opt-in command loads the recommended topics directly. Empty stdout means no recommendation. Check the shared rules or select topics explicitly if the task needs more context.

```sh
python3 scripts/ai-context.py --pack --suggest "worker failure rollback" --budget 8000
```

To review recommendations before loading, use separate commands.

```sh
python3 scripts/ai-context.py --suggest "worker failure rollback"
python3 scripts/ai-context.py --pack debugging build-deploy --budget 8000
python3 scripts/ai-context.py --diff HEAD
```

`--suggest` ranks up to three topics using BM25 on routed text, with boosts for headings, descriptions, topic names and optional `aliases`. It shows matching terms and the estimated cost. Choose the topics yourself. The [example config](evals/fixtures/routed/wiki/ai-context.json) uses Chinese aliases for English guides.

`--pack` reuses repeated and nested sections where source order permits. Its optional budget counts every UTF-8 output byte, including the final newline. Statistics go to stderr. If the context will not fit, the command fails with empty stdout.

Add `"required": ["make rollback ENV=prod"]` to a topic beside `sources`. Both `check` and `--pack` verify that each literal snippet occurs in that topic. Review `--diff HEAD` for other changes. It flags lost baseline requirements and multi-word inline code. Diagnostics distinguish text outside a selected range, matches in other configured documents and possible edits or deletions. An example elsewhere can match without proving a move. Differences are informational. See the [manual](skills/agents-context-router/assets/wiki-ai-context.md) for limitations and the [benchmark](evals/benchmark.md) for reproducible measurements.

### Audit coverage and explain a choice

```sh
python3 scripts/ai-context.py audit
python3 scripts/ai-context.py --find E_TIMEOUT --explain
python3 scripts/ai-context.py --pack --suggest "worker failure rollback" --budget 8000 --explain
```

`audit` runs the same checks as `check`. It also lists topics containing only headings, sources that repeat the kernel, uncovered headings, paths matched by each exception, remaining bytes, ambiguous descriptions and maintenance hints. Intentional omissions and overdue reviews are advisory. The [manual](skills/agents-context-router/assets/wiki-ai-context.md) describes optional frontmatter fields. It flags sibling overrides of routed `AGENTS.md` files and potential reference link changes when sections are joined.

Append `--explain` to see all literal hits and standalone costs for `--find`, matching fields for `--suggest`, or the final source ranges, byte costs and reuse decisions for `--pack`. Explanations go to stderr and leave stdout unchanged. Recommendations normalize Unicode to NFC and boost exact identifier spelling. Literal search still compares the original text.

## What changes in your project

**Already have a `docs/` folder?** Keep your guides there. New guides go in `wiki/` by default. To reuse just the rollback steps, add `{"path": "docs/deploy.md", "heading": "Rollback"}` to a topic’s `sources`. The router reads that section directly.

Set `wikiDir` to `docs` only to check that whole directory for unrouted pages. This selects `docs/README.md` and `docs/history/` by default. To keep an existing index or archive elsewhere, set `routerFile` or `historyDir`. The config stays at `wiki/ai-context.json` by default. See the [OKF example](skills/agents-context-router/references/okf.md).

| File | What belongs there |
| --- | --- |
| `AGENTS.md` | Rules for every task and one table explaining when to load each topic |
| [`wiki/ai-context.json`](evals/fixtures/routed/wiki/ai-context.json) | Each topic’s source files or exact Markdown headings |
| `wiki/<topic>.md` | Procedures, examples and task-specific lessons |
| `wiki/README.md` | Navigation and an index of dated records in `wiki/history/` |
| `scripts/ai-context.py` | The local script that prints topics and checks the configuration |

### Keep the right instructions within reach

`check` flags empty topics, missing files, ambiguous or missing headings, invalid or unlisted names, orphaned pages and unindexed history. Default limits are **8 KiB for the shared file** and **16 KiB per topic**. Check Markdown links separately.

**Compare the output before and after moving sections.** For example, adding `## Recovery` beside `## Deploy` can move rollback steps outside a topic that selects only `Deploy`. Both headings still exist, so `check` can pass. Select both sections or nest recovery under deployment, then read the result.

## Contributing

**Every new feature must justify the complexity it adds to the core workflow.** See [CONTRIBUTING.md](CONTRIBUTING.md) for examples, bug reports and how to propose a change.

Maintainers can load the project review and release skills through Skillshare.

```sh
skillshare install -p
skillshare sync -p
```

The project config syncs `.skillshare/skills/` to `universal` and `claude`.
Use `agents-context-router-code-review` before committing or pushing, and
`agents-context-router-release` for releases. See the [review guide](docs/review.md)
and [release guide](docs/releasing.md). These maintainer skills are not part of
the public router skill bundle.

## License

MIT

---

If this helps keep your agent's context focused, give the repo a ⭐ so more developers can find it.
