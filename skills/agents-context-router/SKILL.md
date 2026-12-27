---
name: agents-context-router
metadata:
  version: "0.8.0" # x-release-please-version
description: Split a bloated AGENTS.md / CLAUDE.md / README into a small always-loaded kernel plus task-routed wiki topics, loaded on demand by a zero-dependency script (`scripts/ai-context.py list|--find|topic|check`) with byte budgets, so agents stop burning their context window on docs unrelated to the task. Use this skill whenever the user says AGENTS.md or CLAUDE.md is too long, too big or loads too much context; asks to split, slim, reorganize, route or "wiki-fy" repo docs or agent instructions; wants a docs router, progressive disclosure or context budget for coding agents; mentions milestone logs piling up in the README; wants to attach an already-present project-contained router tree as namespaced topics; or wants multiple agents (Claude Code, Codex, Cursor, Gemini) to share one instruction file, even if they never say "router".
---

# Agents context router

Coding agents load the root instruction file (AGENTS.md, CLAUDE.md) on every task. As a project ages it collects milestone logs, tool catalogs, runbooks and one-off lessons, until every task pays tens of KB of context for text it does not need. The fix is a **kernel + router** layout:

```
AGENTS.md                 kernel: rules every task needs + how to load more (≤ 8 KB)
wiki/ai-context.json      local topic → sources; optional mounts of existing contained routers
scripts/ai-context.py     list | --find <text> | <topic> | check  (bundled with this skill)
wiki/README.md            human router table (mirrors the JSON)
wiki/ai-context.md        in-repo maintenance manual (works without this skill)
wiki/ai-context-mounts.md its mount contract, as a separate topic
wiki/<topic pages>.md     how-to / reference, one per task seam
wiki/history/*.md         milestone logs, verbatim, never loaded by default
README.md                 humans: what it is, quickstart, doc map
```

An agent reads the kernel, picks the one topic that matches its task, and runs `python3 scripts/ai-context.py <topic>` to print only those sections, each marked `<!-- path § heading -->`, so it knows where to edit.

When only an error code or symbol is known, run `python3 scripts/ai-context.py --find E_CAPTCHA`. This case-sensitive literal search reports the first matching location per topic in routed sections, including mounts. Load the relevant topic separately.

The layout also **maintains itself** once this skill is gone, because every piece lives in the repo:
- The kernel's "Keep the docs true" rule makes every agent, on every task, fix a stale doc in the same change that makes it stale.
- `wiki/ai-context.md` is the procedure.
- `check` fails on orphans and budget overruns.
- CI runs `check` for structural drift; targeted review verifies affected claims against their evidence.

Leaving out any one of these four is how routed docs decay back into a pile.

## Workflow

### 1. Measure

List every file an agent loads automatically: root and nested `AGENTS.md`/`CLAUDE.md`, and anything they `@import`. Also list the files agents are told to read "first". Record their byte sizes (`wc -c`). These numbers go in your final report as before and after.

Keep a backup of each original outside the repo (or rely on git), because step 3 moves text and you will diff against it.

### 2. Classify every section

Read the whole file and put each section into exactly one bucket:

| Bucket | Test | Goes to |
|---|---|---|
| **Kernel** | Would a wrong action happen on *any* task if the agent did not know this? Examples: hard limits, safety rules, language rules, where outputs may go, the rule that says when to load a topic. | `AGENTS.md` |
| **Topic** | Needed only when doing one kind of task: build and deploy, debugging, a subsystem, a tool catalog. | `wiki/<topic>.md` |
| **History** | Dated milestone logs, acceptance runs, "what we did in M3". | `wiki/history/<milestone>.md` |
| **Human** | Intro, screenshots, setup for people. | `README.md` |

Keep current progress and blockers in the tracker. Promote a lesson to a one-line kernel rule only if missing it could cause a mistake on an unrelated task. Keep the procedure in its topic. If a history section is the only operating manual, route its exact heading from the topic.

### 3. Move, then write

Before moving files, tell active agents which topics will replace the old paths.

1. **Extract live rules before moving logs.** Search each log in every language it uses for instructions and warnings (such as `never|always|must|do not|don't|warning|note:|avoid|forbidden|required`). Copy each rule still in force to the kernel or its task topic and list it in your report.
2. Create `wiki/history/` and move milestone logs there **verbatim**, in their original language. Do not translate or summarise while moving. Verbatim moves are diffable and lose nothing. The one exception is relative links, which break in the new folder and fail `check`: after the move, change only their paths (`docs/m1.md` becomes `../../docs/m1.md`). If the target no longer exists, keep the link text, drop the link, and list it in your report.
3. Design topics around **tasks the agent will be doing**, not around the old file order. Aim for 5–12 topics. Each one gets a kebab-case name and a single "use when…" line. Ask: "an agent is about to do X; which pages must it see?"
4. Move whole runbooks and reference sections into topic pages verbatim, in their original language. Remove duplicates in a separate pass. Make each routed section self-contained under a unique Markdown heading starting with `#`.
5. Rewrite `AGENTS.md` as the kernel. Start from `assets/AGENTS.kernel.md`. It holds:
   - the one-paragraph purpose;
   - the language rules, stated once;
   - the always-apply rules, including **Keep the docs true**, verbatim or adapted;
   - hard limits and where helper scripts and their state belong;
   - the load-context block with a topic table;
   - the verification commands.
6. Slim `README.md` to intro, quickstart and a doc map pointing to `wiki/README.md`.

### 4. Wire the router

1. If the repo already has a router, follow the version and customization checks in “Maintaining it later” before replacing it. Copy `scripts/ai-context.py` from this skill to `<repo>/scripts/ai-context.py`, preserving its source-version marker (`--version` prints it without requiring a config). It resolves the repo root as the script's parent's parent, so a symlink on PATH to that copy also works: a symlink outside a `scripts/` directory with no `wiki/ai-context.json` at its own parent's parent uses its target's parent's parent, unless `AI_CONTEXT_CONFIG` is set. Alternatively, keep one shared script and set `AI_CONTEXT_ROOT` to the repo; no local `scripts/` directory is needed. Set `AI_CONTEXT_CONFIG` only when the config lives outside the default `<root>/wiki/ai-context.json`. For example: `AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json python3 /opt/tools/ai-context.py check`. Use the same environment and script path in the kernel's commands, manual and CI/hooks below.
2. Write the selected config file from `assets/ai-context.json`: `<root>/wiki/ai-context.json` by default, or the file selected by `AI_CONTEXT_CONFIG`. Use `{"path": ...}` for a whole page. Use `{"path": ..., "heading": "Exact Heading Text"}` to pull one section out of a bigger page, such as a single tool group from a catalog. For a source with YAML-style frontmatter, add `"frontmatter": true` so its header comments cannot match body headings. Omitted or false (and without `stripFrontmatter`), headings inside frontmatter still count; whole-page sources retain metadata. The router recognizes delimiters and, for `list`, the `description:` field described below, not other YAML fields or OKF conformance. To keep that metadata out of printed output and budgets, set `"stripFrontmatter": true` on a source or as a top-level config default (a source value wins); default false. If pages list paths as links whose text is the root-relative path, `"compactPathLinks": true` at the top level prints each as one backticked path; `check` still validates the links. A topic may omit `description`; `list` then shows the one-line frontmatter `description:` of its first source page. It reads a plain, single-quoted or JSON-escaped double-quoted value and lists anything else blank. Upgrade every router copy that reads the config first, including an outer router that mounts it.
3. Write `wiki/README.md` from `assets/wiki-README.md`: the topic table for humans, plus a history index. When using an external config, replace default config references in the copied kernel, manual and index with the selected config path, and adapt their script commands to the same environment and script path. Source-of-truth statements and topic-edit steps must identify the active config.
4. Copy `assets/wiki-ai-context.md` to `wiki/ai-context.md` and `assets/wiki-ai-context-mounts.md` to `wiki/ai-context-mounts.md`, and keep the `ai-context` and `ai-context-mounts` topics that point at them. This is the manual any future agent loads to maintain the router, with or without this skill. The default config location is `<root>/wiki/ai-context.json`; `AI_CONTEXT_CONFIG` overrides it independently of the root. Empty or unset overrides use the defaults. Both selections are canonicalized; explicit relative overrides resolve from the invocation cwd, without tilde or shell-variable expansion by the script. Relative paths inside the JSON resolve from the selected ROOT even with an external config. If the repo uses other directories, set `wikiDir`, `historyDir`, `routerFile` or `rootInstructions` in the JSON, and update the paths in `wiki/ai-context.md` to match.
5. **Pick the Python command for this machine and repo.** The assets and examples in this skill write `python3`, which does not exist on a typical Windows install (it is often a Microsoft Store stub that fails). Probe `python3 --version`, then `python --version`, then `py -3 --version`; the first that prints Python 3.8+ is the command. On Windows expect `python` or `py -3`. Write that same command everywhere you copy text from the assets: `AGENTS.md`, `wiki/README.md`, `wiki/ai-context.md`, and the CI/hook entries in 4b. If the repo is used from both Windows and Unix, say so in the kernel's load-context block (for example "Windows: `python` or `py -3`"). Do not add a wrapper script.
6. Run `check` with that command (`python3 scripts/ai-context.py check` below). It fails when:
   - a path or heading is missing, or a heading is ambiguous;
   - `AGENTS.md` is over its budget;
   - a topic is over its budget;
   - a topic is not named in `AGENTS.md`;
   - a relative Markdown link or image destination is missing, is a directory, or escapes the repo (including through symlinks);
   - there is an **orphan**: a wiki page no topic loads, a history file missing from the `wiki/README.md` index, or a nested `AGENTS.md` no topic loads.

   Fix broken links relative to the page that contains them. Reserve a per-topic `maxBytes` override for a reference catalog and document why it needs one.

   Fix the docs, not the caps. When a topic is too big, split it. For human-only pages or scoped instructions already loaded by cwd, use reason-bearing `"unrouted"` exceptions, and remove the template's example entry. Keys accept exact paths and case-sensitive fnmatch globs, with backslashes normalized to `/`. For example, `"projects/*/AGENTS.md": "Loaded by cwd."` also matches deeper paths: `*` crosses `/`, and `**` has no special recursive meaning. Keys match themselves and also act as patterns, regardless of file existence: `wiki/file[1].md` exempts both itself and `wiki/file1.md`. Use `wiki/file[[]1].md` to exempt the literal bracketed filename without also exempting `wiki/file1.md`. Unmatched orphans still fail. For an OKF wiki, top-level `"okfReservedPages": true` exempts its reserved `index.md` and `log.md` pages at any depth; their links are still checked.

   Use `indexed` to check discovery outside the wiki and `skipDirs` only for bulky trees without instructions. See the copied `ai-context` manual for matching rules and optional warnings.

   With `shadowedInstructions` enabled under `warnings`, Claude files pass if any of `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` imports the kernel. Codex does not expand imports, so a separate `AGENTS.override.md` still triggers a warning even if it contains `@AGENTS.md`. A nonblank `unrouted` reason exempts a file. Warnings fail `check` only with `--strict`.

7. **Mount an existing router only if the project needs its topics.** For a router already inside the project, read `wiki/ai-context-mounts.md` and add an entry such as `"mounts": {"kb": {"root": "modules/kb-core"}}` to the outer config. Keep topic definitions and unqualified names in the inner config and tables. Verify discovery and loading with the project script, never a module script:

   ```sh
   python3 scripts/ai-context.py list
   python3 scripts/ai-context.py build-deploy kb/guide
   python3 scripts/ai-context.py check
   python3 scripts/ai-context.py list --json
   python3 scripts/ai-context.py check --json
   ```

For multi-topic loads with repeated sources, opt in with `python3 scripts/ai-context.py --dedupe <topic> <topic>`. It keeps the first exact owner/path/heading source and its marker, without merging overlapping sections or changing single-topic output and independent `check` budgets. All sources still validate before output. See the copied manual for the precise contract.

To estimate a load before requesting it, run `python3 scripts/ai-context.py --preview --json --dedupe <topic> <topic>`. Omit `--dedupe` to measure an ordinary load. The result gives total UTF-8 bytes and each source’s original line range, including omitted sources, without printing bodies or writing `AI_CONTEXT_LOG`. If both `--preview` and `--json` are local topic names, the pair loads them normally.

### 4b. Make drift fail the build

Wire `check` into whatever the repo already runs on every change. Use the one that exists; do not add new tooling:

| Repo has | Add |
|---|---|
| `package.json` | `"docs:check": "python3 scripts/ai-context.py check"`, chained into `test` |
| `Makefile` | a `docs-check` target, made a prerequisite of `test` or `check` |
| `.pre-commit-config.yaml` | a local hook: `entry: python3 scripts/ai-context.py check`, `pass_filenames: false` |
| `.github/workflows/*.yml` | a step `run: python3 scripts/ai-context.py check` in the existing test job |
| none of these | add the command to the kernel's Verification block and say so in the report |

### 5. Point every agent at the kernel

- Keep the rules in `AGENTS.md`. Check each agent's current docs or version. For agents without native support, use a one-line pointer (for Claude Code, `@AGENTS.md` in `CLAUDE.md`). Remove redundant pointers once the agent reads `AGENTS.md` directly.
- Replace duplicated rules in skills, commands and prompts with steps that load the relevant topic. Keep their workflow, report templates and helper scripts.

### 6. Verify and report

- Run `check` and show its output.
- Run `ai-context.py <topic>` for affected topics (sample two or three for a large split) and read the output as an agent would. Can you do the task from this alone? Structural checks cannot establish factual accuracy or coverage. Follow source comments to raw files, code, tests or decisions when context is incomplete or contradictory; inspect only what resolves the gap.
- Keep evidence and status near consequential claims, following the copied manual: distinguish observed results, intended requirements, inferences and unresolved conflicts. Code describes current behavior, not permission to override a hard limit or safety rule. Surface such conflicts to the owner instead of rewriting policy to match implementation.
- Grep for links to old anchors and moved files, and fix them, including relative links inside moved logs (step 3).
- Compare the byte totals between the backup and the new tree. A large drop in total bytes, not just kernel bytes, means content was lost rather than moved. Find out where it went.

Report in the user's language:

```
## Context split
- Always-loaded: <before> B → <after> B (<file list>)
- Topics: <n>; largest <name> <bytes> B; all under budget (check output below)
- Moved verbatim to wiki/history: <n> files (link paths updated: <n>; dead links removed: <list>)
- Content kept: <total before> B → <total after> B (<explain any drop>)
- Adapters updated: <skills/CLAUDE.md/etc>
- Self-maintenance: kernel rule ✓, wiki/ai-context.md ✓, check in <CI/test/pre-commit> ✓
- Follow-ups: <e.g. translate zh pages, split topic X if it grows>
```

## Maintaining it later

Upkeep is the job of the repo's own `wiki/ai-context.md` and the kernel rule, not this skill, so it happens on ordinary tasks too. When this skill is triggered for maintenance (for example "add this runbook", "check is failing" or "we finished M7"), load the `ai-context` topic and follow it:
- **Router version, first:** run `--version` on the repo's router and on this skill's `scripts/ai-context.py`. If the repo's copy is older, or does not know `--version`, tell the user both versions and that the [release notes](https://github.com/runkids/agents-context-router/releases) list what changed. Replace it only if the user agrees. First compare it with the script at its own version's Git tag (such as `v0.6.0`) and show any local changes; if you cannot get that version, say so. Compare the copied manual pages the same way, then run `check`.
- **New knowledge:** put it in the page for its topic. If no topic fits, add a page, map it in the JSON, add it to both tables and run `check`.
- **New milestone:** add `wiki/history/<m>.md` and one row in the history index. Nothing is added to the kernel unless it is a rule for every task.
- **Kernel near its budget:** that is the signal to move something out, not to raise the cap.
- **Orphan failure:** map the page to a topic, index the history file, or list a deliberate exception under `"unrouted"` with a reason (human-only pages or scoped instructions loaded by cwd).
- **Mounted knowledge:** edit the owning root's config/pages/local tables, then run the selected project router's `list`, requested namespaced topic and `check`. Do not copy inner topics into outer discovery tables or use outer budgets/exceptions to hide inner failures. Keep the in-repo mount contract (`wiki/ai-context-mounts.md`) with the copied router.
