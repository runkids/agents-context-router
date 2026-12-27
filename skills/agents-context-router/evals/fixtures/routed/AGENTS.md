# AGENTS.md — Tidepool

Tidepool crawls harbor tide tables into Postgres (Python 3.15, Playwright, Postgres 16). This file holds only the rules every task needs. Task details are loaded per topic, so the whole wiki never lands in one context.

## Language

- Instruction files, code, identifiers, comments and commits: English.
- Reply to the user in Traditional Chinese (繁體中文).
- Human docs (`README.md`, `wiki/history/`): Chinese. Keep new milestone logs in Chinese.

## Always Applies

- **Keep the docs true.** Verify descriptive claims against code and tests, then fix stale docs. A conflict with a hard limit, safety rule or intended requirement is not permission to weaken that rule: surface the conflict and resolve it with the owner. When your change alters behaviour that a topic describes, update that topic page in the same change. Put a finished milestone in `wiki/history/` and add it to the index. Run `python3 scripts/ai-context.py check` after any doc change. The procedure is in the `ai-context` topic.
- **Search before you edit, and change as little as possible.** Match the existing style.
- **Helper files go in the repo.** Put helper scripts in `scripts/` and their state in `data/`.

## Hard Limits

- Never commit secrets. `.env` stays local.
- Never run `make reset-db` on the shared database.
- Dev servers use ports 3000-3050 only. No deploys on Fridays.

## Load Context Per Task

Run these commands from the project root. From a subdirectory, use the path to the same script (e.g. `python3 ../scripts/ai-context.py list` from `wiki/`).

```sh
python3 scripts/ai-context.py list      # topics and when to pick them
python3 scripts/ai-context.py --find <text>  # locate an error code or symbol in routed sections
python3 scripts/ai-context.py <topic>   # print only that topic's sections
python3 scripts/ai-context.py check     # validate paths, headings and byte budgets
```

| Topic | Use when |
|---|---|
| `build-deploy` | Building, testing or deploying |
| `debugging` | A crawl or worker fails |
| `ai-context` | Adding, moving or splitting docs and topics; `check` failures |

Load a clear table match directly. Use `list` to discover topics. Load a second topic only when the task spans both.

If the shared rules suffice, skip topic loading. For missing or conflicting details, inspect the relevant source, code or tests. Use `wiki/README.md` for history.

Before moving sections or changing routes, load `ai-context` and save the affected topic outputs for comparison. For a new topic, map its page in `wiki/ai-context.json`, add a row above and run `check`.

## Verification

```sh
make test
python3 scripts/ai-context.py check    # doc/topic changes
```
