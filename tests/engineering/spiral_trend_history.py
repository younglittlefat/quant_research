"""Bind the original independent annual receipts and measure direct-control edges on frozen targets."""
from functools import lru_cache
import json
import re

from spiral_full_reaudit import (archive_root, diag, lineage_edge, metrics, moved, nomination_decision_v2,
                                 pd, read, sha256, write)
from spiral_trend_books import daily, old, table


def run():
    out = archive_root()/'quant_research/tests/spiral-full-reaudit-20261208'
    rows, annual_refs, history = {}, {}, {}
    for n in range(63,89):
        folder = old.round_folder(n)
        review = read(folder/'numeric-review-v1.json')
        receipt = read(old.OUTPUT/f'verified/R{n}-continuous.json')
        current = read(out/f'trend/R{n}.json')
        digest = next(iter(current.values()))['definition_sha256']
        definition, = [read(p) for p in folder.glob('definition*.json') if sha256(p.read_bytes()).hexdigest()==digest]
        annual_refs[n] = {}
        for cohort, original in review['cohorts'].items():
            ref = original['signed_evaluation_ref']
            data = moved(ref['path']).read_bytes()
            if sha256(data).hexdigest()!=ref['sha256']:
                raise ValueError(ref)
            manifest = json.loads(data)['manifest']
            if cohort=='continuous':
                if manifest['run_id']!=receipt['run_id']:
                    raise ValueError((n,cohort,manifest['run_id']))
                continue
            annual_refs[n][cohort] = dict(envelope=ref,run_id=manifest['run_id'],
                build_sha256=manifest['build_sha256'],archive_sha256=manifest['artifact_ref']['sha256'])
            for key,row in current.items():
                comp = manifest['evaluation']['comparisons'][key]
                a = comp['t43/normal']
                row.setdefault('annual',{})[cohort] = dict(candidate=a['candidate'],t43=a['control'],
                    family_mix=comp['family_mix/normal']['control'] if 'family_mix/normal' in comp else None)
        @lru_cache(None)
        def returns(role):
            return daily(table(receipt,role,'daily_equity'))
        @lru_cache(None)
        def exposure(role):
            a = table(receipt,role,'daily_account')
            return float((a.market_value/a.reported_nav).mean())
        @lru_cache(None)
        def distribution_and_price(role):
            a=table(receipt,role,'daily_account')
            cash=float(a.settlement_cashflow.sum()+a.receivables.iloc[-1])
            price=float(a.market_value.iloc[-1]-a.signed_fill_notional.sum())
            return cash,price
        @lru_cache(None)
        def weights(role):
            t = table(receipt,role,'targets')
            w = t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.)
            w.index=pd.DatetimeIndex(w.index)
            dates=returns(role).index[:-1:20]
            return w.reindex(dates,fill_value=0.)
        nodes={}
        for key,row in current.items():
            role=row['role']
            exp=definition['experiments'][role]
            row['item']=exp['item_id']
            row['U6']['literal_codes_in_frozen_formula']=sorted(set(re.findall(r'\b\d{6}\.(?:SH|SZ)\b',exp['formula'])))
            row['historical_stop_met']=review['candidates'][key]['stop_goal_met']
            row['historical_stop_routes']=review['candidates'][key]['stop_routes']
            flags=row['flags']
            roles=set(definition['roles'])
            direct=[p for p in review['candidates'][key]['direct_controls'] if p in roles]
            if key=='TS88-09':
                direct=list(dict.fromkeys(['r87_commodity_jump_cash',*direct]))
            cash,price=distribution_and_price(role)
            wealth=flags['C9']['wealth']
            if abs(cash-wealth['etf_distribution'])>.01 or abs(price-wealth['price_pnl'])>.01:
                raise ValueError((key,'ETF cash or marked price differs from signed holdings'))
            flags['C9']['etf_cash_with_negative_price_pnl']=cash>0 and price<0
            offsets={}
            for control in dict.fromkeys([*direct[:1],'family_mix']):
                base_cash,base_price=distribution_and_price(control)
                money,move=cash-base_cash,price-base_price
                offsets[control]=dict(cash_gap=money,price_gap_after_slippage=move,
                    cash_increase_offset_by_price=money>.01 and money+move<=0.)
            flags['C9']['relative_etf']=offsets
            if direct:
                prior=direct[0]
                a,b=weights(role),weights(prior)
                r=returns(role)
                labels=r.index[r.index.searchsorted(a.index,side='right')]
                ae,be=a.copy(),b.copy()
                ae.index=be.index=labels
                if 'C1' not in flags:
                    c1=diag.c1_trigger_census(r,returns(prior),candidate_weights=ae,baseline_weights=be)
                    c1.pop('events')
                    flags['C1']={**c1,'comparator':prior}
                row['C8_by_control']={p:dict(**diag.c8_equal_exposure_derisk(returns(p),r,exposure(role),exposure(p)),
                    comparator=p,exposure=exposure(role),parent_exposure=exposure(p)) for p in direct if exposure(p)>0}
                if prior in row['C8_by_control']:
                    flags['C8']=row['C8_by_control'][prior]
                parent=history.get(definition['roles'][prior]['mechanism'],{})
                edge=lineage_edge(a,b,parent,prior)
                if flags['C6']['status']=='unverified':
                    flags['C6']=edge
                else:
                    flags['C6']['observed_comparator_edge']=edge
            nodes[row['mechanism']]=dict(role=key,patch_depth=flags['C6'].get('patch_depth',0))
            for k in range(1,11):
                if k!=3:
                    flags.setdefault(f'C{k}',dict(status='unverified'))
            for peer,comp in row['comparisons'].items():
                r=returns(role)
                d=diag.summarize_c1_to_c10({**flags,'C3':comp['C3']},start=str(r.index[0].date()),
                                           end=str(r.index[-1].date()),sessions=len(r))
                verdict=nomination_decision_v2(metrics(r),metrics(returns(peer)),diagnostics_2020=d,receipt=receipt)
                comp['full_window_diagnostics']=verdict.pop('diagnostic_badges')['full_window']
                comp['nomination_v2']=verdict
            flags['C3']=row['comparisons']['family_mix']['C3']
        history.update(nodes)
        rows.update(current)
        print(n,len(rows),flush=True)
    write(out/'trend-history.json',dict(rows=rows,annual_receipts=annual_refs))


if __name__=='__main__':
    run()
