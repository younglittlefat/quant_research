"""Register R89's representative account and close the original central task from verified evidence."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import flow_identity, load_session, record_review, record_validation, reference


def representative(root, ledger, task):
    period = 'early_2015_2019'
    service = root / 'phase2b-service' / period
    central = root / 'phase2b-central' / period
    docs = Path('reports') / root.name / 'candidates/TS89-01'
    comparison = next(row for row in task['comparisons'] if Path(row['result_path']).parent == (central/'TS89-01').resolve())
    account = comparison['accounts']['candidate:normal']
    books = Path(comparison['account_root'])
    manifest = books / 'accounts' / account['account_id'] / 'manifest.json'
    files = {
        'prepare': service/'prepared.json', 'replay': service/'verified.json',
        'audit': service/'account-checks.json', 'comparison': central/'TS89-01/result.json',
        'report': docs/'early-review.md', 'archive': books/'artifact_bundle.json',
        'readback': central/'TS89-01/economic-review.json',
    }
    path = central.parent/'representative.json'
    write_json(path, dict(flow_identity=flow_identity(), adapter_engine='rust_order_service', initial_cash=100000,
                          steps={k:dict(status='passed', evidence_refs=[reference(f)]) for k,f in files.items()},
                          account_refs=[dict(**account, root=str(books), manifest_sha256=file_hash(manifest))]))
    if task.get('validation_ref') != reference(path):
        record_validation(ledger, reference(path))
    record_review(ledger, trigger='r89_execution_input_and_period_binding', reason='The inherited delivery matrix ended December 2 and omitted the early period.',
                  gap='The nine-cohort study was frozen before funding. Opening halts and venue-specific dividend terms were missing from the earlier market pack.',
                  alternative='Rebind the original task to the dated study event, preserve both registration times, and independently reconcile each published book.')
    print(reference(path), flush=True)


def command(output, action, *args):
    with output.open('wb') as stream:
        subprocess.run([sys.executable,'-s','-B','-m','quant_research.cli','research',action,
                        '--lane','trend_following',*map(str,args)], stdout=stream, check=True)
    return json.loads(output.read_bytes())


def close(root, ledger):
    central = root/'phase2b-central'
    frozen = central/'closeout-input.json'
    if frozen.exists():
        receipt = command(central/'completed.json','closeout','--input',frozen)
        return verify_closeout(root,ledger,receipt)
    progress = command(central/'final-progress.json','task-progress','--clock')
    periods=progress.get('period_coverage',{})
    if (not progress.get('ready') or [progress.get(k) for k in ('N','M','R')] != [5,5,5]
            or not periods.get('ready') or [periods.get(k) for k in ('planned','completed')] != [45,45]):
        raise ValueError({k:progress.get(k) for k in ('N','M','R','ready','period_coverage','reference_matrix')})
    report = Path('reports')/root.name
    refs = [root/f for f in ('protocol-freeze.json','formation-target-inventory.json','phase2b-diagnostics/evidence-index.json',
                            'phase2b-diagnostics/prefixes.json','phase2b-incumbents/deployed-results.json',
                            'phase2b-central/target-event.json','phase2b-central/representative.json','phase2b-central/final-progress.json',
                            'phase2b-period/period-plan.json','phase2b-studies/studies.json','phase2b-final-gate.log',
                            'phase2b-service-regressions.log')]
    refs.extend([report/'README.md',report/'cleanup-map.json',report/'service-cleanup.json',report/'calendar-returns.png',
                 *sorted(report.glob('candidates/*/review.md'))])
    refs.extend(sorted(Path(__file__).resolve().parent.glob('*.py')))
    refs.extend(Path(f) for f in ('ops/backtest_service/formed_research_orders.py','ops/backtest_service/dynamic_trend_orders.py',
                'ops/backtest_service/verify.py','src/quant_research/continuity/formed_service_delivery.py',
                'src/quant_research/continuity/campaign_delivery.py','src/quant_research/continuity/provider_binding.py',
                'src/quant_research/continuity/delivery.py','src/quant_research/continuity/period_coverage.py',
                'src/quant_research/continuity/financial_core_scope.json','src/quant_research_signal_runtime/dynamic_etf_market.py',
                'src/quant_research_signal_runtime/dynamic_etf_execution.py','tests/engineering/test_dynamic_etf_trend.py'))
    write_json(frozen, dict(conclusion='R89 5/5 候选完成九周期三情景经济复盘，方案 C 命中 0，实盘点名 0。连续净收益与早段均弱，交易摩擦侵蚀 02 至 04 的成交选择收益。',
                            evidence_refs=[reference(f) for f in refs], report_dirs=[str(report.resolve())],
                            document_metadata={'docs/research-framework/trend-debiased-aggressive-30-spiral-20261208.md':
                                dict(status='current',purpose='Root 维护的方案 C 阶段目标与关口要求',
                                     retention_reason='阶段 2a 由 Root 验收并提交，Git 保留原验收记录。',related_run_ids=[root.name])}))
    receipt = command(central/'completed.json','closeout','--input',frozen)
    verify_closeout(root,ledger,receipt)


def verify_closeout(root,ledger,receipt):
    report=Path('reports')/root.name
    published, revision = ledger.store.get('operational_review','trend_following/'+root.name)
    if receipt['publication_revision'] != revision or published['archive'] != receipt['archive']:
        raise ValueError('central closeout differs on readback')
    archive = json.loads(ledger.store.resolve(receipt['archive']['sha256']).read_bytes())
    restored = root/('readback-'+receipt['content_id'])
    for name,item in archive['files'].items():
        if file_hash(restored/name) != item['sha256']:
            raise ValueError('closeout restored tree differs: '+name)
    status,_,_ = load_session(ledger, materialize_accounts=False)
    if status['run_id'] != root.name or status['status'] != 'completed':
        raise ValueError('closeout status differs')
    ledger.store.resolve(status['closeout_ref']['sha256'])
    result=json.loads((restored/'result.json').read_bytes())
    progress=result['delivery_progress']
    write_json(report/'closeout.json', dict(run_id=root.name, **{k:progress[k] for k in ('N','M','R','ready','economic_review_rate')},
               period_coverage=progress['period_coverage'],status=status['status'],
               publication_revision=revision, archive=receipt['archive'], result_ref=receipt['result_ref'],
               closeout_ref=status['closeout_ref'], readback_files=len(archive['files']), final_timing=receipt['final_timing']))
    print(receipt['archive'], flush=True)


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('action',choices=('representative','close'))
    args=cli.parse_args()
    ledger=MySQLResearchLedger('trend_following',workspace=Path.cwd())
    task,_,_=load_session(ledger, materialize_accounts=False)
    if task['run_id'] != args.root.name:
        raise ValueError('original R89 task required')
    if args.action == 'representative':
        representative(args.root,ledger,task)
    else:
        close(args.root,ledger)
