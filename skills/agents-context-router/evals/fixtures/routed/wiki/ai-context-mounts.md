# AI Context Router: Mounts

Run `python3 scripts/ai-context.py ai-context-mounts` for this page. It holds the contract for mounted roots; general upkeep is in the `ai-context` topic.

Each root can set `"warnings": {"duplicateKeys": true}` to flag repeated keys in a JSON object during `check`. Loads keep the last value.

## Inspect the selected paths

`python3 scripts/ai-context.py --diagnose` prints JSON without reading pages or logging loads. A local topic named `--diagnose` takes precedence. The canonical paths `root` and `config` can identify your machine. Check before sharing. `rootSource` is `script`, `symlinkTarget` or `AI_CONTEXT_ROOT`. `configSource` is `default` or `AI_CONTEXT_CONFIG`.

`mounts` lists declarations in order, for example `{"mount":"kb","root":"modules/kb","topicCount":0}`. Each root is relative to the outer root or null if unresolved. An unavailable mount has a null count. As with `list --json`, missing roots add notices, while problems set `ok` to false and exit status to 1.

## Mount an existing contained router

To consume an independent router tree already inside the project, add this optional field to the active outer config:

```json
"mounts": {
  "kb": { "root": "modules/kb-core" }
}
```

The module needs its own config, instructions and router index.

Select it through the project router:

```sh
python3 scripts/ai-context.py list
python3 scripts/ai-context.py kb/guide
python3 scripts/ai-context.py build-deploy kb/guide
python3 scripts/ai-context.py check
```

The router reads data only: it neither acquires a module nor runs a script from it.

## Before publishing a module

Run `python3 scripts/ai-context.py check --strict` in the module. Strict mode makes warnings fail the check. It still uses standalone rules, so review these additional mount requirements.

- Use a `topics` object with nonempty names. Each topic is an object with a `sources` list and an optional string `description`. Avoid unpaired surrogates in names and descriptions.
- Give each source object a nonempty string `path`. Optional `heading` is a string and `frontmatter` and `stripFrontmatter` are booleans.
- Use nonnegative JSON integers for `budgets.rootInstructionsMaxBytes`, `budgets.defaultTopicMaxBytes` and each topic’s `maxBytes`. A standalone check can accept `9000.0`. A mount accepts `9000` and rejects decimals and booleans.
- Use objects for `budgets` and `unrouted`, and lists of strings for `indexed` and `skipDirs`. Omit `mounts` or set it to `{}`. Nested mounts are unsupported.
- Use nonempty strings for path settings and regular files for config and content. After resolving symlinks, keep the config, instructions, sources, checked relative links and inventory scans inside the module.

Finally, run `python3 scripts/ai-context.py check` in the parent. This is the authoritative check for mounted validation, placement and namespace conflicts.

## Names and paths

- A mount declaration has required nonempty string `root`, optional nonempty string `config`, and no other fields. Ordinary unknown fields in the module config are accepted. `config` defaults to `wiki/ai-context.json`; for another location use, for example, `"config": "context/router.json"`.
- Mount names are single nonempty segments: no slash, backslash, whitespace, control characters, `.` or `..`. A name reserves its entire `<name>/` prefix even when unavailable. A local `kb` can coexist with mount `kb`, but local `kb/guide` collides. Inner topic names may contain `/`; `kb/ops/guide` selects inner `ops/guide`.
- Relative mount roots resolve from the selected outer root, not cwd or the outer config's directory. Relative mount config paths and document paths resolve from the mounted root. Backslashes normalize to `/`; the router expands neither `~` nor environment variables.
- A mounted root must be a strict physical descendant of the outer root. Root-equal paths, prefix siblings and escaping symlinks fail. Contained absolute paths and symlink aliases are accepted. Relative links retain each source's lexical directory, even for aliases to one physical file.
- A mount root cannot contain the outer wiki or history directory, selected config or root instructions, and one mount root cannot be a strict ancestor of another. Two names for the same contained physical root are allowed and checked independently.

## Each root owns its checks

`check --json` records whether `--strict` was used in `strict`. Each mount's `ok` reflects its own problems, load failures and, in strict mode, warnings. Top-level `ok` covers all roots.

`list` keeps local rows first, then namespaced mounted rows in declaration/topic order, with origin such as `[modules/kb-core]`. Mounted source comments show outer-relative paths such as `<!-- modules/kb-core/wiki/guide.md -->`.

`check` visits the outer root and every available mount using each root's own `rootInstructions`, budgets, `wikiDir`, `historyDir`, `routerFile`, `indexed`, `skipDirs` and `unrouted`. Outer discovery tables never need to copy inner topics: the inner kernel names unqualified `guide`, and the caller selects `kb/guide`. Parent or sibling references, exceptions and budgets cannot satisfy an inner requirement. Change a mounted topic in its own config and local tables.

Topic byte caps measure the root's native render, including its native source comments, rather than the longer mounted display paths or combined invocation. Kernel counts retain unstripped UTF-8 text, including trailing whitespace.

Outer automatic orphan/indexed/wiki-link inventories exclude contained mounted physical trees and file/directory aliases, including modules under the outer wiki. A safely resolved root retains that ownership even when its config is invalid. Explicit outer sources and the explicit outer router file still get full ordinary checks. An outer relative link may enter a mount, but an inner relative link cannot escape to the outer project. External, absolute and fragment-only Markdown destinations retain their existing exclusions. Referenced indexed candidates still fail if outside the owner or not regular files.

## Failures and output

- A contained missing root produces one path-bearing `NOTICE mount kb: missing root ...` on `list` stdout; status is 0 if nothing else failed. `check` and a requested `kb/guide` fail for that missing root.
- Invalid declarations, collisions, outside roots, roots containing outer routing files or the outer wiki/history directories, ancestor/descendant mount roots, unreadable/missing/invalid configs, and nested mounts are errors. `list` reports them on stderr and continues healthy rows with status 1. `check` reports owner-qualified errors on stdout, continues other topics/roots and ends with one `ok` or `<N> root(s) failed`; each failing root counts once. Missing config is an error, not a missing-root notice.
- Topic calls load only selected mounted configs; an unavailable unrelated mount does not block a healthy request. Every requested name and body must succeed before any content prints. A late missing source, unknown topic, encoding/read failure or missing/duplicate heading leaves stdout empty, with status 1 and a requested-topic diagnostic on stderr. Topic rendering does not implicitly run `check`.
- Absent `mounts` and `"mounts": {}` preserve single-root behavior. `--version` stays config-free.
