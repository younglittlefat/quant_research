"""Admit the restored historical EMN research Base only after real delivery."""
from pathlib import Path
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import validate_mandate
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity import session
from provider import prepare,WINDOW,BASE_ID


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/research-sessions/round6-emn'
LANE = 'equity_market_neutral'


def main():
    store = CentralStore()
    request = read_json(OUT/'base-reconstruction-request.json')
    prepared = prepare(request)
    prepared['adapter'].preflight(prepared['targets'],prepared['details'])
    known = read_json(OUT/'base-account-result-v3.json')
    representative = validate_delivery(lambda:prepared,root=OUT/'representative-v2',
        reference_root=OUT/'base-account-v3',reference_account=known,cost=1.,delay=1,store=store,
        bindings={'scope':'EMN42 exact frozen targets, native one-million cash account; not old continuous NAV parity',
                  'provider':session.reference(Path(__file__).with_name('provider.py')),
                  'snapshot':session.reference(Path(request['config']['snapshot_root'])/'stocks/manifest.json'),
                  'reference_account':session.reference(OUT/'base-account-result-v3.json')})
    write_json(OUT/'representative-ref.json',representative)
    provider = {'entrypoint':session.reference(Path(__file__).with_name('provider.py')),'function':'prepare',
                'dependencies':[],'config':request['config'],'strategy_id':BASE_ID,
                'reference_refs':[session.reference(OUT/'20260713_equity_market_neutral_iter42_exact_execution_base.json'),
                                  session.reference(OUT/'20260629_equity_market_neutral_iter48_source_gate.json'),
                                  representative]}
    mandate = {'lane':LANE,'purpose':'research','target':'research_base',
        'objective':'Compare five distinct exploratory candidates against exact historical EMN42-B1 targets under the native one-million CNY cash model; complete all accounts/reviews, no deployment.',
        'benchmarks':{'research_base':provider},
        'constraints':{'assets':prepared['adapter'].market.codes,'holding_sessions':[20,20],'max_gross':1.,
            'tushare_points':8000,'window':WINDOW,'model_boundary':'long-only residual stock selection, not actual shorting; original frontier targets retained across all boards; conditional retained-vintage research only'},
        'execution':{'initial_cash':1_000_000,'cost_multiple':1.,'stress_cost_multiple':2.,'delay_sessions':1,'stress_delay_sessions':2,
            'description':'Raw next-session opening cash replay, 50 physical slots, STAR min200/step1/market50000 ceiling, other100; original 10bps commission min5 and dated tax; ADV20 cap1%; no withdrawal.',
            'execution_units':'a_share_board_v1','slot_limit':50,'account_window':WINDOW,'withdrawal':False},
        'criteria':{'min_annual_return_gap':.01,'min_sharpe_gap':.1,'max_volatility_increment':0.,'max_drawdown_increment':0.,'min_stress_return_gap':0.,
            'maximum_industry_weight':.15,'maximum_paired_beta_gap':.1,'maximum_conditional_log_cap_gap':.5,'maximum_fill_adv_fraction':.010001,
            'deployment_allowed':False},
        'statistics':{'block_sessions':20,'bootstrap_draws':2000,'min_sessions':501,'max_confirmations':1,'alpha':.05,'seed':731,
            'sample_policy':'All 2024-03-26 through 2026-04-21 observations have been exposed by EMN42 and later studies. No fresh confirmation; retain previous 15 exact-design closures and all unknown historical usage.'},
        'budget':{k:None for k in ['trials','attempts','seconds','data_calls','storage_bytes']},
        'history_note':'177 registered legacy runs; bounded search has two missing external documents. Existing 15 published E53 closures remain closed. EMN42 frontier role is a historical research comparator, never deployed/champion. Old continuous-weight adjusted-open NAV is not this funded-account result.',
        'requirements_ref':session.reference(ROOT/'docs/research-efficiency-round6-requirements.md')}
    validate_mandate(mandate,ROOT)
    write_json(OUT/'mandate.json',mandate)
    ready = {'contract_valid':True,'targets_read':True,'actual_base_preflight_passed':True,
             'representative_ref':representative,'ready':True,'base_restoration_counts_as_candidate':False,
             'account_count_before_initialization':2}
    write_json(OUT/'onboarding-readiness.json',ready)
    ledger = MySQLResearchLedger(LANE,workspace=ROOT,store=store)
    with store.connection() as connection,connection.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM '+store.prefix+'event WHERE stream_key=%s',('lane:'+LANE,))
        count = cursor.fetchone()[0]
    if count == 0:
        ledger.create(mandate)
    else:
        raise RuntimeError('EMN ledger no longer empty; inspect and continue rather than create')
    task = session.prepare_session(ledger,goal='Round6 EMN acceptance: five different complete same-cohort candidate comparisons and 100% economic reviews against restored EMN42 research Base',
        round_scope='Five predeclared distinct annual operating-change signals, from actual retained v3 financial inputs, against unmodified EMN42-B1 and industry/size/beta matched controls; normal/cost/T+2 plus reverse; 501 sessions, one million independently funded; N>=5 and R=M; qualification failures preserved, no deployment.')
    session.record_validation(ledger,representative)
    write_json(OUT/'task.json',task)
    write_json(OUT/'handoff-after-init.json',ledger.handoff(compact=True))
    print(json.dumps({'ready':ready,'task':task},ensure_ascii=False,default=str))


if __name__ == '__main__':
    main()
