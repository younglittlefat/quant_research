"""Sequentially run the remaining frozen candidates, reviewing each before next."""
from pathlib import Path
import os
import subprocess
import sys
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[3]
scripts = Path(__file__).resolve().parent
out = root / 'artifacts/research-sessions' / scripts.name / 'driver-logs'
out.mkdir(parents=True, exist_ok=True)
os.environ['PYTHONPATH'] = str(root / 'src')
os.environ['PYTHONIOENCODING'] = 'utf-8'
for model in ('ulcer_budget', 'liquidity_budget', 'breadth_budget', 'turnover_band'):
    steps = [('register', [str(scripts / 'workflow.py'), 'register', '--model', model]),
             ('execute', [str(scripts / 'workflow.py'), 'execute', '--model', model]),
             ('review', [str(scripts / 'review.py'), '--model', model, '--deliver'])]
    for action, command in steps:
        print(datetime.now(timezone.utc).isoformat(), model, action, 'started', flush=True)
        with (out / (model + '-' + action + '.log')).open('x', encoding='utf-8') as log:
            result = subprocess.run([sys.executable, *command, '--workspace', str(root)], cwd=root, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise SystemExit(f'{model}/{action} failed: {result.returncode}; retain original task and log')
        print(datetime.now(timezone.utc).isoformat(), model, action, 'completed', flush=True)
