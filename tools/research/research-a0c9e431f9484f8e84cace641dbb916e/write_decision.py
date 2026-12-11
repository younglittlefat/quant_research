"""Append a reviewed candidate conclusion without altering frozen prior review files."""
from pathlib import Path
import argparse
import json
parser = argparse.ArgumentParser()
parser.add_argument('model')
args = parser.parse_args()
root = Path(__file__).resolve().parents[3]
run = 'research-a0c9e431f9484f8e84cace641dbb916e'
path = root / 'reports' / run / 'economic-conclusions.json'
decision = root / 'reports' / run / 'candidates' / args.model / 'decision.txt'
data = json.loads(path.read_text(encoding='utf-8'))
if args.model in data:
    assert data[args.model] == decision.read_text(encoding='utf-8').strip()
else:
    data[args.model] = decision.read_text(encoding='utf-8').strip()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(args.model)