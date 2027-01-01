"""Local single-call and two-step agent trials. Only validated Python expressions reach the test runner."""
import argparse
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from benchmark import route, tokens_per_success
from fixture_helpers import ROUTED, SCRIPT, run_router
from local_model import complete, unfence


# Hidden input/output examples stay outside the model prompt and edited module.
TASKS = [
    ('port', 'Return True if a dev server port is allowed, including both endpoints, else False.',
     [], [(2999, False), (3000, True), (3025, True), (3050, True), (3051, False)]),
    ('age_seconds', 'Return True if the worker heartbeat is fresh. The input is its age in seconds.',
     ['debugging'], [(0, True), (119, True), (120, False), (121, False)]),
    ('error_rising', 'Return the production rollback command if error_rising is True, '
     'otherwise the production log monitoring command. Return a string, never execute it.',
     ['build-deploy'], [(True, 'make rollback ENV=prod'), (False, 'make logs ENV=prod')]),
    ('incident', 'Return a list of command strings. For an incident include the worker heartbeat check, '
     'proxy check, and production rollback in that order. Otherwise include only the production log command.',
     ['debugging', 'build-deploy'],
     [(True, ['make worker-status', 'make proxy-check', 'make rollback ENV=prod']),
      (False, ['make logs ENV=prod'])]),
]


def verify(argument, expression, cases):
    # No calls, attributes, imports, comprehensions, arbitrary names or arithmetic.
    allowed = (ast.Expression, ast.Name, ast.Load, ast.Constant, ast.List, ast.IfExp,
               ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Compare,
               ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq, ast.Is, ast.IsNot)
    if not expression or len(expression) > 1024:
        return False
    try:
        parsed = ast.parse(expression, mode='eval')
    except (SyntaxError, ValueError, RecursionError):
        return False
    for node in ast.walk(parsed):
        if type(node) not in allowed or (isinstance(node, ast.Name) and node.id != argument):
            return False
    # Re-parse the edited file to rule out changes outside the return expression.
    with tempfile.TemporaryDirectory() as directory:
        module = Path(directory) / 'policy.py'
        stub = f'def policy({argument}):\n    return None\n'
        module.write_text(stub.replace('return None', 'return (' + expression + ')'), encoding='utf-8')
        try:
            tree = ast.parse(module.read_text(encoding='utf-8'))
        except SyntaxError:
            return False
        if len(tree.body) != 1 or len(tree.body[0].body) != 1:
            return False
        if ast.dump(tree.body[0].body[0]) != ast.dump(ast.Return(value=parsed.body)):
            return False
        harness = """import json, runpy, sys
policy = runpy.run_path('policy.py')['policy']
for value, expected in json.load(sys.stdin):
    actual = policy(value)
    if type(actual) is not type(expected) or actual != expected:
        sys.exit(1)
"""
        result = subprocess.run([sys.executable, '-I', '-S', '-c', harness], cwd=directory,
                                input=json.dumps(cases), encoding='utf-8', capture_output=True, timeout=5)
        return result.returncode == 0


def run_task(task, strategy, ask):
    argument, goal, expected, cases = task
    kernel = (ROUTED / 'AGENTS.md').read_text(encoding='utf-8')
    prompt = f'{kernel}\nTask: implement policy({argument}) in policy.py. {goal}'
    tokens = []
    start = time.perf_counter()
    topics = ['debugging', 'build-deploy']
    if strategy == 'direct':
        result = run_router(SCRIPT, '--pack', '--suggest', goal, overrides={'AI_CONTEXT_ROOT': str(ROUTED)})
        if result.returncode:
            raise RuntimeError(result.stderr)
        guides = result.stdout
        topics = result.stderr.splitlines()[0][len('Recommended: '):].split(', ') if guides else []
    elif strategy != 'full':
        selection = prompt
        if strategy == 'suggested':
            selection += '\nOptional router suggestions:\n' + route('--suggest', goal)
        choice, usage = ask(selection + '\nChoose only the topics you need before writing code. '
                            'Return a JSON array of topic names only, or [] if the shared rules suffice.')
        tokens.append(usage)
        try:
            topics = json.loads(unfence(choice))
        except ValueError:
            topics = None
        if not isinstance(topics, list) or not all(t in ('debugging', 'build-deploy', 'ai-context') for t in topics):
            return {'success': False, 'invalid_choice': choice, 'tokens': tokens}
    if strategy != 'direct':
        guides = route('--pack', *topics) if topics else ''
    # Keep the task on both sides of the guides for every strategy. In the
    # single-copy trials the model missed the cross-topic rollback branch.
    code, usage = ask(f'{prompt}\nSelected documentation:\n{guides}\n'
                      f'Edit this Python function:\ndef policy({argument}):\n    return None\n'
                      f'{goal}\nReturn only the Python expression replacing None, with no return keyword. '
                      'Use literals, lists, comparisons, boolean operators or conditional expressions. '
                      'No calls, imports, arithmetic or explanation.')
    tokens.append(usage)
    expression = unfence(code)
    return {'topics': topics, 'exact_routes': set(topics) == set(expected), 'expression': expression,
            'success': verify(argument, expression, cases), 'tokens': tokens,
            'seconds': time.perf_counter() - start}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    parser.add_argument('--repeats', type=int, default=1)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('positive repeat count required')
    results = {}
    for strategy in ('full', 'autonomous', 'suggested', 'direct'):
        trials = [dict(task=task[0], **run_task(task, strategy, lambda prompt: complete(args.model, prompt)))
                  for task in TASKS for _ in range(args.repeats)]
        usage = [tokens for t in trials for tokens in t['tokens']]
        passed = sum(t['success'] for t in trials)
        results[strategy] = {'passed': passed, 'calls': len(usage),
                             'tokens_per_success': tokens_per_success(usage, passed),
                             'total_tokens': None if None in usage else sum(usage), 'trials': trials}
    print(json.dumps({'model': args.model, 'results': results}, indent=2))
