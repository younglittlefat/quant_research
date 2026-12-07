"""Summarize verified Rust ablations and the original historical search."""
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.core import lookahead_diagnostics as diag
from quant_research.core.evaluation import metrics
from quant_research.core.live_selection import nomination_decision_v2
from quant_research.core.asof import declared_universe_metadata
from quant_research.core.visibility import prior_results_visible
from quant_research.adapters.central import CentralStore
from quant_research_signal_runtime.trend_spiral import MECHANISMS
from quant_research.lanes.conformance import u6_ticker_rename_blind_test, u7_calendar_shift_blind_test
from quant_research_signals.trend_growth import prepare_growth_state
from quant_research_signals.trend_industrial_risk_allocation import _reserve_industrial_commodity_only

from ts88_09_debiased_audit import (
    COHORTS, OUTPUT, R88, REPO, ROLES, frozen_market, historical, put, read, round_folder, table, target)
from test_ts88_09_debiased_rules import blind_checks, rename, shift
from ts88_09_debiased_rules import form

MAIN = 'candidate_09'
PARENT = 'r87_commodity_jump_cash'
DEEP = 'held_hedge_deep_loss'
LIVE = ('family_mix','t43')
EXISTING = (MAIN,PARENT,'candidate_08',DEEP,'incumbent','fixed_reference','trend58',*LIVE)
DEST = REPO/'reports/trend-ts88-09-debiased-20261207'


def returns(receipt, role, scenario='normal'):
    frame = table(receipt,role,'daily_equity',scenario)
    return pd.Series(frame.daily_return.to_numpy(),index=pd.DatetimeIndex(frame.trade_date))


def receipt_id(receipt):
    return dict(environment=receipt['scope'],run_id=receipt['run_id'],trial_id=receipt['trial_id'],
                archive_sha256=receipt['artifact']['sha256'],build_sha256=receipt['build_sha256'],
                verified_accounts=receipt['verified_accounts'])


def history_c5():
    # Use formation targets on the registered decision clock. The stateful live Base has
    # its own daily clock; retain it separately and use its real returns in the panel.
    series, frames, stateful, seen = {}, {}, {}, {}
    first_role, promoted, inventory, refs = {}, set(), {}, {}
    candidates = 0
    anchor = returns(historical(88,'continuous'),MAIN).index
    for n in range(63,89):
        receipt = historical(n,'continuous')
        folder = round_folder(n)
        source = read(folder/'service-transport-v1.json')['plan_refs']['continuous']
        plan = read(Path(source['path']))['execution']
        expected = plan.get('source_execution',plan)['definition_ref']['sha256']
        definition, = [read(p) for p in folder.glob('definition*.json') if sha256(p.read_bytes()).hexdigest()==expected]
        candidate_roles = set(definition['candidates'].values())
        refs[str(n)] = receipt_id(receipt)
        inventory[str(n)] = {}
        for a in receipt['accounts']:
            if a['scenario']!='normal':
                continue
            role = a['role']
            mechanism = definition['roles'][role]['mechanism']
            ret = returns(receipt,role)
            if not ret.index.equals(anchor):
                raise ValueError(f'Inconsistent historical return window R{n}/{role}')
            candidates += role in candidate_roles
            initial_round, started_as_control = first_role.setdefault(mechanism,(n,role not in candidate_roles))
            if started_as_control and n>initial_round and (role in candidate_roles or role in ('incumbent','fixed_reference')):
                promoted.add(mechanism)
            if mechanism in ('trend_macro_cyclical_price','trend_commodity_jump_cash_control'):
                promoted.add(mechanism)
            # Retain distinct realized behaviors/fee treatments until target deduplication.
            ret_hash = sha256(ret.to_numpy().tobytes()).hexdigest()
            source_table = ('targets.parquet' if role=='family_mix' else role+'-targets.parquet')
            hashes = {t['name']:t['sha256'] for t in a['tables']}
            identity = mechanism,ret_hash,hashes.get(source_table,hashes['targets.parquet'])
            identifier = seen.get(identity)
            if identifier is None:
                identifier = f'R{n}/{role}'
                seen[identity] = identifier
                series[identifier] = ret
                if role=='family_mix':
                    stateful[identifier] = mechanism
                else:
                    labels = {t['name'] for t in a['tables']}
                    if role+'-targets.parquet' in labels:
                        weights = target(receipt,role)
                    else:
                        t = table(receipt,role,'targets')
                        weights = t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.)
                        weights.index = pd.DatetimeIndex(weights.index)
                    frames[identifier] = weights.reindex(anchor[:-1:20],fill_value=0.)
            inventory[str(n)][role] = dict(mechanism=mechanism,series=identifier)
    # Exactly one identity retained per promoted mechanism even if it also had older costs.
    forced = {next(i for (m,_,_),i in seen.items() if m==p) for p in promoted}
    counted = diag.deduplicate_behaviors(frames,promoted_controls=forced-set(stateful))
    clusters = counted['clusters']
    if stateful:
        clusters[next(reversed(stateful))] = list(stateful)
    target_id = inventory['88'][MAIN]['series']
    # Prefer the current 25 bps observation when a behavior appears in several cost regimes.
    keys = [target_id if target_id in group else max(group,key=lambda k:int(k.split('/')[0][1:]))
            for group in clusters.values()]
    nonconstant = [k for k in keys if series[k].std()>1e-15]
    score = diag.c5_multiple_testing(pd.DataFrame({k:series[k] for k in nonconstant}),target_id,
                                     effective_n=len(keys))
    score.update(representatives=keys,constant_columns_counted_only=sorted(set(keys)-set(nonconstant)),
                 clusters=clusters, promoted_controls=sorted(promoted), inventory=inventory,
                 verified_rounds=refs, formal_candidates=candidates, role_occurrences=sum(map(len,inventory.values())),
                 benchmark='cash (zero return)',weight_clock='84 scheduled formation closes; native family_mix separate')
    put(OUTPUT/'history-c5.json',score)
    return score


def books(receipt, role):
    a = table(receipt,role,'daily_account').set_index('trade_date')
    a.index = pd.DatetimeIndex(a.index)
    pos = table(receipt,role,'positions')
    fills = table(receipt,role,'fills')
    actions = table(receipt,role,'corporate_actions')
    def panel(frame,field):
        p = frame.pivot_table(index='trade_date',columns='ts_code',values=field,aggfunc='sum')
        p.index = pd.DatetimeIndex(p.index)
        return p.reindex(a.index).fillna(0.)
    value = panel(pos,'market_value')
    np.testing.assert_allclose(value.sum(axis=1),a.market_value,atol=1e-7,rtol=0)
    price = value.diff().fillna(value).subtract(panel(fills,'fill_notional'),fill_value=0)
    payouts = panel(actions,'cash_paid').add(panel(actions,'receivable_delta'),fill_value=0)
    fees = panel(fills,'cost')
    pnl = price.add(payouts,fill_value=0).subtract(fees,fill_value=0)
    w = pd.DataFrame(dict(ending_wealth=a.reported_nav,prior_wealth=a.reported_nav.shift().fillna(100000.),
                          fees=fees.sum(axis=1),etf_distribution=payouts.sum(axis=1),price_pnl=price.sum(axis=1)))
    np.testing.assert_allclose(pnl.sum(axis=1),w.ending_wealth-w.prior_wealth,atol=1e-7,rtol=0)
    asset = pnl.sum().to_dict()
    years = pnl.sum(axis=1).groupby(pnl.index.year).sum().to_dict()
    c2 = diag.c2_concentration(asset,years)
    c2.update(instrument_pnl=asset,year_pnl=years,net_pnl=float(pnl.to_numpy().sum()))
    return c2,diag.c9_cashflow_conservation(w),float((value.sum(axis=1)/a.reported_nav).mean())


def blind_bypass(view):
    # Run the production policy body directly, past the named-universe adapter.
    # Single-ID permutations isolate the first failed lookup for each targeted leg.
    from copy import deepcopy
    findings = {}
    for code in ('159980.SZ','159981.SZ','512400.SH'):
        renamed = rename(deepcopy(view),{code:'blind_subject'})
        state = prepare_growth_state(renamed)
        state.update(groups=renamed['industry_groups'],returns=np.log(state['prices']/state['prices'].shift(1)))
        for day in view['decision_dates']:
            try:
                _reserve_industrial_commodity_only(state,day)
            except KeyError as exc:
                if code not in str(exc):
                    raise
                findings[code] = dict(first_failure=day.date().isoformat(),error=str(exc))
                break
        assert code in findings
    return findings


def evidence_c10(receipts):
    # S&P halt correction is explicitly pinned by the R88 growth-source amendment.
    # Check the consumed frozen quote for every funded role and actual positions on that day.
    day, code = '2026-09-23','513500.SH'
    old = next((R88/'order-formation/continuous').glob('form-*/formed'))
    cache, books_ = {}, []
    for group, receipt in receipts.items():
        if group=='r86':
            continue
        spec = old/'spec.json' if group=='r88' else OUTPUT/'ladder/continuous/spec.json'
        needed = {a['role']:a for a in read(spec)['accounts'] if a['scenario']=='normal'}
        for a in receipt['accounts']:
            if a['scenario']!='normal':
                continue
            role = a['role']
            row = needed[role]
            path = spec.parent/row['input_file']
            digest = row['input_sha256']
            if digest not in cache:
                raw = path.read_bytes()
                assert sha256(raw).hexdigest()==digest
                quote = json.loads(raw)['account']['quotes'][day].get(code)
                cache[digest] = bool(quote and quote['opening_halt'] and quote['valuation_only'])
            p = table(receipt,role,'positions')
            held = p[p.trade_date.astype(str).eq(day)&(p.position_before.ne(0)|p.position_after.ne(0))]
            books_.append(dict(role=group+'/'+role,held_instruments={day:held.ts_code.tolist()},
                               rerun_after_adjudication=cache[digest]))
    row = diag.c10_data_adjudication_symmetry([dict(affected_instruments=[code],affected_dates=[day])],books_)
    return {**row,'reviewed_roles':len(books_),'audited_correction':[day,code],
            'limitation':'Coverage applies to the documented opening-halt amendment.'}


def main():
    flow = {c: {'r88': historical(88,c),'r86': historical(86,c),
                'ladder': read(OUTPUT/'ladder'/c/'verified.json')} for c in COHORTS}
    diagnostics_runs = {k:read(OUTPUT/k/'continuous/verified.json') for k in ('jump','jumptrim','trim','jitter')}
    receipts = {k:{c:receipt_id(group[k]) for c,group in flow.items()} for k in flow['continuous']}
    receipts.update({k:receipt_id(v) for k,v in diagnostics_runs.items()})
    roles = [*EXISTING,*ROLES,'TS86-05','cash','passive']
    def book_ref(role,cohort='continuous'):
        group = 'ladder' if role in ROLES else 'r86' if role=='TS86-05' else 'r88'
        return flow[cohort][group], 'candidate_05' if role=='TS86-05' else role
    normal = {r:returns(*book_ref(r)) for r in roles}
    cells = {r:{c:{s:metrics(returns(*book_ref(r,c),s)) for s in ('normal','cost','delay')}
                for c in COHORTS} for r in roles}
    ladder = {}
    for r in roles:
        annual = [cells[r][c]['normal'] for c in COHORTS[1:]]
        ladder[r] = {**cells[r]['continuous'],'annual_weighted':sum(m['annual_return']*m['sessions'] for m in annual)/
                     sum(m['sessions'] for m in annual)}
    events = {}
    for k,receipt in diagnostics_runs.items():
        baseline = MAIN if k!='jump' else PARENT
        key = ladder[baseline]['normal']
        events[k] = {}
        for a in receipt['accounts']:
            m = metrics(returns(receipt,a['role']))
            events[k][a['role']] = {**m,'total_return_drop':key['total_return']-m['total_return'],
                                    'annual_return_drop':key['annual_return']-m['annual_return']}
    hist = read(OUTPUT/'history-c5.json') if (OUTPUT/'history-c5.json').exists() else history_c5()
    history_brief = {k:v for k,v in hist.items() if k not in ('inventory','clusters','verified_rounds','representatives')}
    hist_panel = {}
    historical_receipts = {f'R{n}':read(OUTPUT/f'verified/R{n}-continuous.json') for n in range(63,89)}
    for key in hist['representatives']:
        if key in hist['constant_columns_counted_only']:
            continue
        n,r = key.split('/')
        hist_panel[key] = returns(historical_receipts[n],r)
    # C5 for the clean rules uses the same historical panel plus these post-hoc definitions.
    observed_weights = {r:pd.read_parquet(OUTPUT/'ladder/continuous'/(r+'.parquet')).iloc[:-1:20] for r in ROLES}
    # Preserve the historical complete-link clusters and promoted identities. Test
    # each new definition against every member before joining an existing cluster.
    groups = {rep:members.copy() for rep,members in zip(hist['representatives'],hist['clusters'].values())}
    @lru_cache(None)
    def saved_weights(key):
        if key in observed_weights:
            return observed_weights[key]
        n,role = key.split('/')
        return target(historical_receipts[n],role).iloc[:-1:20]
    for role,weights_new in observed_weights.items():
        for rep,members in groups.items():
            if rep.endswith('/family_mix'):
                continue
            if all(diag.deduplicate_behaviors({'old':saved_weights(member),'new':weights_new})['effective_n']==1
                   for member in members):
                members.append(role)
                break
        else:
            groups[role] = [role]
    extras = {}
    for r in ROLES:
        selected = [r if r in members else k for k,members in groups.items()]
        cols = {k:v for k,v in {**hist_panel,**{r:normal[r] for r in ROLES}}.items() if k in selected}
        extras[r] = diag.c5_multiple_testing(pd.DataFrame(cols),r,effective_n=len(selected))
    window = dict(start='2020-01-02',end='2026-12-02',sessions=len(normal[MAIN]))
    book_checks = {r:books(*book_ref(r)) for r in roles}
    adjudication = evidence_c10(flow['continuous'])
    all_dates = normal[MAIN].index
    decision_dates = all_dates[:-1:20]

    def weights(role):
        if role in ROLES:
            return pd.read_parquet(OUTPUT/'ladder/continuous'/(role+'.parquet'))
        rec,internal = book_ref(role)
        if role=='family_mix':
            t = table(rec,internal,'targets')
            w = t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.)
            w.index = pd.DatetimeIndex(w.index)
            return w.reindex(all_dates).fillna(0.)
        return target(rec,internal)

    def census(child, parent):
        calendar = all_dates[:-1] if child=='family_mix' else decision_dates
        a,b = weights(child).loc[calendar],weights(parent).loc[calendar]
        a,b = a.align(b,axis=1,fill_value=0.)
        changed = calendar[a.ne(b).any(axis=1)]
        effective = all_dates[all_dates.get_indexer(calendar)+1]
        a.index = b.index = effective
        jitter = {k:returns(diagnostics_runs['jitter'],k) for k in events['jitter']} if child==MAIN else None
        row = diag.c1_trigger_census(normal[child],normal[parent],candidate_weights=a,baseline_weights=b,
                                     parameter_jitter=jitter)
        return {**row,'changed_formations':changed.strftime('%Y-%m-%d').tolist(),
                'formation_count':len(calendar),'changed_formation_count':len(changed)}

    raw_c1 = {'industrial_trim':census(MAIN,PARENT),'commodity_jump':census(PARENT,DEEP)}
    parents = {MAIN:PARENT,PARENT:DEEP,ROLES[0]:DEEP,ROLES[1]:DEEP,ROLES[2]:ROLES[3],ROLES[3]:'cash',
               'family_mix':'cash','t43':'cash'}
    lineage = [dict(name='TS82-05',affected_instruments=['159980.SZ','512400.SH']),
               dict(name='TS85-09',affected_instruments=['512400.SH']),
               dict(name='TS87-06 cash control',affected_instruments=['159980.SZ','159981.SZ']),
               dict(name='TS88-09',affected_instruments=['159980.SZ','159981.SZ'])]
    depths = {MAIN:4,PARENT:3,ROLES[0]:2,ROLES[1]:1,ROLES[2]:0,ROLES[3]:0}
    c8 = {}
    checks = {}
    for r,parent in parents.items():
        diag.validate_window(normal[r],**window)
        asset,wealth,exposure = book_checks[r]
        c8[r] = {}
        exposure_bases = [parent,DEEP] if r==MAIN else ['passive'] if parent=='cash' else [parent]
        for p in exposure_bases:
            if book_checks[p][2] > 0:
                d = diag.c8_equal_exposure_derisk(normal[p],normal[r],exposure,book_checks[p][2])
                d.update(candidate_exposure=exposure,parent_exposure=book_checks[p][2],
                         mix_annual_return=(1+d['mix_total_return'])**(252/len(normal[r]))-1)
                c8[r][p] = d
        controls = [PARENT,'candidate_08','incumbent','fixed_reference','trend58'] if r==MAIN else [parent,*LIVE]
        controls = [p for p in controls if p!=r]
        if r in (*LIVE,PARENT):
            # Locate the stateful live return stream or the retained near-identity.
            key = hist['inventory']['88'][r]['series']
            c5_frame = pd.DataFrame(hist_panel)
            same = [k for k in c5_frame if np.array_equal(c5_frame[k],normal[r])]
            if same:
                c5 = diag.c5_multiple_testing(c5_frame,same[0],effective_n=hist['effective_n'])
            else:
                c5 = diag.c5_multiple_testing(c5_frame.assign(live=normal[r]),'live',effective_n=hist['effective_n']+1)
        else:
            c5 = extras.get(r,history_brief)
        flags = {'C1':census(r,parent),'C2':asset,
                 'C4':diag.c4_placebo_comparison(ladder[r]['normal'],{p:ladder[p]['normal'] for p in controls}),
                 'C5':c5,'C6':diag.c6_patch_depth(lineage[:depths[r]]) if r in depths else {'status':'unverified'},
                 'C7':diag.c7_prospective_shrinkage([]),
                 'C8':next(iter(c8[r].values()),{'status':'unverified','reason':'zero-risk cash comparator'}),
                 'C9':wealth,'C10':adjudication}
        if r==MAIN:
            flags['C1']['upstream_jump'] = raw_c1['commodity_jump']
            flags['C1']['exact_loeo_groups'] = ['jump','jumptrim','trim']
        checks[r] = {'flags':flags,'comparisons':{}}
        for p in ('incumbent',*LIVE):
            if r==p:
                continue
            pair = lambda s:{'candidate':ladder[r][s],'control':ladder[p][s]}
            c3 = diag.c3_margin_and_stress(normal[r],normal[p],cost_2x=pair('cost'),delay_1d=pair('delay'))
            full = diag.summarize_c1_to_c10({**flags,'C3':c3},**window)
            verdict = nomination_decision_v2(ladder[r]['normal'],ladder[p]['normal'],
                 diagnostics_2020=full,receipt=book_ref(r)[0],formation_authenticated=False if r in ROLES else None)
            checks[r]['comparisons'][p] = {'C3':c3,'nomination_v2':{k:v for k,v in verdict.items()
                if k!='diagnostic_badges' or (r==MAIN and p in LIVE)},'badge_full_window':verdict['diagnostic_badges']['full_window']}
    view,_,_ = frozen_market()
    blind = blind_checks(view)
    blind[MAIN]['targeted_lookup_probe'] = blind_bypass(view)
    definition = read(R88/'definition-v1.json')
    for r in (PARENT,'candidate_08',DEEP,'incumbent','fixed_reference','trend58','t43','TS86-05'):
        rec, internal = book_ref(r)
        mechanism = (read(round_folder(86)/'definition-v1.json') if r=='TS86-05' else definition)['roles'][internal]['mechanism']
        fn = MECHANISMS[mechanism]
        codes = list(target(rec,internal).columns)
        scoped = {**view,**{k:view[k][codes] for k in ('prices','observed','amount')}}
        formed = next(iter(fn(scoped).targets.values()))
        pd.testing.assert_frame_equal(formed,target(rec,internal),check_names=False,check_freq=False)
        blind[r] = {'U6':u6_ticker_rename_blind_test(fn,scoped,rename),
                    'U7':u7_calendar_shift_blind_test(fn,scoped,shift)}
    first = table(*book_ref(MAIN),'fills').iloc[0].to_dict()
    folder, = (R88/'order-formation/continuous').glob('form-*/formed')
    spec = read(folder/'spec.json')
    base = next(a for a in spec['accounts'] if a['role']==MAIN and a['scenario']=='normal')
    quote = read(folder/base['input_file'])['account']['quotes'][first['formation_date']][first['ts_code']]
    opening = dict(first_order=first,formation_close=quote['close'],reproduced_order_mismatches=0,
                   compared_orders=sum(len(a['orders']) for c in COHORTS for a in
                    read(next((R88/'order-formation'/c).glob('form-*/formed/spec.json')))['accounts'] if a['role']==MAIN),
                   compared_cells=24,clock_switch_available=False)
    cutoff = definition['frozen_at']
    visibility = {}
    for n in (85,88):
        release = Path(read(round_folder(n)/'service-transport-v1.json')['plan_refs']['continuous']['path']).parents[1]
        settings = read(release/'installation.json')
        store = CentralStore(prefix=settings['store_prefix'],archive_root=settings['archive_root'])
        visibility[store.prefix] = prior_results_visible(store,lane='trend_following',freeze_ts=cutoff)
    source = read(R88/'order-formation/formation-source.json')
    formation = {}
    for c in COHORTS:
        folder = OUTPUT/'ladder'/c
        observed = {**view,'sessions':returns(*book_ref(MAIN,c)).index.rename(None)}
        observed['decision_dates'] = observed['sessions'][:-1:20]
        for role in ROLES:
            pd.testing.assert_frame_equal(form(observed,role),pd.read_parquet(folder/(role+'.parquet')),check_freq=False)
        formation[c] = dict(order_definition_sha256=read(folder/'prepared.json')['definition_sha256'],
            spec_sha256=sha256((folder/'spec.json').read_bytes()).hexdigest(),
            target_sha256={role:sha256((folder/(role+'.parquet')).read_bytes()).hexdigest() for role in ROLES})
    output = dict(window=window,source=source['runtime_ref'],parent_definition=source['strategy_ref'],
                  engineering_evidence_root=str(OUTPUT),new_formation=formation,
                  rule_source_sha256=sha256(Path(__file__).with_name('ts88_09_debiased_rules.py').read_bytes()).hexdigest(),
                  original_qualification=book_ref(MAIN)[0]['qualification'],receipts=receipts,ladder=ladder,
                  cells=cells,events=events,C1=raw_c1,C5=hist,C8=c8,diagnostics=checks,
                  U4={**declared_universe_metadata('Base20 / Old95; R88 frozen 29 ETFs','2019-12-31'),
                      'selection_date_basis':'retrospective listing/maturity cutoff; ex-ante roster unavailable',
                      'study_frozen_at':cutoff},
                  blind_tests=blind,opening_clock=opening,lineage=lineage,
                  U17=dict(frozen_at=cutoff,visible_by_queue=visibility))
    put(DEST/'summary.json',output)


if __name__=='__main__':
    main()

