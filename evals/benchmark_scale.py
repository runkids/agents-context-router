"""Measure cold CLI calls against disposable, heading-routed Markdown guides."""
import argparse
import json
from pathlib import Path
import statistics
import tempfile
import time

from fixture_helpers import SCRIPT, run_router, write_fixture


def measure(count, repeats):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        topics = {}
        for i in range(count):
            path = f'wiki/pages/{i}.md'
            write_fixture(root, path, f'# Settings\n## Active\nUse SERVICE_{i} for requests.\n'
                          f'## Archive\nRetired OLD_{i}.\n')
            topics[f'svc-{i}'] = {'sources': [{'path': path, 'heading': 'Active'}]}
        kernel = write_fixture(root, 'AGENTS.md', ''.join(f'`{key}`\n' for key in topics))
        write_fixture(root, 'wiki/README.md', '# Services\n')
        cwd = root / 'apps/web/lib'
        scoped = [write_fixture(root, f'{path}/AGENTS.md', 'Local rules.\n' * 100)
                  for path in ('apps', 'apps/web', 'apps/web/lib')]
        config = {'topics': topics, 'unrouted': {'apps/*AGENTS.md': 'Loaded by directory'},
                  'budgets': {'rootInstructionsMaxBytes': max(8192, kernel.stat().st_size)}}
        write_fixture(root, 'wiki/ai-context.json', json.dumps(config))
        query = f'SERVICE_{count-1}'
        name = f'svc-{count-1}'
        timings = {}
        for args in [('--find', query), ('--suggest', query), ('--pack', '--suggest', query), ('audit',)]:
            elapsed = []
            for _ in range(repeats):
                start = time.perf_counter()
                result = run_router(SCRIPT, *args, overrides={'AI_CONTEXT_ROOT': directory}, cwd=cwd)
                elapsed.append((time.perf_counter() - start) * 1000)
                if result.returncode:
                    raise RuntimeError(result.stderr or result.stdout[:300])
                if args[0] == 'audit':
                    valid = result.stdout.endswith('ok\n') and result.stdout.count('uncovered heading') == count * 2
                elif args[0] == '--pack':
                    valid = f'Use {query} ' in result.stdout and 'Retired' not in result.stdout
                else:
                    valid = result.stdout.split()[0] == name
                if not valid:
                    raise RuntimeError(f'unexpected {args} result: {result.stdout[:200]}')
            timings[' '.join(args[:-1] or args)] = round(statistics.median(elapsed), 2)
        return {'pages': count, 'root_bytes': kernel.stat().st_size,
                'nested_bytes': sum(p.stat().st_size for p in [kernel, *scoped]), 'median_ms': timings}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('positive repeat count required')
    for count in (100, 1000, 5000):
        print(json.dumps(measure(count, args.repeats)), flush=True)
