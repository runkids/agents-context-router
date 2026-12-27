# agents-context-router

**English** | [日本語](README.ja.md) | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

Keep your agent instructions short. Load the project details only when a task needs them.

`agents-context-router` helps coding agents turn an oversized `AGENTS.md` into a small shared kernel and a set of task-specific wiki topics. A lightweight Python script prints only the selected topic; history stays available without loading into every task.

<p align="center">
  <img src="assets/context-router-stars.svg" alt="A friendly star routes a coding task to the right project docs" width="100%">
</p>

## The idea

Keep rules that apply to every task in `AGENTS.md`. Move runbooks and reference material into topic pages, and keep dated notes in history. The agent reads the kernel, chooses a topic, and loads only that topic.

<p align="center">
  <img src="assets/context-router-comic-overload.svg" alt="A three-panel comic: a long instruction file overwhelms an agent, a buried rule is found, and the docs are reorganized" width="100%">
</p>

<p align="center">
  <img src="assets/context-router-comic-routing.svg" alt="A three-panel comic showing a task routed through a small kernel to one matching wiki topic" width="100%">
</p>

## What it does

- Measures always-loaded instruction files before and after the split.
- Sorts content into a small kernel, task topics, history, and human docs.
- Routes each topic to whole files or exact Markdown headings through `wiki/ai-context.json`.
- Bundles `scripts/ai-context.py`, a dependency-free router with `list`, `--find`, topic, and `check` commands.
- Checks byte budgets, missing or ambiguous headings, unlisted topics, orphaned wiki/history files, and broken relative Markdown file links.
- Adds an in-repo maintenance guide so the router can be maintained after the skill is removed.

The default budgets are 8 KiB for the root instructions and 16 KiB per topic. Split an oversized topic instead of raising its limit.

## Install

### Claude Code plugin

In a Claude Code session:

```text
/plugin marketplace add runkids/agents-context-router
/plugin install agents-context-router@agents-context-router
```

### Codex plugin

Add the repository's Codex plugin marketplace, then open `/plugins` and install **agents-context-router**:

```bash
codex plugin marketplace add runkids/agents-context-router
codex
```

By default, Codex shows the model only the names of skills. Type `$`, select **agents-context-router**, then write your request. To let Codex find the skill from its description, run `codex features disable omit_skill_descriptions`.

<details>
<summary>More installation options</summary>

### Antigravity

Install the plugin with the Antigravity CLI:

```bash
agy plugin install https://github.com/runkids/agents-context-router
```

The root `plugin.json` exposes the same skills; no extra setup is needed. Reinstall with the same command to update.

### Skillshare

Already use [Skillshare](https://github.com/runkids/skillshare)? Install it as a plain skill and sync it to all your targets:

```bash
skillshare install runkids/agents-context-router --global
skillshare sync
```

Or install the complete native plugin and sync it to Claude Code and Codex alongside your other agent plugins:

```bash
skillshare plugin add runkids/agents-context-router \
  --plugin agents-context-router \
  --target claude --target codex --global
skillshare sync plugins
```

Skillshare keeps complete native plugins in one place and shows each agent's install status. See the [plugin command guide](https://skillshare.runkids.cc/docs/reference/commands/plugin/).

### DeepSeek Harness

DeepSeek Harness (`dsh`) can register the skill directory as a bundle, with no extension code. Add it to the profile you use (`web` here), then restart that profile:

```bash
dsh plugin --profile web add github:runkids/agents-context-router
```

`dsh --profile web --dump-config` shows an `agents-context-router` layer once the bundle is registered. This was checked on the pre-release `@deepseek-ai/dsh` 0.2.2-rc.5, whose bundle format may still change; a live session listing the skill has not been verified yet.

### Pi

Pi loads the skill directly from `package.json` without an extension or startup hook.

```bash
pi install git:github.com/runkids/agents-context-router
```

To pin a published release, append `@vX.Y.Z` to the Git source, replacing `vX.Y.Z` with an existing tag. Pinned tags stay pinned during updates.

### Oh My Pi

Oh My Pi reads the catalog in `.omp-plugin/marketplace.json` and loads the same `skills/` directory:

```bash
omp plugin marketplace add runkids/agents-context-router
omp plugin install agents-context-router@agents-context-router
```

To update, refresh the marketplace first, then upgrade the plugin and restart `omp`:

```bash
omp plugin marketplace update agents-context-router
omp plugin upgrade agents-context-router@agents-context-router
```

### Hermes, Kimi Code and Muse

Native manifests for more agents live in this repository:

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

Add the plugin to `opencode.json` (global or in the project) and restart OpenCode:

```json
{
  "plugin": ["agents-context-router@git+https://github.com/runkids/agents-context-router.git"]
}
```

OpenCode 2.x also accepts the key `plugins`. The plugin only registers the skill with OpenCode's native `skill` tool; it adds no tools, commands or prompt text. To load a checkout, list the absolute path of the repository folder instead.

### Other skill-compatible agents

Install it as a skill with [Vercel's Skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add runkids/agents-context-router
```

</details>

<details>
<summary>Updating installed copies</summary>

## Versions

The package, native plugins, skill and bundled router share one version. Published versions have Git tags and [release notes](https://github.com/runkids/agents-context-router/releases). Read the [release guide](docs/releasing.md) for contribution and release policy.

Copied routers retain their source version. Run `python3 scripts/ai-context.py --version` to identify it; updating the skill does not replace existing copies. `--help` lists the commands and options.

The marketplace catalog, the installed plugin and a router already copied into a project are updated separately. To update the plugin:

```bash
# Claude Code (restart the session afterwards)
claude plugin marketplace update agents-context-router
claude plugin update agents-context-router@agents-context-router

# Codex
codex plugin marketplace upgrade agents-context-router
codex plugin list
```

If `codex plugin list` still shows an older version, run `codex plugin add agents-context-router@agents-context-router` again. These commands were run on Claude Code 2.1.358 and Codex CLI 0.180.0 with the plugin already current; an update from an older version has not been verified.

</details>

## Use it

In a repository with bloated agent docs, ask your coding agent:

> “Our `AGENTS.md` is too big. Split it into a small kernel and task-specific wiki topics.”

The skill measures the current context, reorganizes the docs, wires the router, and checks the result. It also handles overlapping `CLAUDE.md` rules and preserves milestone logs in their original language.

After the refactor, the generated script works in that repository:

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

If all you have is an error code or symbol, `--find E_CAPTCHA` searches routed lines for that exact text, case included. Each matching topic appears once in catalog order with its first source location and nearest heading, for example `debugging  wiki/debugging.md:16  Failure codes`. Load the topic separately. No hits means empty output and status 0. An unreadable source or mount gives status 1 with no partial results.

`check` validates structure, not factual accuracy or policy compliance. Keep task-specific lessons in topics; only rules needed on every task belong in the kernel. The generated maintenance manual explains evidence/status notes, raw-source fallback and targeted review of changed claims.

<details>
<summary>JSON output for automation</summary>

```bash
python3 scripts/ai-context.py list --json
python3 scripts/ai-context.py check --json
```

`list --json` and `check --json` print one JSON object with `schemaVersion` (currently 1), `version`, `ok`, `topics` and `problems`; `ok` is false when the outer root or any mount has a problem (or, with `--strict`, a warning), and `check` keeps each mount's problems in its own `mounts` entry, not in top-level `problems`. Refuse schema versions you do not know: new fields keep version 1, and a breaking change bumps it. A config that cannot load or validate prints no JSON; the message goes to stderr and the exit status is 1.

- `check` adds `warnings`, `rootInstructions` (`path`, `bytes`, `cap`) and `mounts`. Each topic has `name`, `description`, `bytes`, `cap` and `sources` (`path`, plus `heading` for a section source).
- Each `mounts` entry has `mount`, `root`, `rootInstructions`, `topics`, `problems` and `warnings` for that mounted root. Its `root` is relative to the outer root; a `file` inside it is relative to the mount's root.
- `list` topics have `name` and `description`, plus `mount` and `root` for mounted topics. `notices` holds `mount` and `message` for a mount whose root is missing.
- Each problem has `kind` (`budget`, `source`, `root`, `unlisted`, `orphan`, `link`, `mount` or `config`) and `message`, plus `topic`, `file` or `mount` where they apply; only `link` problems have `line`.
- Each warning has the same shape, with `kind` `age`, `path` or `repeat`.
- `bytes` is `null` when a file or topic cannot be read. A mount that cannot load has `rootInstructions: null`, and `root: null` if its root cannot be resolved.

</details>

<details>
<summary>Checks, configuration and multi-topic loads</summary>

`list` shows available topics. A topic command prints only its mapped sections, marked with their source paths. `check` validates the router and its configured limits. Relative Markdown links and images are always checked in each root’s `rootInstructions` (default `AGENTS.md`), complete routed sources, wiki pages (including history and routing exceptions), and pages matched by optional `indexed` patterns. The exception is an outer root’s instructions file that resolves outside the repo: `check` accepts it but skips its links. Destinations resolve from the containing page and must be files inside the page’s own root. Heading fragments are not validated.

You can also keep one installed script outside the repository, with no local `scripts/` directory:

```bash
AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json \
  python3 /opt/tools/ai-context.py check
```

Use the same environment for `list` and topic commands, and record it in the kernel's load-context commands and verification hooks. Without overrides, the root is the script's parent's parent and the config is `<root>/wiki/ai-context.json`. A symlink outside a `scripts/` directory whose own parent's parent has no `wiki/ai-context.json`, such as `~/.local/bin/ai-context` pointing at `/work/repo/scripts/ai-context.py`, uses the target's parent's parent unless `AI_CONTEXT_CONFIG` is set. Only runs that would otherwise fail on a missing config change; a symlink inside `scripts/` is that repo's copy and keeps its own root. `AI_CONTEXT_ROOT` alone selects that repo's default config; `AI_CONTEXT_CONFIG` alone keeps the script-derived root. Empty or unset overrides use the defaults. `AI_CONTEXT_LOG=<file>` opts in to an append-only local record: one JSON line (`time`, `root`, `topic`, `bytes`) per requested topic, with `bytes` 0 for a topic `--dedupe` dropped. `list`, `--find`, `check`, `--version` and failed runs write nothing; an unwritable file prints one stderr line and the topics still print. The file's directory must already exist and a relative path resolves from the invocation cwd. A failed write can leave a partial line, so readers should skip lines that do not parse.

Both selections are canonicalized. Explicit relative overrides resolve independently from the invocation's current working directory: from `/work`, root `repo` and config `settings/router.json` select `/work/repo` and `/work/settings/router.json`. Relative paths inside the JSON resolve from the selected root, even with an external config. The script does not expand `~` or shell variables; use absolute paths or let your shell expand them.

Deliberate orphan exceptions go under `"unrouted"` as exact paths or fnmatch globs, each with a reason. For example, `"projects/*/AGENTS.md": "Agents load these scoped instructions by cwd."` exempts those files. Matching is case-sensitive, and backslashes in keys normalize to `/`. `*`, `?` and bracket classes follow Python fnmatch semantics: `*` can cross `/`, so that example also matches `projects/team/api/AGENTS.md`; `**` has no special recursive meaning. Keys match themselves and also act as patterns, regardless of file existence: `wiki/file[1].md` exempts both itself and `wiki/file1.md`. Use `wiki/file[[]1].md` to exempt the literal bracketed filename without also exempting `wiki/file1.md`. Unmatched orphans still fail `check`.

In an OKF wiki, set `"okfReservedPages": true` at the top level of the config so `check` stops reporting the reserved `index.md` and `log.md` pages (exact names, at any depth under the wiki) as orphans. Links inside them are still checked. Default false.

To get warnings that `check` does not fail on, add a `"warnings"` object at the top level of a root's config: `"warnings": {"sourceMaxAgeDays": 90, "backtickedPaths": true, "repeatedLines": true}`. Each key is off when absent. `sourceMaxAgeDays` warns about a routed source file not modified for more than that many days; a clone or CI checkout resets modification times, so this is most useful in a long-lived working copy. `backtickedPaths` warns about a backticked path in the kernel or a routed section, such as `` `docs/run.md` ``, that, resolved from the root, points inside it at nothing; a span counts as a path only if it has no whitespace, glob, `<`, `#`, `:` or `$`, is not absolute or `~`-led, and ends in `.md` or `/` or has a `/` and an extension; one ending in `/` must be a directory. `repeatedLines` warns about a line of 30 or more characters that appears in two or more files among the kernel and the routed sources, ignoring case, spacing and list markers; repeats are keyed by physical file, so one file routed into two topics, whole or by heading, or reached through a symlink or hard link, is not a repeat, and neither is a kernel routed as a source. Frontmatter lines are compared too unless `stripFrontmatter` drops them. `#` headings, lines starting with `|`, lines made only of `=`, `-`, `*`, `_` and spaces (Setext underlines and thematic breaks) and fenced code are skipped, so the text of a repeated Setext heading or a pipe-less table row can still be reported. `check` prints them as `WARN` lines after that root's `FAIL` lines and still exits 0, ending with a summary such as `ok, 2 warning(s)` or `1 problem(s), 2 warning(s)`; `check --strict` exits 1 when any warning exists, and its summary without problems is just `2 warning(s)`. With mounts, the final line adds the warning total, as in `1 root(s) failed, 2 warning(s)`. Each mount uses its own config's `warnings`.

Four more warnings take `true`. `shadowedInstructions` reports a `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md` or `AGENTS.override.md` next to the root instructions that agents may read instead of them; importing the root instructions from a Claude file, as in `@AGENTS.md`, or an `"unrouted"` entry with a reason, clears it. Codex does not expand imports, so an `AGENTS.override.md` that imports them is still reported. `importedFiles` lists each file inside the root that the root instructions import with `@file`, with its size, because the byte budget counts only the file itself. `unknownKeys` names config keys the router ignores, such as `budgets.defaultTopicMaxByte`, and suggests a similar known key. `routerTopics` reports topics whose backticked name is missing from the router file (`wiki/README.md` by default).

Keep `check` out of bulky trees that hold no instructions, such as generated output or evidence dumps, with `"skipDirs": ["projects/*/artifacts"]` (default `[]`). Entries are exact repo-relative directory paths or case-sensitive fnmatch globs, matched like `"unrouted"` keys (`*` crosses `/`). `check` does not walk into a matching directory, so its pages are not checked for orphans, indexed naming or links unless explicitly routed or selected as root instructions or the router index. The owner's wiki is always walked except for mounted trees, which receive their own checks.

Opt in to discoverability checks outside the wiki with `"indexed": ["projects/*/*-runbook.md"]` (default `[]`). Matching `.md` pages must be topic sources or have their full repo-relative paths named in root instructions, the router index, or rendered topic text. A matching exact path or case-sensitive `"unrouted"` glob also exempts an indexed page when at least one matching reason is a nonblank string. Blank or non-string reasons still exempt orphans, but do not satisfy indexed checks. Indexing includes hidden, dependency, and build directories, excludes `.git`, and does not follow directory symlinks. Indexed patterns use Python fnmatch semantics: `*` crosses `/`; matching is case-sensitive on POSIX and follows platform normalization on Windows. Indexed references do not bypass the existing wiki, history, or nested-instructions checks.

### Combining topics without repeating exact sources

Use `python3 scripts/ai-context.py --dedupe planning operations` to opt in when
loading multiple topics. The first occurrence of each exact source is printed
with its normal marker; later occurrences from other topics are omitted. Source
identity includes its owner root, exact configured path, heading selector, and other source options.
Different path spellings, files with identical text, whole-file/heading overlap,
and different headings are not merged. Repetition inside the first topic is
preserved. Ordinary calls and single-topic output are unchanged; `check` still
measures every topic independently. An existing local topic literally named
`--dedupe` takes precedence over the option.

All requested sources must succeed before anything is printed, including
omitted duplicates.

To see what a request would load, put `--preview --json` before the topic arguments.

```sh
python3 scripts/ai-context.py --preview --json --dedupe planning operations
```

`bytes` counts the entire UTF-8 output, including mounted paths, separators and
the final newline. Omit `--dedupe` to count repeated sources too. `topics`
preserves request order and repeats. Each topic has a `name` and `sources` with
the displayed `path`, optional `heading`, original `startLine` and `endLine`
(one-based, inclusive, both null for an empty body), and `omitted` for dedupe.
Preview returns no bodies, never writes `AI_CONTEXT_LOG` and prints no JSON
if a requested source fails.
If both `--preview` and `--json` are local topic names, the pair loads them normally.

</details>

<details>
<summary>Mount an existing router</summary>

## Existing router trees

To consume an independent router already present inside the project, add this field to the selected outer config:

```json
"mounts": {
  "kb": { "root": "modules/kb-core" }
}
```

The default inner config is `wiki/ai-context.json`; optional `"config": "context/router.json"` selects another file inside that root. Use the project's selected script and environment:

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py build-deploy kb/guide
python3 scripts/ai-context.py check
```

`list` appends `kb/guide` with `[modules/kb-core]`; rendered comments identify its outer-relative source path. The module keeps its own unqualified `guide`, config, instructions and index. Outer tables list only local topics; discover mounts with `list`. `check` uses each root's own discovery, byte caps, orphan/history/indexed/link rules and exceptions. Native rendered topic bytes include native source markers, so longer mounted display prefixes do not inflate a module's cap; kernel text remains unstripped. Split oversized topics rather than raising caps.

Mount names are single segments without slash, backslash, whitespace, controls, `.` or `..`; `kb/` is reserved against local topic collisions even when unavailable. Local `kb` and inner `ops/guide` remain valid. Roots must be strict physical descendants after resolving symlinks. Config, instructions, sources, relative links and scans stay inside their own root; contained absolute paths and aliases work. Relative roots use the selected outer root, while config/docs use the inner root, regardless of cwd or config location. No tilde/variable expansion occurs. Inner `mounts` must be absent or empty. This reads existing data without acquisition or module-script execution.

Outer automatic orphan/indexed/wiki-link inventories exclude mounted physical trees and aliases, even below the outer wiki or with invalid inner config. Explicit outer sources and the outer router file remain checked. A missing contained root is one path-bearing `NOTICE` from `list` with status 0 if no other errors; `check` and a selected mounted topic fail. Invalid declarations/configs, outside roots and nested mounts are errors; list/check continue healthy entries. Topic calls load only requested mounted configs and print nothing unless every requested name and body succeeds. Check ends with one `ok` or failed-root count.

Absent or empty mounts preserve single-root behavior. For mounts, install the [mount manual](skills/agents-context-router/assets/wiki-ai-context-mounts.md) as the local `ai-context-mounts` topic. Older copied scripts need a deliberate update after comparing local customizations; updating the installed skill alone does not replace them. Retain project config/docs, and use `--version` to identify the selected copy.

</details>

## Repository layout

```text
AGENTS.md                 Always-loaded rules and topic index
wiki/ai-context.json      Topic-to-document map
scripts/ai-context.py     Print topics and check the docs
wiki/<topic>.md           Task-specific guides and runbooks
wiki/history/*.md         Dated records, kept out of default context
wiki/README.md            Human-readable topic and history index
```

The bundled script uses only the Python standard library (Python 3.8+). Examples use `python3`; on Windows use `python` or `py -3` instead. The skill tells the agent to pick the right command when it installs the router. Exact-heading references fail if a heading is missing or duplicated, so a renamed section cannot silently route the wrong instructions.

<details>
<summary>Frontmatter and compact links</summary>

Set `"frontmatter": true` on a heading-selected source to ignore closed opening frontmatter (`---` through `---` or `...`), without validating YAML. Omitted or false (and without `stripFrontmatter`), headings inside frontmatter still count. Whole-page sources keep the frontmatter; without a closing delimiter, the opening `---` is ordinary Markdown. The maintenance manual documents the exact boundary rules. This is not an OKF validator or metadata renderer.

To keep page metadata out of printed context and byte budgets, set `"stripFrontmatter": true` on a source, or once at the top level of the config as the default for every source (a source value wins). A closed opening envelope is then dropped from whole-page output, and heading sources skip it as `"frontmatter": true` does. Omitted/false changes nothing; an unclosed envelope stays in place. `check` budgets the stripped output.

If topic pages list paths as links whose text is the path from the root, such as `[docs/run.md](../docs/run.md)`, set `"compactPathLinks": true` at the top level of the config to print each one once, as `` `docs/run.md` ``. Only plain relative paths the parser reads as links change; other links, code and the pages themselves stay as they are. `check` still validates every link and budgets the compact output. Default false. For mounted topics, the printed compact paths are relative to the outer root, while each mount's budget counts its own native paths.

A topic may leave out `description`; `list` then shows the one-line frontmatter `description:` of its first source page. It reads a plain, single-quoted or JSON-escaped double-quoted value and lists anything else blank. Upgrade every router copy that reads the config first, including an outer router that mounts it.

</details>

## Contributing

Issues and pull requests are welcome. The skill workflow and eval prompts are in [`skills/agents-context-router/`](skills/agents-context-router/).

Maintainers can load the project review and release skills through Skillshare:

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
