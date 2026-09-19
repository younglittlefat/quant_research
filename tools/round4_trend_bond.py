"""One registered bond-inclusive variant; unchanged economic provider/evaluator."""
from copy import deepcopy
from pathlib import Path
import argparse
import json

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.execution import prepare, run_trial
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import (reference, prepare_session, record_validation,
    session_scope, stage_session)
from quant_research.runner import account_identity
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
MAIN = Path('D:/git/quant-research')
RUN = 'research-86ca5b1d72634cc3b567c7958e6806ef'
OUT = ROOT/'artifacts/round4-trend'
REPORT = ROOT/'reports'/RUN
TRIAL = 'TREND-BOND-INCLUSIVE-55'
DIRECTION = 'trend-bond-inclusive-crossasset-55'
PARENT_SYMBOLS = ['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
SYMBOLS = PARENT_SYMBOLS + ['511010.SH','511260.SH']
WINDOW = {'start':'2020-08-13','end':'2026-09-08'}
SCOPE = ('检验已准入国债载体加入原跨资产绝对趋势整体账户，分类variant；先核对全lane相关历史及来源，'
         '冻结九资产候选、七资产父候选、九资产去趋势和现金，依原10万元完整窗口三执行路径及固定评价交付。'
         '不补宏观来源、不扩期货期权内核、不做相邻参数搜索；固定风险收益/控制/功效失败即结束该分支，'
         '历史数值通过也不跳过时点、容量、126日未来及影子资格。完整账户结果、反思和NAS/MySQL回读后结案。')


def ledger():
    return MySQLResearchLedger('trend_following', workspace=ROOT)


def initialize():
    l = ledger(); s = l.status()['state']; m = deepcopy(l.mandate(s))
    b = m['benchmarks']['deployed']
    b['dependency_modules'] = {'trend_account': next(r for r in b['dependencies'] if Path(r['path']).name == 'trend_account.py')}
    b['dependency_mode'] = 'frozen'
    # Freeze this checkout's shared runtime while preserving scientific fields
    # and stable mainline Base entrypoints and source/account references.
    l.revise({'mandate':m, 'authorization_ref':reference(REPORT/'plan.md'),
              'reason':'User-authorized new bounded round: bind current shared runtime and explicit original Base economic dependency mapping; no scientific field or account changed.'})
    prepare_session(l, resume=True, round_scope=SCOPE)
    write_json(OUT/'mandate-current.json', m)
    print('Current runtime and round scope bound; original Base retained.')


def representative():
    l = ledger(); m = l.mandate(l.status()['state'])
    request = {'mandate':m,'lane':'trend_following','execution':m['execution'],
               'constraints':m['constraints'],'window':WINDOW}
    with session_scope(l):
        prepared = prepare(m['benchmarks']['deployed'], request, ROOT)
        a,t,d = (prepared[k] for k in ('adapter','targets','details'))
        tables = {k:pd.read_parquet(verify_ref(v, ROOT)) for k,v in m['benchmarks']['deployed']['config']['base_accounts']['normal'].items()}
        ident = account_identity(a,t,d,cost=1.,delay=1,withdrawal=False)
        aid = canonical_hash(ident); reference_root = OUT/'representative-reference'
        if not (reference_root/'accounts'/aid/'manifest.json').exists():
            RunStore(reference_root).save_account(aid,tables,ident,{'status':'passed',**a.audit(tables,t,1.)})
        receipt = validate_delivery(lambda:prepared,root=OUT/'representative',reference_root=reference_root,
            reference_account={'account_id':aid,'identity':ident},cost=1.,delay=1,store=l.store,
            bindings={'base_provider':m['benchmarks']['deployed'],'input_refs':[m['data_admission_ref']],
                      'initial_cash':100000.,'boundary':'Original admitted stateful Base, same full window and sources as planned candidate.'})
        record_validation(l,receipt)
        write_json(OUT/'representative-ref.json',receipt)
    print(json.dumps(receipt))


def register():
    l = ledger(); s = l.status()['state']; m = l.mandate(s)
    require(TRIAL not in s['trials'],'Inspect existing trial rather than duplicate registration')
    history = [reference(OUT/n) for n in ['search-511260.json','search-duration.json','search-defensive.json','old-defensive-summary.json']]
    history += [reference(ROOT/'reports/second-pass-v1/items'/n) for n in ['T42-08.md','T42-12.md']]
    history += [reference(ROOT/'reports/trend-risk-recent-v1/README.md'),reference(ROOT/'reports/trend-history-capital-v1/final-review.md'),reference(REPORT/'plan.md')]
    app = ('Variant of existing crossasset absolute trend, not an independent new mechanism. T42-08/12 funding/valuation confirmation and static defensive overlays remain closed. '
           'Use actual already-admitted 100k bond transports to extend the whole portfolio; original seven-asset trend, no-trend nine-asset and cash directly falsify the contribution. '
           'Historical coverage incomplete (40 of42 external originals), no new OOS or novelty claim.')
    mech = 'Slow absolute trend across economically different equity and commodity exposures with a fixed ex ante risk budget'
    difference = 'Add two admitted sovereign-bond ETF transports to the unchanged whole-account 252/63/20 absolute trend formula; direct parent7 control isolates added tradable exposure.'
    bridge = reference(MAIN/'tools/trend_provider.py'); account = m['benchmarks']['deployed']['config']['account_code_ref']
    provider = {'entrypoint':reference(MAIN/'tools/trend_crossasset_momentum.py'),'function':'prepare',
        'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'arm':'trend'},
        'dependencies':[bridge,account], 'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
    controls = {}
    for name,arm,symbols in [('no_trend','no_trend',SYMBOLS),('parent7','trend',PARENT_SYMBOLS),('cash','cash',SYMBOLS)]:
        controls[name]=deepcopy(provider);controls[name]['config'].update(arm=arm,symbols=symbols)
    card = {'classification':'variant','history_refs':history,'history_application':app,'mechanism_difference':difference,
        'data_availability':{'status':'available_before_design','refs':[reference(OUT/'source-before-design.json'),m['data_admission_ref']]},
        'matched_controls':'Actual deployed Base, seven-asset parent trend, nine-asset no-trend, cash; all three original execution paths, same complete cohort and100k empty start.',
        'observations':{'window':WINDOW,'sample':'exposed historical, not OOS','sources_before_design':True},
        'active_risk_assumptions':'Original4.5% ex ante risk cap; realized Base volatility/drawdown/ES criteria unchanged; bonds may have zero trades when targets are below100 shares.',
        'effect_threshold':m['criteria']['min_annual_return_gap'],'power_method':m['development_power_method'],
        'falsifier':'Any fixed return/risk/control/power criterion failure rejects replacement; no parameter tuning after results.',
        'stop_condition':'Complete the one economically motivated basket extension plus all controls and three execution paths; retain Base unless every original qualification is supported.'}
    reopening = {'parent_mechanism':'trend-crossasset-absolute-risk','reason':difference,'evidence_refs':[reference(OUT/'source-before-design.json'),reference(REPORT/'plan.md')]}
    l.direction({'direction_id':DIRECTION,'mechanism':mech,'difference':difference,
        'scope':{'assets':SYMBOLS,'holding_sessions':20,'max_gross':.75,'tushare_points':8000},'data_status':'available',
        'first_falsifier':card['falsifier'],'priority_reason':'A bounded executable exposure branch left unused by the original7-asset capital comparison; no external source work needed.',
        'memory_query':'duration defensive crossasset','memory_application':app,'classification':'variant','history_refs':history,'reopening':reopening})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':'User new round and verified pre-design sources support the frozen bond-inclusive variant.','next_action':'Run15 fixed role/path accounts and original evaluator; review every result.'})
    e = {'item_id':'T45-BOND-INCLUSIVE','lane':'trend_following','round_number':s['last_round']+1,
        'mechanism':mech,'hypothesis':'Direct sovereign-bond trend exposure may improve net utility of the whole crossasset cash account beyond its seven-asset parent and no-trend control.',
        'falsifier':card['falsifier'],'formula':'Original crossasset252/63/20 inverse-volatility capped18.75pct target and4.5pct covariance risk formula, with511010.SH and511260.SH added to original7ETF universe; cash remains unallocated.',
        'formula_key':'trend:crossasset_absolute252_bondinclusive9_100k_v1','sources':tuple(provider['config']['admission_ref']['sha256'] for _ in [0]),
        'timing':'T close; next raw open, doubled slippage and T+2 stress; historical revisions, not certified first vintage.',
        'universe':','.join(SYMBOLS),'comparison':card['matched_controls'],'historical_delta':difference,'holding_sessions':20,
        'minimum_effect':.01,'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
    p = {'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'replay','stage':'candidate_evaluation','window':WINDOW,
        'expected':e['hypothesis'],'falsifier':card['falsifier'],'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':536870912},
        'memory_application':app,'experiment':e,'candidate':provider,'controls':controls,'selection_card':card,
        'data_refs':[m['data_admission_ref'],reference(OUT/'source-before-design.json'),reference(REPORT/'plan.md'),reference(__file__)]}
    write_json(OUT/'plan.json',p); l.plan(p)
    write_json(OUT/'registered-trial.json',l.status()['state']['trials'][TRIAL])
    print('Registered '+TRIAL+' before targets and candidate returns.')


def execute():
    l=ledger()
    with session_scope(l):
        result=run_trial(l,TRIAL,owner='round4-trend-independent')
        write_json(OUT/'run-result.json',result)
    print(json.dumps(result,ensure_ascii=False))


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute'])
    globals()[p.parse_args().action]()
