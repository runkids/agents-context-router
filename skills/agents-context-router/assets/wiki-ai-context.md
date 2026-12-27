# AI Context Router

Run `python3 scripts/ai-context.py ai-context` for this standalone manual. `--version` identifies the copied router without a config. Skill updates leave it untouched. Compare local changes before replacing the script and keep the config and docs.

## Layers

1. **Kernel:** root `AGENTS.md` gives every agent universal rules and topic triggers.
2. **Scoped instructions:** route nested `AGENTS.md` files or give an `"unrouted"` reason when agents load them by cwd.
3. **Topics:** `wiki/ai-context.json` (or `AI_CONTEXT_CONFIG`) maps local topics to files or exact headings. `scripts/ai-context.py <topic>` prints those sections.
4. **History:** index original-language milestone logs (`wiki/history/<milestone>.md`) in `wiki/README.md`. They never load by default.

`AGENTS.md` and `wiki/README.md` mirror local topics. Use `list` for the combined catalog. Mounted roots keep their own config, instructions and index.

`python3 scripts/ai-context.py --find <text>` searches routed lines literally, matching case. It shows each topic's first hit in catalog order with outer-relative path, original line and nearest heading if any. Load topics separately. A miss prints nothing (status 0). An unreadable source or mount prints only an error on stderr (status 1). A local topic named `--find` takes precedence.

## Shared installation (optional)

By default, copy the script to `scripts/ai-context.py`: the root is its parent's parent, and the config is `<root>/wiki/ai-context.json`. A symlink to that copy outside a `scripts/` directory, e.g. on PATH, uses the target's parent's parent when its own has no `wiki/ai-context.json` and `AI_CONTEXT_CONFIG` is unset. A shared script needs no local `scripts/` directory:

```sh
AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json \
  python3 /opt/tools/ai-context.py check
```

Use the same environment and script path for `list`, topic commands and CI/hooks; update commands in the kernel, this manual and the wiki index accordingly. When using an external config, replace their default config references with the selected path, including source-of-truth statements and topic-edit steps. `AI_CONTEXT_ROOT` alone uses that root's default config. `AI_CONTEXT_CONFIG` alone keeps the script-derived root. Empty or unset overrides use the defaults. Both selections are canonicalized; relative overrides resolve independently from invocation cwd, without tilde or shell-variable expansion. Relative paths inside the config resolve from the selected root, even with an external config.

## Topic load log

Set `AI_CONTEXT_LOG=<file>` to append one JSON line per requested topic. The directory must exist. Relative paths start at the invocation cwd.

Set `AI_CONTEXT_LOG_GROUP=1` as well to add `"group":[position,count]`. In an intact log with one writer, read consecutive rows from position 1 through the topic count, including repeats. A single call for `one two` gives `[1,2]` then `[2,2]`. Two separate calls each give `[1,1]`. Timestamps alone cannot establish call boundaries in older rows.

After an interrupted write, stop all writers and keep a copy of the log. If the last line is incomplete and lacks a newline, append a newline before resuming. Otherwise the fragment can swallow the next record. Skip unreadable lines when reviewing the log.

Save this as `summary.py` and run `python3 summary.py /path/to/loads.jsonl`. It reads only that file and prints one JSON line per root and topic, with the latest UTC request in `last`. Every request counts, even when `--dedupe` leaves zero bytes. Totals include UTF-8 body bytes and exclude separators and the final output newline.

```python
import json
import sys

totals = {}
with open(sys.argv[1], 'rb') as log:
    for line in log:
        try:
            row = json.loads(line)
            root, topic, stamp, size = (row[k] for k in ('root', 'topic', 'time', 'bytes'))
        except (ValueError, KeyError, TypeError):
            continue
        if not all(isinstance(s, str) for s in (root, topic, stamp)):
            continue
        if type(size) is not int or size < 0:
            continue
        key = (root, topic)
        count, total, last = totals.get(key, (0, 0, stamp))
        totals[key] = count + 1, total + size, max(last, stamp)

for (root, topic), (count, total, last) in totals.items():
    print(json.dumps(dict(root=root, topic=topic, requests=count, bytes=total, last=last)))
```

## Mounted roots (optional)

The `"mounts"` config field adds an existing router tree inside this project, selected as `kb/guide`. Edit a mounted topic in its own root. Before adding or changing a mount, or fixing a mount failure, load the `ai-context-mounts` topic.

## When docs must change

Update docs **in the same change** that makes them stale:

| You did this | Update this |
|---|---|
| Changed behaviour a topic describes | That topic's page |
| Found a descriptive claim that contradicts code/tests | Verify and fix the stale description; report the evidence |
| Code conflicts with a hard limit, safety rule or intended requirement | Surface the conflict to the owner; do not weaken the rule to match code |
| Learned a lesson the hard way | Keep it in its topic; promote a one-line kernel rule only if every task needs it |
| Finished a milestone | Add `wiki/history/<milestone>.md` and one index row in `wiki/README.md` |
| Added a new kind of recurring task | Add a new topic: page, JSON entry, and both tables |
| Added a nested `AGENTS.md` | Map it in some topic, or record a reason-bearing exception if loaded by cwd |

Leave volatile state (progress counts, this week's owners, today's blocker) in the tracker, not the docs.

## Evidence and review

For consequential claims (safety, compatibility, limits or verification), keep a nearby source path/heading, test or decision reference, its revision/date when relevant, and status: observed, intended, inferred or unresolved. Distinguish a recorded test result from a current guarantee. Reuse existing evidence; no new metadata system is needed.

When a topic is incomplete, stale or contradictory, follow its source comments and inspect the relevant raw file, code, tests or decision. Load only what resolves the gap. Record unresolved conflicts rather than silently treating implementation as policy.

After a change, render the affected topics and review their claims against those sources. Check moved material for lost hard limits and missing task triggers. Review unchanged pages only when a changed claim depends on them; this is not a whole-wiki audit.

## Adding or changing a topic

1. Put the content in `wiki/<page>.md`. A topic should be a recognizable kind of work, not a single ticket or file.
2. Map it in the active config. Reference exact headings for large pages.
3. Add a row to this root's local topic tables in `AGENTS.md` and `wiki/README.md`; mounted topics belong to their owner's tables.
4. Run `python3 scripts/ai-context.py check`, then render the topic and read it as an agent would.

For a heading source, `"frontmatter": true` skips a closed leading envelope; default/false scans the whole page. First line must be `---` (optional BOM); closure is column-zero `---` or `...`. Trailing spaces/tabs are allowed. No YAML validation occurs. No closer means no envelope. Whole-file output keeps the envelope unless `stripFrontmatter` (source, or top-level default; source wins) is true: it drops a closed leading envelope from output and budgets and makes headings frontmatter-aware. Sections add no metadata. Detection reads delimiters only: a page starting `---`, `Intro`, `---` (a rule, then a setext heading) loses `Intro`. Under a top-level default, give such a page `"stripFrontmatter": false`.

Top-level `"compactPathLinks": true` prints a plain link whose text is its target's root-relative path, like `[docs/run.md](../docs/run.md)`, as `` `docs/run.md` `` in output and budgets; `check` still validates it. Mounted output paths are relative to the outer root; mounted budgets stay native.

Top-level `"okfReservedPages": true` exempts OKF `**/index.md` and `**/log.md` at any depth from orphan checks, not link checks.

## What check enforces

- Every configured content path stays inside its owning root and exists, and every heading matches exactly once.
- Check relative Markdown links and images in each root’s `rootInstructions` (default `AGENTS.md`), full routed sources, the router index, all wiki Markdown (including history and `"unrouted"` pages) and `indexed` Markdown. An outer root’s instructions file may resolve outside the repo; its links are then not checked. Targets resolve from the page to files inside its root after symlink resolution.
- Nested and multiline inline destinations and used reference definitions are checked; reference errors point to the definition line. Unused definitions, fenced/indented/inline code, HTML comments/raw HTML, escaped markup, external URLs, absolute paths and fragment-only links are skipped. Markdown escapes and HTML entities are decoded before removing queries/fragments and percent-decoding filenames. Heading fragments are not validated.
- `AGENTS.md` and every topic stay under their byte budgets. Split an over-budget topic; do not raise the cap.
- Every topic is listed in its own root instructions (`AGENTS.md` by default).
- **No orphans:**
  - every `wiki/` page (history excluded) is loaded by some topic;
  - every history file is indexed in `wiki/README.md`;
  - every nested `AGENTS.md` is loaded by some topic.

  A deliberate exception goes under `"unrouted"` in the JSON, with a reason, including scoped instructions agents already load by cwd. Keys accept exact paths or case-sensitive fnmatch globs; backslashes normalize to `/`. For example, `"projects/*/AGENTS.md"` also matches `projects/<team>/<api>/AGENTS.md`: `*` crosses `/`; `**` is not recursive. `?` and bracket classes also work. Keys match literally and as patterns, existing or not: `wiki/file[1].md` exempts both itself and the page named `file1`. Use `wiki/file[[]1].md` to exempt only the literal bracketed filename. Unmatched orphans still fail.

Optional `"indexed"` patterns (default `[]`) check discovery of `.md` pages across repo directories, including hidden, dependency and build ones but not `.git`, for example `"indexed": ["projects/*/*-runbook.md"]`. Directory symlinks are not followed; patterns and references use real repo-relative paths, and files in real directories are inspected once without alias traversal. Use forward slashes. Python `fnmatch` lets `*` cross `/`; matching is case-sensitive on POSIX and follows platform normalization on Windows.

An indexed page must be a topic source, including a heading-selected one, or have its full repo-relative path named in root instructions, the configured router file, or a topic's successfully rendered text. Only selected sections count, and a basename or relative link without the full string does not. Fix a failure by naming the path in a topic page, routing it as a source, or listing an exact path or matching case-sensitive glob under `"unrouted"` with a nonblank string reason. If multiple exceptions match, one nonblank string reason is enough. Blank or non-string reasons still exempt orphans, but do not satisfy an indexed check. These references do not exempt pages from the existing wiki, history, or nested-instructions rules.

`"skipDirs"` (list of strings, default `[]`) skips trees such as generated output or evidence dumps. Use exact repo-relative directory paths or case-sensitive fnmatch globs as for `"unrouted"` keys. Explicit sources, root instructions and the router file still get checked. Each root’s wiki is always walked except for mounted trees, which get their own checks.

`check` runs in CI to catch structural drift. `list --json` and `check --json` give tools the same results and status as JSON; the script header lists the fields. Top-level `warnings` keys `sourceMaxAgeDays`, `backtickedPaths`, `repeatedLines`, `shadowedInstructions` (another instruction file that hides the kernel), `importedFiles` (`@file` imports the kernel budget misses), `unknownKeys` (config typos) and `routerTopics` (topics missing from the router index) add `WARN` lines; `--strict` exits 1 on any. Passing does not establish factual accuracy, policy compliance, freshness or complete task coverage; the targeted review above is still needed.

## Combining topics

`python3 scripts/ai-context.py --dedupe a b` prints each identical source (root, path, heading, options) once, in its first topic. All still validate. Single-topic output and `check` budgets stay unchanged. A local topic named `--dedupe` takes precedence.

`--preview --json [--dedupe] a b` reports total UTF-8 bytes and ordered paths, headings, original line ranges and omissions without bodies or `AI_CONTEXT_LOG` writes. If both `--preview` and `--json` are local topics, they load normally.

## Skills

Skills can run checks and automate steps. No rule may live only in a skill; this page and the kernel must suffice without one.
