---
name: agents-context-router-okf
description: Set up or maintain task routes for an existing Open Knowledge Format (OKF) bundle in a repo or vault.
---

# Route an OKF bundle

Look for `okf_version` in the bundle root's `index.md` or an explicit OKF
convention in the project. In [OKF v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/527e81af/SPEC.md),
only `type` is required in concept front matter. Indexes and logs are optional.

Follow relevant `index.md` links and descriptions. If an index is missing or
stale, scan page headers for `type`, `title` and `description`. Open bodies
only to resolve gaps or verify a route. Group pages by task. Keep date prefixes
in paths and use stable topic names. Leave pages and generated indexes in place.

Use the project's router. For a new setup, copy
`../agents-context-router/scripts/ai-context.py` to `scripts/ai-context.py`
at the project root. Merge routes into the active config (default
`wiki/ai-context.json`). Use project-relative paths. This example routes a bundle in `docs/`.

```json
{
  "wikiDir": "docs",
  "routerFile": "docs/index.md",
  "okfReservedPages": true,
  "topics": {
    "restore": {
      "sources": [{"path": "docs/2026-01-12-restore.md", "heading": "Steps", "frontmatter": true}]
    }
  }
}
```

For a vault rooted at the project root, use `"wikiDir": "."` and adjust paths.
If the bundle has no index, point `routerFile` at a short topic list you
maintain in `wiki/README.md`.

Drop `heading` for a whole page. `frontmatter` skips header comments during
heading lookup. `okfReservedPages` exempts `index.md` and `log.md` from orphan
checks throughout the wiki. Their relative links are still checked.

In `AGENTS.md`, name each topic in backticks and say when to load it.
Run these commands from the root.

```sh
python3 scripts/ai-context.py list
python3 scripts/ai-context.py restore
python3 scripts/ai-context.py check
```

`list` falls back to the first source's one-line `description`. Set a topic
`description` if the result is blank or ambiguous. Verify the loaded section.
Route missed pages or give deliberate exceptions a reason in `unrouted`.
When pages change, update routes and instructions together. Rerun the checks.
