"""Read-only legacy boundary: capture actual configured AER computation inputs.

Run with the legacy interpreter and checkout as cwd. No signal publication,
scheduler, provider backfill, or production mutation is called.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
import platform
from pathlib import Path
import shutil
import sys
import time


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--as-of', default='2026-07-16')
    args = parser.parse_args()
    root = Path(args.out).resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    def save(name, obj):
        (root/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    sys.path.insert(0, str(Path.cwd()))
    from web_api.settings import get_settings
    from web_api.services.daily_signal_strategy_registry import get_strategy_signal_config
    from web_api.services import research_top1_signal_adaptive_etf as live
    settings = get_settings()
    save('environment.json', {'python':platform.python_version(),
        'packages':{name:version(name) for name in ['numpy','pandas','scipy','pyarrow']}})
    strategy = get_strategy_signal_config(settings, 'adaptive_etf_rotation_top1')
    public = {k:getattr(strategy,k) for k in ['strategy_id','enabled','engine_id','signal_level','capital_scope','source_round_id','ready_artifact','portfolio_snapshot']}
    public['params'] = {k:v for k,v in strategy.params.items() if k in ['contract_id','source_result_pack','auto_trade_allowed']}
    config = Path.cwd()/'config/local/daily_signal_scheduler.yaml'
    save('deployment.json', {'observed_at':datetime.now(timezone.utc).isoformat(),
        'scheduler_enabled':settings.daily_signal_scheduler_enabled,'strategy':public,
        'config_path':str(config),'config_sha256':digest(config) if config.exists() else None,
        'config_scope':'allowlisted strategy projection; credentials and notification configuration excluded',
        'portfolio_snapshot_present':bool(strategy.portfolio_snapshot and Path(strategy.portfolio_snapshot).exists()),
        'ready_artifact_present':bool(strategy.ready_artifact and Path(strategy.ready_artifact).exists()),
        'as_of':args.as_of})
    # Observe the actual frame and actual fit without changing any formula.
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_state_model_walk_forward_audit as wf
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_state_model_stability_audit as stability
    save('model_spec.json', asdict(stability.build_focus_model_spec()))
    original = wf.build_trade_feature_frame
    def capture(**kwargs):
        result = original(**kwargs)
        result.to_parquet(root/'feature_frame.parquet', index=False)
        kwargs['external_features'].to_parquet(root/'external_features.parquet', index=False)
        save('reference_trace.json', kwargs['reference_result']['trace_rows'])
        return result
    wf.build_trade_feature_frame = capture
    from scripts.research.adaptive_etf_rotation.smoke import adaptive_etf_rotation_multi_window_backtest as market
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_macro_liquidity_gate_audit as macro
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_single_external_signal_audit as external
    calls = []
    def wrap(module, name):
        original_fetch = getattr(module, name)
        def read(*a, **kw):
            result = original_fetch(*a, **kw)
            label = name+'_'+str(len(calls))
            result.to_parquet(root/(label+'.parquet'), index=False)
            calls.append({'name':name,'file':label+'.parquet','rows':len(result),
                          'code':str(a[1]) if name=='fetch_daily' else None})
            return result
        setattr(module, name, read)
    for mod, names in [(market,['fetch_daily']),(macro,['fetch_shibor','fetch_hsgt','fetch_yield_curve']),(external,['fetch_lpr'])]:
        for name in names: wrap(mod,name)
    try:
        decision = live._compute_adaptive_etf_true_top1_decision(args.as_of, params=strategy.params)
        save('decision.json', decision)
    finally:
        save('read_calls.json', calls)
        code = root/'code'; code.mkdir()
        dependencies = []
        secrets = [os.environ.get(k,'') for k in ['MYSQL_PASSWORD','TUSHARE_TOKEN']]
        legacy = Path.cwd().resolve()
        for module in list(sys.modules.values()):
            path = getattr(module, '__file__', None)
            if not path: continue
            path = Path(path).resolve()
            if path.suffix == '.py' and path.is_relative_to(legacy) and path.is_file():
                relative = path.relative_to(legacy)
                dest = code/relative
                confidential = any(value and len(value)>5 and value in path.read_text(encoding='utf-8-sig') for value in secrets)
                if not confidential:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path,dest)
                dependencies.append({'file':relative.as_posix(),'sha256':digest(path),
                    'bytes_retained':not confidential,
                    'boundary':'identity only; local secure dependency required' if confidential else 'captured source'})
        save('dependencies.json', dependencies)
        save('usage.json', {'seconds':time.perf_counter()-started,'data_calls':0,
                            'mysql_reads':len(calls),'candidate_returns_computed':False})
    print(json.dumps({'out':str(root),'reads':len(calls),'dependencies':len(dependencies),'seconds':time.perf_counter()-started}))


if __name__ == '__main__':
    main()
