"""Compact read of the complete saved economic analysis; does not recompute accounts."""
from pathlib import Path
import argparse,json
p=argparse.ArgumentParser();p.add_argument('model');a=p.parse_args()
root=Path(__file__).resolve().parents[3];run='research-c18881ebb6604d86b3753ae5305f2f46';d=json.loads((root/'artifacts/research-sessions'/run/'candidates'/a.model/'economic-analysis.json').read_text(encoding='utf8'))
print(json.dumps({'metrics':[r for r in d['metrics'] if r['role'].endswith(':normal')],
 'gaps':{k:{path:{key:value[key] for key in ['annual_return_gap','volatility_increment','drawdown_increment']} for path,value in rows.items()} for k,rows in d['comparisons'].items()},
 'pnl_delta':d['pnl_delta_vs_parent_cny'],
 'pnl':{s:v for s,v in d['attribution']['candidate:normal']['pnl_cny'].items() if v},
 'power':d['qualification']['power'],'effective':d['qualification']['effective_intervention_blocks'],'failed':d['failed_checks'],
 'target':{k:v for k,v in d['mechanism_target_check'].items() if k!='largest_absolute_target_changes'},
 'worst':d['worst_relative_126_sessions'][0]},ensure_ascii=False))
