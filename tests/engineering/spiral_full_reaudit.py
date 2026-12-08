"""Re-audit the 2020 continuous spiral books selected by the central signed-results index."""
import argparse
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core import lookahead_diagnostics as diag
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.core.live_selection import nomination_decision_v2
from quant_research_backtest_service.protocol import receipt_authority, verify_attestation_manifest
from quant_research_signal_runtime.dividend_search_review import registered_study_plan

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'reports/spiral-full-reaudit-20261208'
OLD = Path('//FNOS/backtesting_archive')
LANE = 'a_share_dividend_income'


def archive_root():
    from quant_research_backtest_service.daily import daily_release
    path = Path(read(daily_release() / 'installation.json')['archive_root'])
    return next(p.parent for p in path.parents if p.name == 'quant_research')


def moved(path):
    p = Path(path)
    return archive_root() / p.relative_to(OLD) if p.is_relative_to(OLD) else p


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode())


def checked(path, ref):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != ref['sha256'] or len(raw) != ref['bytes']:
        raise ValueError(f'Archive bytes differ at {path}')
    return raw


def signed_json(ref):
    return json.loads(checked(moved(ref['path']), ref))


@lru_cache(maxsize=128)
def parquet(path, digest, size):
    return pd.read_parquet(BytesIO(checked(path, {'sha256': digest, 'bytes': size})))


class DividendBatch:
    def __init__(self, slug):
        group = ('dividend-advantage-search-20261201' if slug[0] in 'abcd' else
                 'dividend-frontier-20261202' if slug[0] in 'xyz' else 'dividend-active-challenger-20261201')
        self.key = f'{LANE}/dividend-income-20261201/{group}-{slug}/signed-results'
        self.delivery, self.revision = CentralStore(archive_root=archive_root()).get('operational_review', self.key)
        self.results = {}
        for entry in self.delivery['entries']:
            result = signed_json(entry['result_ref'])
            self.results[result['candidate']] = (result, entry)
        result = next(iter(self.results.values()))[0]
        self.store = CentralStore(prefix=result['engineering_prefix'], archive_root=moved(result['engineering_archive']))
        envelope = signed_json(result['signed_envelope'])
        with ZipFile(self.store.resolve(result['operator_release_sha256'])) as bundle:
            release = json.loads(bundle.read('release-manifest.json'))
            plan, self.execution = registered_study_plan(bundle, result['service_trial_id'],
                                                         envelope['manifest']['definition_sha256'])
        self.manifest = verify_attestation_manifest(envelope, receipt_authority(release, self.store),
            environment='engineering', trial_id=plan['trial_id'], task_id=plan['task_id'], lane=LANE,
            definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
            expected_accounts=plan['accounts'], build_sha256=release['build_sha256'], run_id=result['service_run_id'],
            plan_sha256=canonical_hash(plan), audit_version='dividend_search_account_v1')
        if self.manifest['artifact_ref'] != self.delivery['artifact_ref']:
            raise ValueError(self.key)
        self.accounts = {(a['role'], a['scenario']): a for a in self.manifest['accounts'] if a['cohort']=='continuous'}
        self.scores = {(a['role'], a['scenario']): a for a in self.manifest['evaluation']['accounts']
                       if a['cohort']=='continuous'}
        self.formation = self.table(next(iter(self.results)), 'formation')

    def table(self, role, name, scenario='normal'):
        refs = self.accounts[role,scenario]['evidence']
        ref, = (r for r in refs if Path(r['path']).name == name+'.parquet')
        return parquet(self.store.object_path(ref['sha256']), ref['sha256'], ref['bytes'])

    def provenance(self):
        return dict(central_key=self.key, revision=self.revision, run_id=self.manifest['run_id'],
                    build_sha256=self.manifest['build_sha256'], archive_sha256=self.manifest['artifact_ref']['sha256'])


def compare(a, b, flags, stresses, receipt):
    if not a.index.equals(b.index):
        raise ValueError('Different trading calendars')
    c3 = diag.c3_margin_and_stress(a, b, **stresses)
    span = dict(start=a.index[0].date().isoformat(), end=a.index[-1].date().isoformat(), sessions=len(a))
    d = diag.summarize_c1_to_c10({**flags, 'C3': c3}, **span)
    verdict = nomination_decision_v2(metrics(a), metrics(b), diagnostics_2020=d, receipt=receipt)
    verdict.pop('diagnostic_badges')
    return dict(C3=c3, nomination_v2=verdict)


def daily(frame):
    return pd.Series(frame.daily_return.to_numpy(), index=pd.DatetimeIndex(frame.trade_date))


def lineage_edge(candidate, parent, inherited, comparator):
    """C6 on the observed chain of matched controls. Count one intervention per signed edge."""
    a,b = candidate.align(parent,join='outer',axis=1,fill_value=0.)
    different = (a-b).abs().gt(1e-12)
    assets = different.columns[different.any(axis=0)].tolist()
    dates = different.index[different.any(axis=1)]
    edge = {'affected_instruments':assets,'formation_fraction':len(dates)/len(a)}
    increment = diag.c6_patch_depth([edge])['patch_depth'] if len(dates) else 0
    depth = inherited.get('patch_depth',0)+increment
    return dict(status='flagged' if depth>=2 else 'observed',patch_depth=depth,high_patch_depth=depth>=2,
                direct_comparator=comparator,matched_parent=inherited.get('role'),
                changed_assets=assets,changed_formations=len(dates),formation_count=len(a),
                observed_edge_increment=increment,scope='observed matched-control lineage lower bound')


def headline(rows, trend):
    verified=[r for r in rows.values() if r.get('metrics')]
    counts=dict(audited=len(rows),verified_continuous=len(verified),
        hard_lookahead_contaminated=sum(r.get('hard_lookahead_contaminated') is True for r in rows.values()),
        U6_named=sum(r['U6']['hardcoded_identifier'] for r in rows.values()),
        C2_high=sum(r['flags']['C2'].get('high_concentration',False) for r in verified),
        C9_conserved=sum(r['flags']['C9']['status']=='observed' for r in verified))
    counts['C9_cash_offset']=sum(any(v['cash_increase_offset_by_price'] for v in r['flags']['C9'].get('relative_etf',{}).values()) for r in verified)
    counts['C9_absolute_etf_negative']=sum(r['flags']['C9']['etf_cash_with_negative_price_pnl'] for r in verified)
    if trend:
        counts.update(U4_unknown=sum(r['U4']=='universe_coverage_unknown' for r in rows.values()),
                      U6_explicit_formula=sum(bool(r['U6']['literal_codes_in_frozen_formula']) for r in verified),
                      U7_divergent=sum(r['U7']['calendar_divergence'] for r in verified))
    else:
        counts['split_changed']=sum(r['U3_split_probe']['changed_formation_months']>0 for r in rows.values())
    counts['comparisons']={}
    for peer in (('family_mix','t43') if trend else ('base','historical_reference')):
        paired=[r['comparisons'][r['historical_reference_role'] if peer=='historical_reference' else peer] for r in verified]
        counts['comparisons'][peer]=dict(pairs=len(paired),
            inverted=sum('inverted' in x['C3']['stress_status'].values() for x in paired),
            both_inverted=sum(all(v=='inverted' for v in x['C3']['stress_status'].values()) for x in paired),
            within_noise=sum(x['C3']['within_noise_margin'] for x in paired),
            legacy_match=sum(x['nomination_v2']['legacy_performance_match'] for x in paired),
            nomination_qualified=sum(x['nomination_v2']['qualified'] for x in paired))
    counts['qualified']=sum(any(c['nomination_v2']['qualified'] for c in r['comparisons'].values())
                            and not r.get('hard_lookahead_contaminated') for r in verified)
    return counts


def errata(dividend, extras):
    entries=[]
    for key,row in dividend['rows'].items():
        entries.append(dict(lane=LANE,role=key,item=row['item'],result_ref=row['result_ref'],run_id=row['receipt']['run_id'],
            category='formal',taxonomy_route=row['taxonomy_route'],hard_lookahead_status=row['hard_lookahead_status'],
            hard_lookahead_contaminated=row['hard_lookahead_contaminated'],batch=row['batch'],
            split_affected_months=row['U3_split_probe']['changed_formation_months'],
            fills_on_changed_targets=row['U3_split_probe']['fills_on_changed_targets']))
    entries.extend(extras)
    return dict(schema='spiral-lookahead-errata-v1',as_of='2026-12-08',window=['2020-01-02','2026-11-30'],
        authority='append-only operational_review; original deliveries, accounts and historical search inventory retained',
        source='stock_sw_industry_membership_history, SW2021 L1, first publication 2021-07-30',
        scope='entries identify historical source versions; same-run unrelated roles are independent',
        trend=dict(formal=139,U4='universe_coverage_unknown',U6='named_universe_rejected',confirmed_U3=0),
        entries=entries)


def register(manifest):
    path=DEST/'errata.json'
    raw=(json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if path.exists() and path.read_bytes()!=raw:
        raise ValueError('Existing dated erratum has different bytes; append a new edition')
    if not path.exists():
        path.write_bytes(raw)
    digest=sha256(raw).hexdigest()
    store=CentralStore(archive_root=archive_root())
    obj=store.stage_object(path,digest)
    store.register_objects([obj])
    key='spiral-full-reaudit-20261208/errata/'+digest
    body=dict(schema=manifest['schema'],date=manifest['as_of'],manifest=obj,
              entries=len(manifest['entries']),scope=manifest['scope'])
    store.seed('operational_review',key,body)
    retrieved,rev=store.get('operational_review',key)
    stored=store.resolve(digest)
    if retrieved!=body or stored.read_bytes()!=raw:
        raise ValueError('Erratum readback differs')
    return dict(kind='operational_review',key=key,revision=rev,record_table=store.prefix+'record',
                head_table=store.prefix+'head',object=obj,readback_path=str(stored))


def shortlist_readback():
    from ops.live_shortlist import build, contamination_status
    r=build()
    stats={key:(len(r[key]) if isinstance(r[key],list) else r[key]) for key in (
        'verified_comparisons','evaluated_comparisons','performance_matches','eligible',
        'requires_nomination_review','contaminated','historical_errata')}
    stats.update(errors=r['errors'],contaminated_in_eligible=sum(bool(contamination_status(x)) for x in r['eligible']),
                 shortlist_sha256=sha256((ROOT/'ops/live_shortlist.py').read_bytes()).hexdigest())
    write(archive_root()/'quant_research/tests/spiral-full-reaudit-20261208/shortlist.json',stats)


def compile_report():
    from spiral_dividend_books import PROMOTED, wealth
    from spiral_report_tables import render
    from spiral_taxonomy_probe import OBSERVERS
    out=archive_root()/'quant_research/tests/spiral-full-reaudit-20261208'
    trend,dividend=read(out/'trend-history.json'),read(out/'dividend.json')
    historical=read(ROOT/'reports/trend-ts88-09-debiased-20261207/summary.json')
    trend.update(C5=historical['C5'],U17_R88=historical['U17'],U4_R88=historical['U4'])
    extras=[]
    for slug in ('m','n'):
        b=DividendBatch(slug)
        for role,(_,entry) in b.results.items():
            extras.append(dict(lane=LANE,role=role,item=entry['item_id'],result_ref=entry['result_ref'],
                run_id=b.manifest['run_id'],batch=slug,category='earlier_signed_version',
                hard_lookahead_status='contaminated_sw2021_taxonomy',hard_lookahead_contaminated=True))
    dividend['promoted_controls']={}
    for name in sorted(PROMOTED):
        slug,role=name.split('/')
        b=DividendBatch(slug)
        c2,c9=wealth(b,role)
        row=dict(receipt=b.provenance(),metrics=b.scores[role,'normal']['metrics'],C2=c2,C9=c9,
                 split_probe=read(out/'taxonomy'/(slug+'.json'))[role])
        dividend['promoted_controls'][name]=row
        extras.append(dict(lane=LANE,role=role,item=b.results[role.removeprefix('control_')][1]['item_id'].replace(
            '/'+role.removeprefix('control_')+'/', '/'+role+'/'),run_id=b.manifest['run_id'],batch=slug,
            category='promoted_control',computation_id=b.accounts[role,'normal']['computation_id'],
            evidence_result_ref=b.results[role.removeprefix('control_')][1]['result_ref'],
            hard_lookahead_status='contaminated_sw2021_taxonomy',hard_lookahead_contaminated=True))
    for row in dividend['rows'].values():
        extra=read(out/'permuted-membership'/(row['batch']+'.json'))[row['role']]
        failure=extra['incomplete']
        if failure and 'No such file or directory' in failure['reason']:
            extra['incomplete']=dict(day=failure['day'],reason='FileNotFoundError',
                                     detail=failure['reason'].split('\\')[-1].rstrip("'"))
        row['U3_membership_permutation']=extra
        row['U3_frozen_formation_observer']=OBSERVERS[row['batch'][0]]
        flags=row['flags']
        for i in range(1,11):
            flags.setdefault('C'+str(i),dict(status='unverified'))
        base=row.get('historical_reference_role')
        if base:
            flags['C3']=row['comparisons'][base]['C3']
        else:
            flags['C10']={**flags['C10'],'status':'unverified','account_limitation':row['reason']}
        row['nomination_v2']=dict(qualified=False,reasons=['contaminated_sw2021_taxonomy',
            'historical_research_benchmark' if base else 'continuous_account_unavailable'],
            historical_reference_decision=row['comparisons'][base]['nomination_v2'] if base else None)
    for r in trend['rows'].values():
        r['hard_lookahead_status']='no_confirmed_hard_source_lookahead'
        r['hard_lookahead_contaminated']=False
    if (len(trend['rows']),len(dividend['rows']))!=(139,115):
        raise ValueError('Historical candidate inventory changed')
    registration=register(errata(dividend,extras))
    if not (out/'shortlist.json').is_file():
        shortlist_readback()
    result=dict(as_of='2026-12-08',window=['2020-01-02','2026-11-30'],
        headline=dict(trend=headline(trend['rows'],True),dividend=headline(dividend['rows'],False)),
        trend=trend,dividend=dividend,paired_clock=read(DEST/'paired-clock.json'),errata_registration=registration,
        shortlist_readback=read(out/'shortlist.json'))
    for lane in ('trend','dividend'):
        result['headline'][lane]['C5']={k:result[lane]['C5'][k] for k in (
            'effective_n','observed_columns','dsr','pbo','spa_pvalue','n_is_lower_bound')}
    write(DEST/'summary.json',result)
    (DEST/'README.md').write_bytes(render(result).encode())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['trend','dividend','clock','shortlist','report'])
    parser.add_argument('--binary',type=Path)
    parser.add_argument('--recheck-trend',action='store_true',help='Recompute and compare all 26 cached continuous scorecards')
    args=parser.parse_args()
    if args.action=='trend':
        from spiral_trend_books import run_rounds
        from spiral_trend_history import run
        run_rounds(recheck=args.recheck_trend)
        run()
    elif args.action=='dividend':
        from spiral_taxonomy_probe import run as probe
        from spiral_dividend_books import run
        for intervention in ('taxonomy','bank-label','permuted-membership'):
            probe(intervention)
        run()
    elif args.action=='clock':
        from spiral_dividend_clock import run
        if args.binary is None:
            parser.error('clock requires --binary PATH to the release qr-backtest.exe')
        run(args.binary)
    elif args.action=='shortlist':
        shortlist_readback()
    else:
        compile_report()


if __name__=='__main__':
    main()


