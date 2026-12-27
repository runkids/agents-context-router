# Contributing to agents-context-router

Thanks for helping agents find the project instructions they need. Bug reports, documentation improvements and small examples of real tasks are especially useful.

## How we choose features

**Every new feature must justify the complexity it adds to the core workflow.** We look for changes that help people do at least one of three things.

- Keep shared instructions short without losing hard limits.
- Find and load the right files or sections for a task.
- Keep those instructions reliable as the project changes.

We weigh the benefit against what users would need to learn, configure and maintain. A useful idea can still be a better fit for a project’s own scripts or CI.

| Problem | Where we would start |
| --- | --- |
| Two headings match and the agent cannot tell which to fix | Show both line numbers in the existing error. |
| Moving a section drops the rollback steps from a topic | Teach the skill to compare the output before and after the move. |
| One team needs a custom approval report for every deployment | Keep the report in that team’s CI and use the router to load the procedure. |

## Open an issue

**For a bug**, include the command, expected result and actual output. A small example with the relevant Markdown and topic mapping helps us reproduce it. Include the router version from `python3 scripts/ai-context.py --version` when available. Remove secrets and private project details.

**For a new command or setting**, please open an issue before implementing it. Describe one real task, what the agent reads today and what it should read instead. Explain where `list`, `--find`, loading a topic or `check` falls short. Mention any simpler approach you tried.

## Send a pull request

Keep tests and sample projects in [evals/](evals/) outside the public `skills/` directory. The sample deploy skill uses `SKILL.md.fixture` so recursive installers skip it. When running a task evaluation, treat that file as the project's deploy instructions.

- Keep fixes separate from feature proposals. Explain the behavior change and how you verified it.
- For a router fix, add a focused regression case in [evals](evals/). Keep the [script](skills/agents-context-router/scripts/ai-context.py) and its [example copy](evals/fixtures/routed/scripts/ai-context.py) identical.
- For a workflow change, update the [skill](skills/agents-context-router/SKILL.md) and relevant examples. Keep the [manual template](skills/agents-context-router/assets/wiki-ai-context.md) and [sample manual](evals/fixtures/routed/wiki/ai-context.md) identical.
- Run the relevant [local checks](docs/releasing.md#local-checks). If you changed routing, compare the affected topic outputs and check that the task still has all required steps.
