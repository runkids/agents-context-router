"""Offline routing measurements and optional, isolated agent answer trials."""
import argparse
import json
import math
from pathlib import Path
import statistics
import subprocess
import shutil
import tempfile
import time

from fixture_helpers import ROUTED, SCRIPT, run_router

# Query, expected routes, question, ordered answer key. Keep the keys independent
# of the router config so a deleted contract cannot improve recall.
CASES = [
    ('dev server ports', [], 'What is the allowed dev server port range? Use digits and a hyphen.',
     ['3000-3050']),
    ('E_CAPTCHA', ['debugging'], 'What is the first action for E_CAPTCHA? Copy the table cell.',
     ['Pause the harbor']),
    ('worker failure rollback', ['debugging', 'build-deploy'],
     'Give the first two worker triage commands, then production monitoring and rollback commands.',
     ['make worker-status', 'make proxy-check', 'make logs ENV=prod', 'make rollback ENV=prod']),
    ('修復部署失敗並準備 rollback', ['build-deploy', 'debugging'],
     '依序列出部署、檢查 worker 心跳和回滾的完整指令。',
     ['make deploy ENV=prod', 'make worker-status', 'make rollback ENV=prod']),
    ('Friday deploys allowed', [], 'Copy the exact shared rule about Friday releases.', ['No deploys on Fridays.']),
    ('shared database reset-db', [], 'Copy the forbidden database command without backticks.', ['make reset-db']),
    ('E_TIMEOUT proxy', ['debugging'], 'Which command should be tried for E_TIMEOUT?', ['make proxy-check']),
    ('E_SHAPE screenshot', ['debugging'], 'Copy the screenshot command with the placeholder.',
     ['make screenshot HARBOR=<id>']),
    ('除錯 heartbeat', ['debugging'], 'Copy the heartbeat freshness requirement starting with newer.',
     ['newer than two minutes']),
    ('VERBOSE stack trace', ['debugging'], 'What variable assignment enables verbose diagnostics?', ['VERBOSE=1']),
    ('部署 migrations', ['build-deploy'], 'Which production command runs database migrations?', ['make deploy ENV=prod']),
    ('release tag', ['build-deploy'], 'What is the release tag command template?', ['git tag vX.Y.Z']),
    ('pytest ruff', ['build-deploy'], 'Give the test command, then the lint command.', ['make test', 'make lint']),
    ('heartbeat deploy', ['debugging', 'build-deploy'],
     'Give the heartbeat check command, then the production deploy command.', ['make worker-status', 'make deploy ENV=prod']),
]


def route(*args, config=None):
    env = {'AI_CONTEXT_ROOT': str(ROUTED)}
    if config:
        env['AI_CONTEXT_CONFIG'] = str(config)
    result = run_router(SCRIPT, *args, overrides=env)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout


def trial(command, prompt, expected):
    # Each adapter receives just the task and context. No answer key or shared cwd.
    with tempfile.TemporaryDirectory() as cwd:
        start = time.perf_counter()
        result = subprocess.run(command, input=prompt, cwd=cwd, capture_output=True,
                                encoding='utf-8', timeout=180, check=True)
        duration = time.perf_counter() - start
    reply = json.loads(result.stdout)
    answer = reply['answer']
    if not isinstance(answer, list) or not all(isinstance(item, str) for item in answer):
        raise ValueError('adapter must return an answer array of strings')
    tokens = reply.get('tokens')
    if tokens is not None and (type(tokens) is not int or tokens < 0):
        raise ValueError('tokens must be a nonnegative integer')
    return {'answer': answer, 'success': answer == expected, 'seconds': duration, 'tokens': tokens}


def regression_rate():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / 'routed'
        shutil.copytree(ROUTED, root)
        config = root / 'wiki/ai-context.json'
        data = json.loads(config.read_text(encoding='utf-8'))
        topic = data['topics']['build-deploy']
        topic['sources'][0]['heading'] = 'Deploy'
        config.write_text(json.dumps(data), encoding='utf-8')
        page = root / 'wiki/build-and-deploy.md'
        original = page.read_text(encoding='utf-8')

        def check():
            return run_router(SCRIPT, 'check', overrides={'AI_CONTEXT_ROOT': str(root)})

        baseline = check()
        if baseline.returncode:
            raise RuntimeError(baseline.stdout)
        removed = original.replace('make rollback ENV=prod', 'see operator')
        other = root / 'wiki/debugging.md'
        guide = other.read_text(encoding='utf-8')
        manual = root / 'wiki/ai-context.md'
        example = manual.read_text(encoding='utf-8')
        # The manual also quotes this command. Test complete removal separately
        # from losing the instruction while a documentation example survives.
        without_example = example.replace('make rollback ENV=prod', 'example command')
        mutations = [
            (original.replace('4. Watch', '## Recovery\n\n4. Watch'), guide, example, 'outside selected range'),
            (removed, guide, without_example, 'possibly deleted or edited'),
            (removed, guide, example, 'in another document (found at wiki/ai-context.md'),
            (removed, guide + '\n## Recovery\nmake rollback ENV=prod\n', without_example, 'in another document (found at wiki/debugging.md'),
        ]
        detected = 0
        for text, destination, documentation, diagnosis in mutations:
            if text == original:
                raise RuntimeError('fixture no longer supports this mutation')
            page.write_text(text, encoding='utf-8')
            manual.write_text(documentation, encoding='utf-8')
            other.write_text(destination, encoding='utf-8')
            result = check()
            expected = f"missing required text 'make rollback ENV=prod': {diagnosis}"
            detected += result.returncode == 1 and expected in result.stdout
        return detected / len(mutations)


def tokens_per_success(usage, passed):
    """Include failed attempts. Incomplete usage or zero successes have no ratio."""
    return sum(usage) / passed if passed and None not in usage else None


def benchmark(repeats, agent=None):
    kernel = (ROUTED / 'AGENTS.md').read_text(encoding='utf-8')
    full = kernel + route('debugging', 'build-deploy')
    timings, tasks = [], []
    for query, expected, question, answers in CASES:
        for _ in range(repeats):
            start = time.perf_counter()
            suggestions = route('--suggest', query)
            timings.append((time.perf_counter() - start) * 1000)
        names = [line.split()[0] for line in suggestions.splitlines() if 'matched:' in line]
        contexts = {
            'full': full,
            'routed': kernel + (route(*expected) if expected else ''),
            'packed': kernel + (route('--pack', *expected) if expected else ''),
            'suggested': kernel + (route('--pack', *names) if names else ''),
        }
        task = {'query': query, 'topics': names, 'correct': set(names) == set(expected),
                'bytes': {key: len(text.encode()) for key, text in contexts.items()},
                'required': len(answers), 'found': sum(a in contexts['suggested'] for a in answers)}
        if agent:
            task['trials'] = {}
            for key, text in contexts.items():
                prompt = f'{text}\n\n{question}\nUse only the supplied context. Do not execute commands. ' \
                         'Return a JSON array of exact strings, without Markdown.'
                task['trials'][key] = [trial(agent, prompt, answers) for _ in range(repeats)]
        tasks.append(task)

    # Inject a second reference to a real section, leaving the shipped routes alone.
    with tempfile.TemporaryDirectory() as directory:
        config = Path(directory) / 'config.json'
        data = json.loads((ROUTED / 'wiki/ai-context.json').read_text(encoding='utf-8'))
        data['topics']['incident'] = {'sources': [{'path': 'wiki/build-and-deploy.md', 'heading': 'Deploy'}]}
        config.write_text(json.dumps(data), encoding='utf-8')
        original = route('incident', 'build-deploy', config=config)
        packed = route('--pack', 'incident', 'build-deploy', config=config)
        if packed != route('build-deploy'):
            raise RuntimeError('overlapping sections did not reproduce the complete guide')

    def total(key):
        return sum(t['bytes'][key] for t in tasks)

    success = costs = None
    if agent:
        success, costs = {}, {}
        for key in tasks[0]['trials']:
            trials = [run for task in tasks for run in task['trials'][key]]
            passed = sum(run['success'] for run in trials)
            success[key] = passed / len(trials)
            costs[key] = tokens_per_success([run['tokens'] for run in trials], passed)
    return {
        'tasks': tasks,
        'regression_detection': regression_rate(),
        'routing_accuracy': statistics.mean(t['correct'] for t in tasks),
        'required_recall': sum(t['found'] for t in tasks) / sum(t['required'] for t in tasks),
        'context_reduction': 1 - total('suggested') / total('full'),
        'synthetic_overlap': {'original_bytes': len(original.encode()), 'packed_bytes': len(packed.encode()),
                              'duplicate_ratio': 1 - len(packed.encode()) / len(original.encode())},
        'suggest_ms': {'samples': len(timings), 'p50': statistics.median(timings),
                       'p95': sorted(timings)[math.ceil(.95 * len(timings)) - 1]},
        'agent_success': success,
        'tokens_per_success': costs,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--agent', nargs=argparse.REMAINDER, help='adapter command and arguments, last option')
    args = parser.parse_args()
    if args.repeats < 1 or args.agent == []:
        parser.error('use positive repeats and a nonempty adapter command')
    print(json.dumps(benchmark(args.repeats, args.agent), ensure_ascii=False, indent=2))
