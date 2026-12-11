"""Validate summary v2 against saved native TrendAccount books, without replay."""
from pathlib import Path
import numpy as np
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, write_json, read_json
from quant_research.continuity.delivery import inspect_accounts, verify_review
from quant_research.continuity.session import reference

ROOT=Path(__file__).resolve().parents[3]
RUN='research-b053e93cc52a436382eaa3b7f227258c'


def main():
    store=CentralStore();body,revision=store.get('research_session','trend_following/'+RUN)
    results=[]
    for spec in body['comparisons']:
        observed=inspect_accounts(spec)
        assert observed['complete'] and not observed['errors'],observed['errors']
        accounts=RunStore(Path(spec['account_root']))
        for role,account in spec['accounts'].items():
            tables,manifest=accounts.load_account(account['account_id'],account['identity'],required=True)
            native=tables['daily_account'].set_index('trade_date')
            positions=tables['positions'].groupby('trade_date').market_value.sum().reindex(native.index,fill_value=0.)
            full=observed['account_summary']['roles'][role]['periods']['full_cohort']
            np.testing.assert_allclose(full['mean_invested_weight'],(positions/native.reported_nav).mean(),atol=1e-12)
            np.testing.assert_allclose(full['mean_cash_weight'],(native.cash_after/native.reported_nav).mean(),atol=1e-12)
            np.testing.assert_allclose(sum(full['asset_pnl_cny'].values()),native.reported_nav.iloc[-1]-account['identity']['initial_cash'],atol=1e-6)
        old_refs=[d['economic_review_ref'] for d in body['deliveries'] if d.get('economic_review_ref') and d.get('trial_id')==spec.get('trial_id')]
        for ref in old_refs:
            old=read_json(ref['path'])
            if old.get('summary_version')==1:
                verify_review(ref,spec,observed,ROOT)
                store.archive_evidence([ref],ROOT)
        out=ROOT/'artifacts/research-efficiency-round11'/(spec['trial_id']+'-summary-v2.json')
        write_json(out,observed['account_summary']);store.archive_evidence([reference(out)],ROOT)
        results.append({'trial_id':spec['trial_id'],'accounts':len(spec['accounts']),'old_reviews_retained':old_refs,
            'summary_ref':reference(out),'candidate_normal':observed['account_summary']['roles']['candidate:normal']['periods']['full_cohort']})
    output=ROOT/'reports/research-efficiency-round11/trend-summary-correction.json'
    assert not output.exists()
    write_json(output,{'status':'passed','summary_version':2,'run_id':RUN,'session_revision':revision,
        'account_replays':0,'account_count':sum(r['accounts'] for r in results),'results':results,
        'finding':'V1 synthetic layout tests did not cover real TrendAccount daily_account/report_nav schema. V2 reads the native cash, NAV, positions and PnL; v1 bytes remain reproducible but are superseded for economic conclusions.'})
    store.archive_evidence([reference(output),reference(Path(__file__))],ROOT)
    print('PASS native trend summary:',sum(r['accounts'] for r in results),'accounts; zero replays',flush=True)

if __name__=='__main__':main()
