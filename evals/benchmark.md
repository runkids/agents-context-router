# Context benchmark

Run from the repository root with Python 3.8+.

```sh
python3 evals/benchmark.py --repeats 5
```

The offline run prints JSON. It uses 14 [fixture tasks](benchmark.py) with fixed expected topics and 21 literal answer fragments. The port, Friday and shared database questions need only the kernel. English and Chinese incident queries exercise multi-topic retrieval. This small development set measures regressions on known cases. Use independent tasks before generalizing.

- **Routing accuracy** compares the recommended topic set to the expected set. **Required recall** counts answer fragments present in the resulting context.
- **Context reduction** compares total UTF-8 bytes of the kernel plus suggested packed topics against always reading the same kernel and both operational guides. Counts include final newlines. The maintenance manual is outside the baseline.
- **Synthetic overlap** adds a temporary route to Deploy and loads it with the entire deployment guide. The duplicate ratio measures bytes removed, including source markers. The ordinary task routes have no overlap.
- **Regression detection** tests four mutations in a temporary copy. Move recovery to a sibling heading, remove all occurrences, leave only a manual example, or move the command to another guide. Each must fail with the expected diagnostic.
- **Routing latency** includes process startup, file reads and ranking. Repeats affect latency and optional model trials. The last recommendation per query determines accuracy.

## Scaling and nested instructions

Run `python3 evals/benchmark_scale.py --repeats 3` to generate disposable guides and measure fresh CLI processes from `apps/web/lib`. Each topic selects one heading in a short page. The search targets the last guide. The audit verifies the expected number of uncovered headings. Setup time is excluded. The OS file cache may be warm.

| Guides | Root bytes | Nested bytes | Find | Suggest | Direct pack | Audit |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 890 | 4,790 | 45 ms | 46 ms | 43 ms | 58 ms |
| 1,000 | 9,890 | 13,790 | 96 ms | 114 ms | 111 ms | 284 ms |
| 5,000 | 53,890 | 57,790 | 389 ms | 418 ms | 402 ms | 1,310 ms |

These are local macOS medians across three repetitions. The synthetic kernel contains a name per topic. Its budget is raised in the temporary fixture only so the larger samples can be measured. Nested bytes assume a client loads the root and all three scoped instruction files. This is a file-size estimate. Check actual client behavior separately.

## Optional model trials

```sh
python3 evals/benchmark.py --repeats 3 --agent python3 "$PWD/evals/local_model.py" gemma-4-E4B-it-MLX-4bit
```

The example adapter expects a running OpenAI-compatible server on loopback port 8000. It uses temperature 0 and a 512-token output limit. No model is started or downloaded by the benchmark. Without an adapter, `agent_success` is null.

To test another agent, put its command last after `--agent`. Each trial starts a fresh process in a temporary directory. The adapter gets a prompt on stdin and returns JSON such as `{"answer":["3000-3050"],"tokens":742}` on stdout. Total token count is optional. Use a trusted adapter with tools disabled. The directory is not a sandbox.

Compare full context, fixed routes, packed fixed routes and suggested packed routes. Each trial must return the exact ordered answer strings. The report records answers, elapsed seconds, tokens when available and per-strategy success rates. This tests answering from supplied context. It does not test autonomous tool selection or operational execution.

## Agent coding trials

```sh
python3 evals/agent_e2e.py gemma-4-E4B-it-MLX-4bit --repeats 1
```

Each [task](agent_e2e.py) asks the model to implement one Python function by replacing its return expression. Tasks cover port limits, heartbeat freshness, production recovery and cross-topic incident handling. The full baseline supplies both operational guides in one call. The autonomous agent first chooses topics from the kernel. The suggested agent also sees the router's ranking for the exact task. Both can choose no topics. The harness packs the actual choices before asking for a code edit. Invalid choices and invalid edits fail the trial.

The direct strategy runs `--pack --suggest` locally with the task text. It sends the kernel and packed content to the model once. No recommendation list or selection prompt is sent. When the router returns no match, the trial uses the kernel alone. Compare `calls`, `total_tokens` and `passed` together. If the server omits usage for any call, the strategy total is null.

Each edit is restricted to literals, lists, the function argument, comparisons, boolean operators and conditional expressions. The harness checks the syntax tree, writes a temporary module and runs hidden input/output checks in a separate Python process. The model receives no tests or shell access. This measures bounded function edits, not unrestricted repository work. Reported tokens include both calls where applicable, including the repeated kernel. Compare the recorded topic choices, generated code and test outcomes separately.

Both evaluation scripts report `tokens_per_success`. Divide total usage for every attempt, including failed tasks, by the number of successes. Missing usage or no successes gives `null`.

### Local development results

One pass per task with `gemma-4-E4B-it-MLX-4bit`, temperature 0. These tasks were used to improve the router. They are not a held-out evaluation.

| Strategy | Exact answers | Coding tasks | Coding tokens |
| --- | ---: | ---: | ---: |
| Full operational guides | 11/14 | 4/4 | 4,784 |
| Fixed routes | 12/14 | — | — |
| Packed fixed routes | 12/14 | — | — |
| Suggested routes supplied directly | 12/14 | — | — |
| Autonomous choice | — | 3/4 | 7,475 |
| Autonomous choice with suggestions | — | 4/4 | 7,427 |
| Direct local routing | — | 4/4 | 4,063 |

Direct routing used four calls, saving 15.1% of total tokens relative to the full baseline and 45.3% relative to the eight-call suggested agent. Each strategy repeats the task before and after the guides. In two placement trials with just one copy, direct routing passed 3/4 instead of 4/4. The server reports input and output tokens combined. Actual billing depends on the model, rates and caching.

The autonomous agent selected only the deployment guide for heartbeat freshness and used 60 seconds. With suggestions it chose debugging and used 120 seconds. Both agents unnecessarily loaded deployment for the port task. The extra selection call cost more tokens than supplying both short guides. On the Chinese incident question every answer strategy omitted the heartbeat command despite its presence in context.
