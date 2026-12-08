"""Measure signed-target sensitivity to collapsing the two backfilled SW energy sectors."""
from collections import defaultdict
from importlib import import_module
from unittest.mock import patch

from quant_research_backtest_service import dividend_first_round as mixed
from quant_research_signal_runtime import dividend_features as features
from spiral_full_reaudit import DividendBatch, archive_root, np, pd, write
from spiral_dividend_books import SLUGS

OBSERVERS = {
 'a':'search.SearchFormations','b':'broader.BroaderFormations','c':'sector.SectorFormations',
 'd':'income_risk.IncomeRiskFormations','f':'challenger.ChallengerFormations',
 'g':'competition.DividendCompetitionFormations','h':'calendar_income.DividendCalendarIncomeFormations',
 'i':'sector_leadership.DividendSectorLeadershipFormations','j':'intramonth.DividendIntramonthFormations',
 'k':'capital_quality.DividendCapitalQualityFormations','l':'relative_value.DividendRelativeValueFormations',
 'm':'profit_leader.DividendProfitLeaderFormations','n':'leader_confirmation.DividendLeaderConfirmationFormations',
 'o':'index_income.DividendIndexIncomeFormations','p':'sleeve_leadership.DividendSleeveLeadershipFormations',
 'q':'growth_budget.DividendGrowthBudgetFormations','r':'trend_diversification.DividendTrendDiversificationFormations',
 't':'core_risk_budget.DividendCoreRiskBudgetFormations','u':'cash_coverage.DividendCashCoverageFormations',
 'v':'defensive_diversification.DividendDefensiveDiversificationFormations',
 'x':'frontier.DividendFrontierFormations','y':'frontier_y.DividendFrontierYFormations',
 'z':'frontier_z.DividendFrontierZFormations'}
CUTOFF='20210730'


def monthly_panels(raw, stock, fund, intervention=None):
    records=[]
    original=features._interval_sectors
    class Stop(Exception):
        pass
    def sectors(table,day):
        if day>=CUTOFF:
            raise Stop()
        mapping=original(table,day)
        if intervention=='taxonomy':
            mapping={k:('采掘' if v in ('煤炭','石油石化') else v) for k,v in mapping.items()}
        elif intervention=='bank-label':
            mapping={k:('未提供银行标签' if v=='银行' else v) for k,v in mapping.items()}
        elif intervention=='permuted-membership':
            codes=sorted(mapping)
            mapping={k:mapping[codes[(i+1)%len(codes)]] for i,k in enumerate(codes)}
        return mapping
    def collect(day,sp,financial,targets):
        records.append((day,sp.copy(),financial,targets))
    with patch.object(features,'_interval_sectors',sectors):
        try:
            features.build(raw,stock,fund,observe=collect,reproduce_legacy_taxonomy=True)
        except Stop:
            pass
    return records


def series(frame,role):
    x=frame[frame.role.eq(role)].copy()
    x['formation_date']=pd.to_datetime(x.formation_date)
    return x.set_index(['formation_date','ts_code']).sort_index()[['target_weight','priority']]


def run(intervention='taxonomy'):
    groups=defaultdict(list)
    for slug in SLUGS:
        if slug not in ('m','n'):
            b=DividendBatch(slug)
            groups[b.execution['input_zip_sha256']].append((slug,b))
    out=archive_root()/'quant_research/tests/spiral-full-reaudit-20261208'/intervention
    for batches in groups.values():
        if all((out/(slug+'.json')).exists() for slug,_ in batches):
            continue
        b=batches[0][1]
        sources={k:b.execution[k] for k in ('input_zip_sha256','packet_sha256')}
        with mixed.inputs(b.store,sources,approved=tuple(sources.values())) as root:
            raw=root/'input'
            stock,fund=features.normalize_events(raw)
            panels=[monthly_panels(raw,stock,fund,c) for c in (None,intervention)]
            for slug,b in batches:
                path=out/(slug+'.json')
                if path.exists():
                    continue
                if intervention=='bank-label' and slug not in ('d','f','g','h','j','k','l','o'):
                    continue
                mod,cls=OBSERVERS[slug[0]].split('.')
                factory=getattr(import_module('quant_research_signal_runtime.dividend_'+mod+'_features'),cls)
                streams=[]
                failure=None
                for variant,panel in enumerate(panels):
                    observer=factory(raw,stock,fund)
                    for args in panel:
                        try:
                            observer.observe(*args)
                        except (FileNotFoundError, ValueError, KeyError) as exc:
                            if not variant:
                                raise
                            failure=dict(day=args[0],reason=type(exc).__name__,detail=(
                                str(exc.filename).split('\\')[-1] if isinstance(exc,FileNotFoundError) else str(exc)))
                            break
                    streams.append(observer.targets())
                by_role={}
                for role in [*b.results,*('control_'+name for name in b.results)]:
                    baseline=series(streams[0],role)
                    frozen=series(b.formation,role)
                    dates=baseline.index.get_level_values(0)
                    pd.testing.assert_frame_equal(baseline,frozen.loc[:dates.max()],check_exact=True,check_dtype=False)
                    changed=series(streams[1],role)
                    if failure:
                        end=pd.Timestamp(failure['day'])
                        baseline=baseline.loc[baseline.index.get_level_values(0)<end]
                        changed=changed.loc[changed.index.get_level_values(0)<end]
                    a,c=baseline.align(changed,join='outer',axis=0)
                    hit=(~np.isclose(a.target_weight.fillna(0).astype(float),c.target_weight.fillna(0).astype(float),rtol=0,atol=1e-14)
                         | (a.priority.fillna(-1)!=c.priority.fillna(-1)))
                    hit_keys=hit.index[hit]
                    ordered=b.table(role,'orders')
                    real=ordered[ordered.fill_quantity.ne(0)]
                    trades=pd.MultiIndex.from_frame(real[['formation','ts_code']]).isin(hit_keys)
                    by_role[role]=dict(changed_formation_dates=sorted(set(hit_keys.get_level_values(0).strftime('%Y-%m-%d'))),
                        changed_formation_months=int(hit_keys.get_level_values(0).to_period('M').nunique()),
                        fills_on_changed_targets=int(trades.sum()),matched_original_targets=len(baseline),
                        tested_months=int(baseline.index.get_level_values(0).to_period('M').nunique()),
                        incomplete=failure)
                write(path,by_role)
                print(slug, [by_role[r]['changed_formation_months'] for r in b.results],failure,flush=True)


if __name__=='__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else 'taxonomy')

