"""Register frozen dynamic ETF comparisons and project the original verified books."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ops.backtest_service.admit_research_orders import immutable
from ops.backtest_service.publish_trend_round import _project_original
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session, reference, register_campaign_batch
from quant_research.continuity.formed_service_delivery import bind_delivery, verified_accounts, formed_account_reads
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.jobs import MySQLJobs


def read(path):
    return json.loads(path.read_bytes())


def proposal_formula(declaration, lines):
    """Resolve a formula row with optional frozen Gate 1 parameter annotation."""
    formula = declaration['formula']
    if formula in lines:
        return formula
    for param,value in declaration['parameters'].items():
        neighbors = declaration['neighbors']
        if not all(param in neighbors.get(k,{}) for k in ('lower','upper')):
            continue
        annotation = (f" {param.upper()}={value} (Gate 1), lookback={declaration['lookback']}, "
                      f"C1 {neighbors['lower'][param]}/{neighbors['upper'][param]}.")
        if formula.endswith(annotation) and formula[:-len(annotation)] in lines:
            return formula[:-len(annotation)]
    raise ValueError('missing frozen proposal formula or mismatched parameter annotation')


def collect(root, cohorts, *, task_root=None):
    ledger = MySQLResearchLedger('trend_following',workspace=Path.cwd())
    state = ledger.status()['state']
    task,_,_ = load_session(ledger,state=state,materialize_accounts=False)
    task_root = root if task_root is None else task_root
    if (task['run_id']!=task_root.name or not root.is_relative_to(task_root)
            or task['scope']!='research' or task['status']!='active'):
        raise ValueError('wrong central research task')
    dest = root/'central'
    dest.mkdir(exist_ok=True)
    protocol = read(root/'protocol-freeze.json')
    index = reference(root/'studies/studies.json')
    events = [json.loads(line) for line in Path(task['timing_path']).read_bytes().splitlines()]
    target_event = next(e for e in events if e.get('evidence_kind')=='targets' and index in e['evidence_refs'])
    immutable(dest/'target-event.json',target_event)
    scope = bind_delivery(ledger,index,reference(root/'protocol-freeze.json'),reference(dest/'target-event.json'))
    proposal = Path(protocol['proposal_ref']['path'])
    mechanisms = set(proposal.read_text(encoding='utf8').splitlines())
    stock = protocol.get('formation_contract')=='trend_stock_round_v1'
    experiments = []
    for role in (protocol['candidate_roles'] if stock else protocol['candidate_ids']):
        line = proposal_formula(protocol['signals'][role], mechanisms)
        experiments.append(dict(item_id=role,round_number=protocol['round_number'],lane=task['lane'],formula=line,
                                mechanism=protocol['signals'][role]['mechanism'],sources=protocol['source_sha256'],
                                universe='formation-day SH/SZ A-share universe' if stock else 'formation-day dynamic ETF universe',decision_time='20:00',timezone='Asia/Shanghai',
                                execution_time='next eligible scheduled opening'))
    release = daily_release()
    config = read(release/'installation.json')
    store = CentralStore(prefix=config['store_prefix'],archive_root=config['archive_root'])
    version = next(i for i,v in enumerate(state['versions']) if v['sha256']==task['mandate_sha256'])
    with store.verified_cas_scope(ledger.store):
        campaigns, results = [], []
        for cohort in cohorts:
            source = root/'service'/cohort
            job_id = read(source/'submitted.json')['run_id']
            receipt = read(source/'verified.json')
            job = MySQLJobs(store,config['environment']).get(job_id)
            if job['state']!='succeeded' or job_id!=receipt['run_id'] or job['created_at']<=target_event['at']:
                raise ValueError('wrong job or timing')
            service_plan = read(source/'service-plan.json')
            if canonical_hash(service_plan)!=job['plan_sha256']:
                raise ValueError('service registry differs from completed job')
            folder = dest/cohort
            folder.mkdir(exist_ok=True)
            immutable(folder/'service-plan.json',service_plan)
            prefix = root/'studies'
            plan = dict(schema='formed_service_campaign_v1',task_id=task['run_id'],lane=task['lane'],cohort=cohort,
                        round_number=protocol['round_number'],experiments=experiments,mandate_sha256=task['mandate_sha256'],
                        mandate_version=version,period_plan_ref=task['period_plan_ref'],target_event_ref=reference(dest/'target-event.json'),
                        study_index_ref=index,proposal_ref=reference(proposal),protocol_ref=reference(root/'protocol-freeze.json'),
                        study_ref=reference(prefix/(cohort+'-study.json')),market_ref=reference(prefix/(cohort+'-market.json')),
                        formation_ref=reference(prefix/(cohort+'-targets.json')),strategy_ref=reference(prefix/'strategy.json'))
            if scope and scope.get('period_link_ref'):
                plan['period_link_ref'] = scope['period_link_ref']
            immutable(folder/'plan.json',plan)
            plan_ref=reference(folder/'plan.json')
            ledger.store.archive_evidence([v for v in plan.values() if isinstance(v,dict) and 'path' in v],Path.cwd())
            workloads = []
            campaigns.append((plan_ref, workloads))
            manifest=job['attestation']['manifest']
            if manifest['artifact_ref']!=receipt['artifact']:
                raise ValueError('completed archive differs')
            bundle=read(store.resolve(manifest['artifact_ref']['sha256']))
            book_root=folder/'books'
            parent_ref = service_plan['execution']['source_execution'].get('passive_reference')
            members = {k:v for k,v in bundle['files'].items() if k.startswith('accounts/')}
            if parent_ref:
                origin = MySQLJobs(store,config['environment']).get(parent_ref['run_id'])
                prior = origin['attestation']['manifest']
                if (origin['state'] != 'succeeded' or prior['artifact_ref'] != parent_ref['artifact']
                        or manifest['evaluation']['passive_reference'] != parent_ref):
                    raise ValueError('registered passive archive differs')
                old_bundle = read(store.resolve(prior['artifact_ref']['sha256']))
                ids = {a['computation_id'] for a in prior['accounts'] if a['role'] in parent_ref['roles']}
                members.update({k:v for k,v in old_bundle['files'].items()
                                if k.startswith('accounts/') and k.split('/')[1] in ids})
            if not (folder/'projection.json').exists():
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
                workloads.append((reference(sub/'workload.json'), book_root))
                results.append((result_path, job_id, manifest, plan['study_ref'], job['created_at']))
    specs = register_campaign_batch(ledger, campaigns)
    with formed_account_reads():
        for spec, (result_path, job_id, manifest, study_ref, created_at) in zip(specs, results, strict=True):
            accounts = verified_accounts(spec, Path.cwd())
            immutable(result_path, dict(status='completed', delivery_comparison_id=spec['comparison_id'], run_id=job_id,
                accounts=accounts, artifact_ref=manifest['artifact_ref'], deployment_allowed=False,
                qualification=manifest['evaluation']['qualification'], study_ref=study_ref,
                target_evidence_at=target_event['at'], service_job_created_at=created_at))

def register_round_reviews(ledger, requests, deliveries, *, expected, revision):
    """Register the complete pending comparison set at the revision used to select it."""
    from quant_research.continuity import session

    ids = [row['comparison_id'] for row in requests]
    delivery_ids = [row['comparison_id'] for row in deliveries]
    if (len(ids) != len(expected) or len(delivery_ids) != len(expected)
            or set(ids) != expected or set(delivery_ids) != expected
            or len({d['item_id'] for d in deliveries}) != len(expected)
            or len({Path(r['output']).resolve() for r in requests}) != len(expected)):
        raise ValueError("Incomplete or duplicate review/delivery inventory")
    if not ids:
        return
    from quant_research_backtest_service.admission import publish_once
    from hashlib import sha256

    destinations = {r['comparison_id']: Path(r['output']).resolve() for r in requests}
    linked = {}
    with TemporaryDirectory(prefix='formed-round-reviews-') as staging:
        staged = [dict(r, output=str(Path(staging) / f'{i}.json')) for i, r in enumerate(requests)]
        drafts = {}
        for ref in session.economic_reviews(ledger, reviews=staged, expected_revision=revision):
            raw = Path(ref['path']).read_bytes()
            review = json.loads(raw)
            comparison = review['comparison_id']
            if (comparison in drafts or not review['complete'] or review['errors']
                    or sha256(raw).hexdigest() != ref['sha256']):
                raise ValueError("Invalid economic review for " + comparison)
            drafts[comparison] = ref
        if drafts.keys() != expected:
            raise ValueError("Economic review comparison coverage differs")
        for comparison, ref in drafts.items():
            path = destinations[comparison]
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = Path(ref['path']).read_bytes()
            if sha256(raw).hexdigest() != ref['sha256']:
                raise ValueError("Staged economic review changed")
            publish_once(path, raw)
            linked[comparison] = reference(path)
    rows = [dict(d, economic_review_ref=linked[d['comparison_id']]) for d in deliveries]
    session.record_deliveries(ledger, deliveries=rows, expected_revision=revision)

_pending_reviews = ContextVar("dynamic_stock_pending_reviews", default=None)


@contextmanager
def round_review_batch(ledger):
    """Gather candidate-at-a-time drivers at the same revision as whole-round drivers."""
    task, _, revision = load_session(ledger, materialize_accounts=False)
    reviewed = {row['comparison_id'] for row in task['deliveries'] if row.get('economic_review_ref')}
    expected = {row['comparison_id'] for row in task['comparisons']} - reviewed
    order = {row['comparison_id']: i for i, row in enumerate(task['comparisons'])}
    pending = dict(order=order, ledger=ledger, expected=expected, revision=revision, reviews=[], deliveries=[], ids=set())
    token = _pending_reviews.set(pending)
    try:
        yield
        if pending['ids'] != expected:
            raise ValueError("Missing pending stock review or delivery")
    finally:
        _pending_reviews.reset(token)


def accumulate_round_reviews(ledger, requests, deliveries):
    pending = _pending_reviews.get()
    if pending is None:
        return False
    ids = {r['comparison_id'] for r in requests}
    if (ledger is not pending['ledger'] or len(ids) != len(requests) or ids & pending['ids']
            or not ids <= pending['expected'] or len(ids) != len(deliveries)
            or {d['comparison_id'] for d in deliveries} != ids):
        raise ValueError("Duplicate or unmatched stock review/delivery")
    pending['ids'].update(ids)
    pending['reviews'].extend(requests)
    pending['deliveries'].extend(deliveries)
    if ids and pending['ids'] == pending['expected']:
        def comparison_order(row):
            return pending['order'][row['comparison_id']]
        register_round_reviews(ledger, sorted(pending['reviews'], key=comparison_order),
                               sorted(pending['deliveries'], key=comparison_order),
                               expected=pending['expected'], revision=pending['revision'])
    return True
