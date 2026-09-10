"""Initialize the unique real lane once, without resetting earlier research."""
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import environment_identity
from quant_research.core.knowledge import search_memory
from quant_research.core.experiment import EvidenceError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-continuous-v1'


def ref(path):
    path = Path(path)
    return {'path':str(path.resolve()), 'sha256':file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    try:
        ledger.status()
    except EvidenceError as exc:
        if 'empty lane ledger' not in str(exc):
            raise
    else:
        raise RuntimeError('Lane already exists; use research handoff. No input files were overwritten.')
    store = CentralStore()
    snapshot = Snapshot(ROOT/'artifacts/snapshots-v3/etf')
    raw_calendar = Path('D:/bt_shared_data/agent_reviews/aer194-broad/20260909/backtest_ready_v1/capture/identity/raw/trade_cal.json')
    shutil.copyfile(raw_calendar, OUT/'official_calendar_raw.json')
    rows = read_json(raw_calendar)['rows']
    dates = sorted(r['cal_date'] for r in rows if r['is_open'] and '20210701' <= r['cal_date'] <= '20260716')
    write_json(OUT/'calendar.json', {'source_ref':ref(OUT/'official_calendar_raw.json'),
        'sessions':[d[:4]+'-'+d[4:6]+'-'+d[6:] for d in dates]})
    history = {q:{'legacy':store.legacy_search(query=q,lane='adaptive_etf_rotation',limit=5),
                 'current':search_memory(store.get('memory','published')[0],query=q,lane='adaptive_etf_rotation',limit=5)}
               for q in ['deployment', 'purge', 'hedge_diversification', 'R07', 'R15']}
    write_json(OUT/'history/search.json', history)
    public = {}
    with store.connection() as con, con.cursor() as cur:
        cur.execute('SELECT run_id,as_of_date,status,engine_id,created_at FROM daily_signal_run WHERE strategy_id=%s ORDER BY as_of_date,created_at',('adaptive_etf_rotation_top1',))
        public['runs'] = [dict(zip(['run_id','as_of_date','status','engine_id','created_at'],map(str,row))) for row in cur.fetchall()]
        cur.execute('SELECT snapshot_id,as_of_date,cash,total_value,initial_capital,ledger_scope,payload_sha256 FROM daily_signal_portfolio_snapshot WHERE strategy_id=%s AND is_current=1',('adaptive_etf_rotation_top1',))
        public['current_portfolios'] = [dict(zip(['snapshot_id','as_of_date','cash','total_value','initial_capital','ledger_scope','payload_sha256'],map(str,row))) for row in cur.fetchall()]
    public['scope'] = 'Read-only official daily record identities; no production action. Absent historical dates remain unknown.'
    write_json(OUT/'daily_registry.json', public)
    provider = {'entrypoint':ref(ROOT/'src/quant_research/lanes/aer_deployed.py'),
        'function':'prepare','config':{'snapshot_root':'artifacts/snapshots-v3/etf',
            'snapshot_identity':snapshot.identity,'calendar_ref':ref(OUT/'calendar.json')},
        'dependencies':[], 'strategy_id':'adaptive_etf_rotation_top1',
        'reference_refs':[ref(OUT/'deployment-capture/deployment.json'),ref(OUT/'daily_registry.json'),
            ref(OUT/'history/20260524_adaptive_etf_rotation_state_model_repair_stability_audit.json')]}
    assets = sorted(set(snapshot.table('base_targets').columns)-{'trade_date'} | set(snapshot.table('etf_quotes').ts_code))
    mandate = {'lane':'adaptive_etf_rotation','purpose':'research','target':'deployed',
        'objective':'部署策略替代评审；先验证真实 Base 接入，合格后持续探索，最终最多 review_ready',
        'benchmarks':{'deployed':provider},
        'qualification':{**provider,'function':'qualify'},
        'constraints':{'assets':assets,'holding_sessions':[1,252],'max_gross':1.,'tushare_points':8000,
            'universe_policy':'listed exchange ETFs with dated identity and liquidity evidence; existing 20 Base and 27-family audited carriers form current executable scope, new families need evidence-bound revision before outcomes',
            'risk_budget':'no leverage; candidate ex ante volatility no greater than Base on 63-session covariance, and realized volatility/drawdown no worse; no weakened Base',
            'research_champion':'none certified under exact deployment comparison and prospective gates'},
        'execution':{'initial_cash':50000.,'cost_multiple':1.,'stress_cost_multiple':4.,
            'delay_sessions':1,'stress_delay_sessions':2,
            'description':'50,000 CNY empty-start comparative account; 100-share lots; 3bps commission minimum CNY5 plus 2/17bps adverse slippage; next session raw open; daily-print/10% limit proxy is not exact opening capacity certification',
            'initial_positions':{},'calendar_ref':ref(OUT/'calendar.json'),
            'live_portfolio_boundary':'Actual current holdings are separately registered, not overwritten by the research empty start.'},
        'criteria':{'min_annual_return_gap':.01,'min_sharpe_gap':.1,'max_volatility_increment':0.,
            'max_drawdown_increment':0.,'min_stress_return_gap':0.,
            'minimum_interventions':12,'minimum_effective_interventions':12,'minimum_active_days':42,
            'minimum_weight_gap':.01,'minimum_equity_gap':1e-12,'minimum_active_return_gap':1e-12,
            'target_power':.8,'minimum_meaningful_effect':.01,
            'power_policy':'report dependence-aware MDE and power; historical exploration is not measured confirmatory power; future promotion needs sufficient power',
            'capacity':'actual opening tradability and predecision ADV participation <=1% at frozen capital; missing evidence blocks qualification',
            'stress_policy':'positive net return gap at 20bps and T+2; equality is not improvement'},
        'statistics':{'block_sessions':20,'bootstrap_draws':5000,'min_sessions':252,
            'max_confirmations':2,'alpha':.05,
            'sample_policy':'all historical data already exposed; future confirmation needs >=252 unused sessions and >=12 meaningful events; one seal/one evaluation; Holm for prespecified exploratory family, alpha/2 for confirmation'},
        'budget':{'trials':24,'attempts':30,'seconds':14400.,'data_calls':200,'storage_bytes':2147483648},
        'history_note':'Central legacy latest iter195 (1/2 formal parents); iter194 13/15, iter193 0/10 and earlier unfilled quotas unchanged. New-framework iter196 15 historical decisions imported automatically. Legacy usage and unidentified attempts unknown, never claimed zero. No certified champion. Historical target-stream/current-production equivalence unresolved.',
        'requirements_ref':ref(ROOT/'docs/adaptive-etf-continuous-requirement.md'),
        'preparation':{'kind':'read-only identity/data capture before candidate returns','observed_usage':read_json(OUT/'deployment-capture/usage.json')},
        'stop_conditions':['Base identity/PIT/accounting unresolved: diagnose then waiting_data if irrecoverable from available sources',
            'budget exhausted: paused, no reset','future confirmation pending: waiting_observation','review_ready: user decides, no deployment']}
    write_json(OUT/'mandate.json', mandate)
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    ledger.create(mandate)
    ledger.import_history({'last_round':196,'reason':'Live old/new central comparison before allocating any new round; incomplete historical quotas preserved',
        'evidence_refs':[ref(OUT/'history/search.json'),ref(OUT/'history/20260909_iter195_r07_r15_upgrade_v1.json'),ref(OUT/'history/20260909_iter194_broad_fifteen_v1.json')],
        'attempts':[]})
    scope = {'assets':assets,'holding_sessions':1,'max_gross':1.,'tushare_points':8000}
    ledger.direction({'direction_id':'base-admission','mechanism':'部署身份、标签成熟与原生账户可复现性（接入诊断，不计经济机制）',
        'difference':'Actual configured daily function and DB run identities, not relabeled fixture or old target-only parity',
        'scope':scope,'data_status':'available','first_falsifier':'An included annual training label ends after prediction cutoff, or actual historical signal differs, or any ledger fails parity',
        'priority_reason':'All replacement research depends on a valid exact deployment Base',
        'memory_query':'deployment','memory_application':'Keep iter196 target-account parity but do not extend it to untested current signal PIT; preserve old quotas and research-only boundaries.'})
    ledger.decide({'mode':'focused','direction_id':'base-admission','reason':'Complete mandatory Base admission before candidates','next_action':'Run registered label-boundary and account diagnostic'})
    ledger.plan({'trial_id':'AER-BASE-ADMISSION-01','direction_id':'base-admission','kind':'diagnostic',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Historical target accounts reproduce; current annual model label maturity may fail and is not presumed valid',
        'falsifier':'Any future-ended training label at a prediction cutoff; any target/ledger mismatch blocks acceptance',
        'resources':{'seconds':1800.,'data_calls':0,'storage_bytes':268435456},
        'memory_application':'Prior leakage_checks only tested row dates, not target horizon; do not overwrite original pass flags.',
        'diagnostic_question':'Can the actual daily model and archived Base support causal, same-condition replacement research?',
        'diagnostic_code_ref':ref(ROOT/'tools/aer_admission_diagnostic.py'),
        'data_refs':[ref(OUT/'deployment-capture/feature_frame.parquet'),ref(OUT/'deployment-capture/model_spec.json'),ref(ROOT/'artifacts/snapshots-v3/etf/manifest.json')]})
    write_json(OUT/'handoff-initial.json', ledger.handoff())
    print('Real MySQL lane initialized; diagnostic preregistered; no economic round advanced.')


if __name__ == '__main__':
    main()
