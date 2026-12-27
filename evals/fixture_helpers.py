"""Shared synthetic-file and router subprocess primitives for eval fixtures."""
import os
from pathlib import Path
import subprocess
import sys


EVALS = Path(__file__).resolve().parent
SKILL = EVALS.parent / 'skills/agents-context-router'
SCRIPT = SKILL / 'scripts/ai-context.py'
ROUTED = EVALS / 'fixtures/routed'


def write_fixture(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


def run_router(script, *args, overrides=None, cwd=None):
    env = {key: value for key, value in os.environ.items()
           if key not in ('AI_CONTEXT_ROOT', 'AI_CONTEXT_CONFIG', 'AI_CONTEXT_LOG')}
    env.update(overrides or {})
    return subprocess.run([sys.executable, str(script), *args], env=env,
                          cwd=cwd, capture_output=True, encoding='utf-8')
