"""Register the original formed declaration and project service books for R89 economic reviews."""
import argparse
import json
from pathlib import Path

from ops.backtest_service.admit_research_orders import immutable
from ops.backtest_service.publish_trend_round import _project_original
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import (load_session, reference, register_campaign,
                                                register_campaign_comparison)
from quant_research.continuity.formed_service_delivery import bind_delivery, verified_accounts
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry


def read(path):
    return json.loads(path.read_bytes())


def collect(root, cohorts):
    ledger = MySQLResearchLedger('trend_following',workspace=Path.cwd())
    state = ledger.status()['state']
    task,_,_ = load_session(ledger,state=state,materialize_accounts=False)
    if task['run_id']!=root.name or task['scope']!='research':
        raise ValueError('wrong central research task')
    dest = root/'phase2b-central'
    dest.mkdir(exist_ok=True)
    protocol = read(root/'protocol-freeze.json')
    index = reference(root/'phase2b-studies/studies.json')
    events = [json.loads(line) for line in Path(task['timing_path']).read_bytes().splitlines()]
    target_event = next(e for e in events if e.get('evidence_kind')=='targets' and index in e['evidence_refs'])
    immutable(dest/'target-event.json',target_event)
    bind_delivery(ledger,index,reference(root/'protocol-freeze.json'),reference(dest/'target-event.json'))
    proposal = next(Path(row['path']) for row in protocol['contracts'] if row['path'].endswith('proposal-v2.md'))
    mechanisms = [line for line in proposal.read_text(encoding='utf8').splitlines() if line.startswith('|0')]
    experiments = []
    for role in protocol['candidate_ids']:
        line, = [x for x in mechanisms if x.startswith('|'+role[-2:]+' ')]
        experiments.append(dict(item_id=role,round_number=protocol['round_number'],lane=task['lane'],formula=line,
                                mechanism=line.split('|')[1],sources=protocol['source_sha256'],
                                universe='formation-day dynamic ETF universe',decision_time='20:00',timezone='Asia/Shanghai',
                                execution_time='next eligible scheduled opening'))
    release = daily_release()
    config = read(release/'installation.json')
    store = CentralStore(prefix=config['store_prefix'],archive_root=config['archive_root'])
    version = next(i for i,v in enumerate(state['versions']) if v['sha256']==task['mandate_sha256'])
    for cohort in cohorts:
        source = root/'phase2b-service'/cohort
        job_id = read(source/'submitted.json')['run_id']
        receipt = read(source/'verified.json')
        job = MySQLJobs(store,config['environment']).get(job_id)
        if job['state']!='succeeded' or job_id!=receipt['run_id'] or job['created_at']<=target_event['at']:
            raise ValueError('wrong job or timing')
        service_plan = PlanRegistry([],plan_dir=release/'plans').get(job['trial_id'],job['definition_sha256'],'research')
        if canonical_hash(service_plan)!=job['plan_sha256']:
            raise ValueError('service registry differs from completed job')
        folder = dest/cohort
        folder.mkdir(exist_ok=True)
        immutable(folder/'service-plan.json',service_plan)
        prefix = root/'phase2b-studies'
        plan = dict(schema='formed_service_campaign_v1',task_id=task['run_id'],lane=task['lane'],cohort=cohort,
                    round_number=protocol['round_number'],experiments=experiments,mandate_sha256=task['mandate_sha256'],
                    mandate_version=version,period_plan_ref=task['period_plan_ref'],target_event_ref=reference(dest/'target-event.json'),
                    study_index_ref=index,proposal_ref=reference(proposal),protocol_ref=reference(root/'protocol-freeze.json'),
                    study_ref=reference(prefix/(cohort+'-study.json')),market_ref=reference(prefix/(cohort+'-market.json')),
                    formation_ref=reference(prefix/(cohort+'-targets.json')),strategy_ref=reference(prefix/'strategy.json'))
        immutable(folder/'plan.json',plan)
        plan_ref=reference(folder/'plan.json')
        ledger.store.archive_evidence([v for v in plan.values() if isinstance(v,dict) and 'path' in v],Path.cwd())
        register_campaign(ledger,plan_ref=plan_ref)
        manifest=job['attestation']['manifest']
        if manifest['artifact_ref']!=receipt['artifact']:
            raise ValueError('completed archive differs')
        bundle=read(store.resolve(manifest['artifact_ref']['sha256']))
        book_root=folder/'books'
        if not (folder/'projection.json').exists():
            members={k:v for k,v in bundle['files'].items() if k.startswith('accounts/')}
            _project_original(store,ledger.store,dict(files=members),book_root)
            immutable(folder/'projection.json',dict(run_id=job_id,artifact=manifest['artifact_ref'],members=len(members)))
        for entry in experiments:
            item=entry['item_id']
            sub=folder/item
            sub.mkdir(exist_ok=True)
            result_path=sub/'result.json'
            workload = dict(item_id=item,plan_id=canonical_hash(plan),run_id=job_id,artifact_ref=manifest['artifact_ref'],
                            service_plan_ref=reference(folder/'service-plan.json'),result_path=str(result_path.resolve()))
            immutable(sub/'workload.json',workload)
            spec=register_campaign_comparison(ledger,plan_ref=plan_ref,workload_ref=reference(sub/'workload.json'),
                                              account_root=book_root)
            accounts=verified_accounts(spec,Path.cwd())
            immutable(result_path,dict(status='completed',delivery_comparison_id=spec['comparison_id'],run_id=job_id,
                accounts=accounts,artifact_ref=manifest['artifact_ref'],deployment_allowed=False,
                qualification=manifest['evaluation']['qualification'],study_ref=plan['study_ref'],
                target_evidence_at=target_event['at'],service_job_created_at=job['created_at']))
        print(cohort,job_id,'registered and collected',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('cohorts',nargs='+')
    args=cli.parse_args()
    collect(args.root,args.cohorts)
