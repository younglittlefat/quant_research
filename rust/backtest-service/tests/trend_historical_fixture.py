"""Freeze signed trend witnesses and compare fresh engineering accounts.

Preparation and comparison do not change a service job. Every `run` requires
Root's exclusive financial-account reservation. Historic targets are inputs;
historic orders, fills and balances are comparison references only.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import uuid

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation
from trend_base_tables_fixture import TABLES, compare
from trend_replay_fixture import ENGINEERING, WORKSPACE, archive, engineering_store, wait_measured
from trend_signal_csv_fixture import identity, write_json

RELEASES = Path.home() / 'AppData/Local/QuantResearch/BacktestEngineering/releases'
CASES = {
    'T45-BOND-INCLUSIVE': ('census-03','49b360e7e6fa414886292b00c07d1914','59d5a88e243a43137fefb8c34c963aadd7c44564318ecf3eb51205b3cd57fe6c'),
    'TREND-R5-DOWNSIDE-BUDGET': ('reserves-04','16546c75ebd340158781ff1abec24fdb','88660ac486a18d454cc6f61dbd46ef34e96117bb97565f14d0b4fca4b116913e'),
    'TREND-R8-TAIL-BUDGET': ('reserves-04','c36719a09c49400c96aea1defaac8ccf','1187bc938bade99b9d1fc99f757cad9483ef025a4b2fded3b9bb76814443d468'),
    'TREND60-LOW-CORRELATION': ('reserves-04','ad087b3407aa4fb3976cc27450a00b01','dd7ef47b5abc7459ce695d27c76a3733071e11f74d976715e4e8cbcfa9af31bf'),
    'TREND60-PATH-EFFICIENCY': ('reserves-04','2a6138476dd84b458c1951cf1c0866aa','e33b8d7900009a8b4e3bcd6cd345e40e6d28f32f893f31e12de2c8ab4c45c91b'),
    'TREND61-CLOSE-VWAP': ('reserves-04','e6da2aa451964657b054984e4c27ffa4','e57ceb02e05db6ae8c32c691f9f34581a9af67fb50c57853304d61a44959b9ea'),
    'TREND61-LIQUIDITY-RECOVERY': ('reserves-04','b6dd9ec945174fadb4071aa75f6adc6a','0e0131ba1df937577c996e171c08c515f5b1702e574d1a12c5f01a373aa50dd8'),
    'TREND61-PATH-JACKKNIFE': ('reserves-04','a2cbeee5dc354eb3b8a211cb160506c9','9bd09056121bc760ebbddb2e100c2c2720ca3670024022236ad00eae0cfaeb85'),
}


def original(item):
    release_name,run_id,artifact_sha=CASES[item]
    release=RELEASES/release_name
    settings=json.loads((release/'installation.json').read_bytes())
    store=CentralStore(prefix=settings['store_prefix'],archive_root=settings['archive_root'])
    job=MySQLJobs(store,'engineering').get(run_id)
    if job['state']!='succeeded': raise RuntimeError('reference has not succeeded: '+item)
    plan=PlanRegistry([],plan_dir=release/'plans').get(job['trial_id'],job['definition_sha256'],'research')
    if canonical_hash(plan)!=job['plan_sha256'] or not plan['execution']['comparison_id'].endswith(':'+item):
        raise RuntimeError('reference plan differs: '+item)
    receipt=verify_attestation(job['attestation'],{settings['key_id']:settings['public_key_hex']},
        environment='engineering',run_id=run_id,trial_id=plan['trial_id'],task_id=plan['task_id'],
        lane=plan['lane'],definition_sha256=plan['definition_sha256'],plan_revision=plan['plan_revision'],
        build_sha256=settings['build_sha256'],plan_sha256=job['plan_sha256'],expected_accounts=plan['accounts'],
        resolve_many=store.resolve_many,resolve_expected=lambda sizes:store.resolve_many(sizes,expected_sizes=sizes,io_workers=4))
    if receipt['artifact_ref']['sha256']!=artifact_sha: raise RuntimeError('signed artifact differs: '+item)
    selected=[a for a in receipt['accounts'] if a['role']=='candidate' and a['scenario']=='normal']
    if len(selected)!=1: raise RuntimeError('candidate reference is not unique: '+item)
    account=selected[0]
    members={Path(r['path']).name:r for r in account['evidence']}
    if 'manifest.json' not in members or any(name+'.parquet' not in members for name in TABLES):
        raise RuntimeError('signed account incomplete: '+item)
    refs={name:identity(store.resolve(value['sha256'])) for name,value in members.items()}
    if any(refs[name]['sha256']!=value['sha256'] or refs[name]['bytes']!=value['bytes']
           for name,value in members.items()): raise RuntimeError('signed member differs: '+item)
    return {'item':item,'release':release_name,'run_id':run_id,'plan':plan,'plan_sha256':job['plan_sha256'],
            'artifact':receipt['artifact_ref'],'envelope':job['attestation'],'public_key':settings['public_key_hex'],
            'key_id':settings['key_id'],'account':account,'members':refs}


def checked(store,ref):
    actual=identity(Path(ref['path']).resolve(strict=True))
    archived=identity(store.resolve(ref['sha256']))
    if any(actual[k]!=ref[k] or archived[k]!=ref[k] for k in ('sha256','bytes')):
        raise RuntimeError('reference or archived bytes changed')
    return actual


def freeze(args):
    started=time.perf_counter();store=engineering_store()
    build_ref=identity(Path(args.build).resolve(strict=True));checked(store,build_ref)
    build=json.loads(Path(build_ref['path']).read_bytes())
    if build['schema']!='qr-trend-historical-build-v1' or build['environment']!='engineering':
        raise RuntimeError('unexpected build')
    checked(store,build['executable'])
    for ref in build['files']: checked(store,ref)
    research=CentralStore(prefix='qr_',archive_root=Path(r'\\FNOS\backtesting_archive'))
    root=ENGINEERING.resolve(strict=True);folder=root/'proofs'/('trend-historical-'+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    originals=[original(item) for item in CASES]
    refs=[build_ref,identity(Path(__file__).resolve())];cases=[]
    for old in originals:
        plan_path=folder/(old['item']+'.plan.json');write_json(plan_path,old['plan']);plan_ref=identity(plan_path)
        manifest=json.loads(Path(old['members']['manifest.json']['path']).read_bytes())
        if canonical_hash(manifest['identity'])!=old['account']['computation_id']:
            raise RuntimeError('account manifest identity differs: '+old['item'])
        refs.extend([plan_ref,*old['members'].values()])
        sources={}
        for name,key in (('runtime','native_runtime'),('quotes','quotes'),('events','events')):
            digest=manifest['identity']['sources'][key];source=identity(research.resolve(digest))
            if source['sha256']!=digest: raise RuntimeError('historical source differs: '+old['item'])
            refs.append(source);sources[name]=source
        cases.append({'item':old['item'],'run_id':old['run_id'],'release':old['release'],
            'artifact':old['artifact'],'envelope':old['envelope'],'key_id':old['key_id'],
            'public_key':old['public_key'],'plan_sha256':old['plan_sha256'],'plan':plan_ref,
            'account':old['account'],'manifest':old['members']['manifest.json'],
            'targets':old['members']['targets.parquet'],
            'reference_tables':{name:old['members'][name+'.parquet'] for name in TABLES},**sources})
    unique={ref['sha256']:ref for ref in refs};archive(store,list(unique.values()))
    for case in cases:
        for key in ('plan','manifest','targets','runtime','quotes','events'):
            case[key]=identity(store.resolve(case[key]['sha256']))
        case['reference_tables']={name:identity(store.resolve(ref['sha256'])) for name,ref in case['reference_tables'].items()}
    spec={'schema':'qr-trend-historical-account-freeze-v1','environment':'engineering','cases':cases,
          'build':build_ref,'binary':build['executable'],'initial_cash':100000.0,'delay':1,'slippage_bps':5,
          'scope':'candidate/normal accounts using original signed targets, not original orders or balances',
          'limitations':['no native strategy signal claim','not a service signature','historical source-vintage limits remain'],
          'python':sys.version,'platform':platform.platform(),'prepare_seconds':time.perf_counter()-started}
    path=folder/'spec.json';write_json(path,spec);archive(store,[identity(path)])
    print(json.dumps({'status':'frozen_not_run','spec':identity(path),'items':len(cases),
                      'objects':len(unique),'seconds':time.perf_counter()-started},ensure_ascii=False))


def run(args):
    started=time.perf_counter();store=engineering_store()
    driver=identity(Path(__file__).resolve());archive(store,[driver])
    spec_ref=identity(Path(args.spec).resolve(strict=True))
    if spec_ref['sha256']!=args.spec_sha: raise RuntimeError('spec digest differs')
    checked(store,spec_ref);spec=json.loads(Path(spec_ref['path']).read_bytes())
    if spec['schema']!='qr-trend-historical-account-freeze-v1': raise RuntimeError('invalid spec')
    checked(store,spec['binary']);checked(store,spec['build'])
    selected=args.items.split(',')
    if len(set(selected))!=len(selected) or any(item not in CASES for item in selected):
        raise RuntimeError('unknown or duplicate selected item')
    cases=[case for case in spec['cases'] if case['item'] in selected]
    if len(cases)!=len(selected): raise RuntimeError('spec is missing selected item')
    for case in cases:
        old=original(case['item'])
        if old['run_id']!=case['run_id'] or old['plan_sha256']!=case['plan_sha256'] or old['account']!=case['account']:
            raise RuntimeError('signed source changed: '+case['item'])
        for key in ('plan','manifest','targets','runtime','quotes','events'): checked(store,case[key])
        for ref in case['reference_tables'].values(): checked(store,ref)
    folder=ENGINEERING.resolve(strict=True)/'proofs'/('trend-historical-accounts-'+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    results={};refs=[];errors=[]
    for case in cases:
        item=case['item'];output=folder/item;output.mkdir(exist_ok=False)
        stdout=folder/(item+'.stdout.log');stderr=folder/(item+'.stderr.log')
        env=dict(os.environ);env.update({'QR_TREND_HISTORICAL_SPEC':spec_ref['path'],
            'QR_TREND_HISTORICAL_SPEC_SHA':spec_ref['sha256'],'QR_TREND_HISTORICAL_OUTPUT':str(output),
            'QR_TREND_HISTORICAL_SCOPE':'one_candidate_normal_account','QR_TREND_HISTORICAL_ITEM':item,
            'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
        tick=time.perf_counter()
        with stdout.open('xb') as so,stderr.open('xb') as se:
            proc=subprocess.Popen([spec['binary']['path'],'run_one_trend_witness','--exact','--ignored','--nocapture'],
                cwd=WORKSPACE,env=env,stdout=so,stderr=se,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            status,usage=wait_measured(proc)
        refs.extend([identity(stdout),identity(stderr)])
        for path in output.rglob('*'):
            if path.is_file():refs.append(identity(path))
        receipt_path=output/'receipt.json'
        if status!=0 or not receipt_path.is_file():
            errors.append({'item':item,'stage':'account_or_audit','returncode':status});break
        receipt=json.loads(receipt_path.read_bytes());account=receipt['accounts'][0]
        if receipt['status']!='formed_and_ledger_audited' or receipt['spec_sha256']!=spec_ref['sha256'] or account['item']!=item:
            errors.append({'item':item,'stage':'receipt'});break
        tables={}
        for name in TABLES:
            actual=output/item/(name+'.parquet');record=account['tables'][name+'.parquet']
            ref=identity(actual)
            if ref['sha256']!=record['sha256'] or ref['bytes']!=record['bytes']:
                errors.append({'item':item,'stage':'table_digest','table':name});continue
            tables[name]=compare(actual,case['reference_tables'][name]['path'])
            if tables[name]['mismatches']:
                errors.append({'item':item,'stage':'comparison','table':name,'count':len(tables[name]['mismatches'])})
        results[item]={'tables':tables,'ledger_audit':account['ledger_audit'],'resources':usage,
                       'seconds':time.perf_counter()-tick}
        if errors: break
    comparison=folder/'comparison.json';write_json(comparison,{'schema':'qr-trend-historical-comparison-v1',
        'spec':spec_ref,'results':results,'errors':errors,'selection':selected})
    proof=folder/'proof.json';write_json(proof,{'schema':'qr-trend-historical-proof-v1',
        'status':'matched' if not errors and len(results)==len(selected) else 'failed',
        'comparison':identity(comparison),'spec':spec_ref,'driver':driver,'files':refs,'wall_seconds':time.perf_counter()-started,
        'limitations':spec['limitations']})
    archive(store,[*refs,identity(comparison),identity(proof)])
    print(json.dumps({'status':'matched' if not errors else 'failed','proof':identity(proof),
        'comparison':identity(comparison),'items':list(results),'errors':errors,
        'seconds':time.perf_counter()-started},ensure_ascii=False))
    if errors: raise RuntimeError('historical trend comparison failed; evidence retained')


def prepare(args):
    store=engineering_store();spec_ref=identity(Path(args.spec).resolve(strict=True))
    driver=identity(Path(__file__).resolve());archive(store,[driver])
    if spec_ref['sha256']!=args.spec_sha: raise RuntimeError('spec digest differs')
    checked(store,spec_ref);spec=json.loads(Path(spec_ref['path']).read_bytes());checked(store,spec['binary'])
    folder=ENGINEERING.resolve(strict=True)/'proofs'/('trend-historical-source-'+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    output=folder/'source.json';stdout=folder/'source.stdout.log';stderr=folder/'source.stderr.log'
    env=dict(os.environ);env.update({'QR_TREND_HISTORICAL_SPEC':spec_ref['path'],
        'QR_TREND_HISTORICAL_SPEC_SHA':spec_ref['sha256'],'QR_TREND_HISTORICAL_PREP_OUTPUT':str(output)})
    start=time.perf_counter()
    with stdout.open('xb') as so,stderr.open('xb') as se:
        proc=subprocess.Popen([spec['binary']['path'],'prepare_eight_trend_witnesses','--exact','--ignored','--nocapture'],
            cwd=WORKSPACE,env=env,stdout=so,stderr=se,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        status,usage=wait_measured(proc)
    refs=[identity(stdout),identity(stderr)]
    if output.is_file(): refs.append(identity(output))
    proof=folder/'proof.json';write_json(proof,{'schema':'qr-trend-historical-source-proof-v1',
        'status':'passed' if status==0 and output.is_file() else 'failed','spec':spec_ref,
        'driver':driver,'files':refs,'returncode':status,'resources':usage,'wall_seconds':time.perf_counter()-start})
    archive(store,[*refs,identity(proof)])
    print(json.dumps({'status':'passed' if status==0 and output.is_file() else 'failed',
        'proof':identity(proof),'returncode':status,'seconds':time.perf_counter()-start},ensure_ascii=False))
    if status!=0 or not output.is_file(): raise RuntimeError('source preparation failed; evidence retained')


def audit_reference(args):
    store=engineering_store();spec_ref=identity(Path(args.spec).resolve(strict=True))
    driver=identity(Path(__file__).resolve());archive(store,[driver])
    if spec_ref['sha256']!=args.spec_sha: raise RuntimeError('spec digest differs')
    checked(store,spec_ref);spec=json.loads(Path(spec_ref['path']).read_bytes());checked(store,spec['binary'])
    cases=[case for case in spec['cases'] if case['item']==args.item]
    if len(cases)!=1: raise RuntimeError('reference item is not unique')
    case=cases[0];old=original(args.item)
    if old['account']!=case['account'] or old['plan_sha256']!=case['plan_sha256']:
        raise RuntimeError('reference signature changed')
    folder=ENGINEERING.resolve(strict=True)/'proofs'/('trend-historical-audit-'+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    book={}
    for name,ref in case['reference_tables'].items():
        checked(store,ref)
        frame=pd.read_parquet(ref['path'])
        for column in frame.columns:
            if pd.api.types.is_datetime64_any_dtype(frame[column].dtype):
                if frame[column].isna().any() or (frame[column]!=frame[column].dt.normalize()).any():
                    raise RuntimeError('historical account has a non-date timestamp')
                frame[column]=frame[column].dt.strftime('%Y-%m-%d')
        rows=frame.astype(object).where(lambda value:pd.notna(value),None).to_dict('records')
        book['native_targets' if name=='targets' else name]=rows
    book_path=folder/'signed-book.json';write_json(book_path,book);book_ref=identity(book_path)
    archive(store,[book_ref])
    output=folder/'audit.json';stdout=folder/'audit.stdout.log';stderr=folder/'audit.stderr.log'
    env=dict(os.environ);env.update({'QR_TREND_HISTORICAL_SPEC':spec_ref['path'],'QR_TREND_HISTORICAL_SPEC_SHA':spec_ref['sha256'],
        'QR_TREND_HISTORICAL_ITEM':args.item,'QR_TREND_HISTORICAL_BOOK':str(book_path),
        'QR_TREND_HISTORICAL_BOOK_SHA':book_ref['sha256'],'QR_TREND_HISTORICAL_AUDIT_OUTPUT':str(output)})
    start=time.perf_counter()
    with stdout.open('xb') as so,stderr.open('xb') as se:
        proc=subprocess.Popen([spec['binary']['path'],'audit_one_signed_trend_book','--exact','--ignored','--nocapture'],
            cwd=WORKSPACE,env=env,stdout=so,stderr=se,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        status,usage=wait_measured(proc)
    refs=[book_ref,identity(stdout),identity(stderr)]
    if output.is_file(): refs.append(identity(output))
    proof=folder/'proof.json';write_json(proof,{'schema':'qr-trend-historical-existing-audit-proof-v1',
        'status':'passed' if status==0 and output.is_file() else 'failed','item':args.item,'spec':spec_ref,
        'driver':driver,'files':refs,'returncode':status,'resources':usage,'wall_seconds':time.perf_counter()-start})
    archive(store,[*refs,identity(proof)])
    print(json.dumps({'status':'passed' if status==0 and output.is_file() else 'failed','proof':identity(proof),
        'returncode':status,'seconds':time.perf_counter()-start},ensure_ascii=False))
    if status!=0 or not output.is_file(): raise RuntimeError('signed book audit failed; evidence retained')


if __name__=='__main__':
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='action',required=True)
    freeze_parser=sub.add_parser('freeze');freeze_parser.add_argument('--build',required=True)
    run_parser=sub.add_parser('run');run_parser.add_argument('--spec',required=True)
    run_parser.add_argument('--spec-sha',required=True);run_parser.add_argument('--items',required=True)
    prepare_parser=sub.add_parser('prepare');prepare_parser.add_argument('--spec',required=True);prepare_parser.add_argument('--spec-sha',required=True)
    audit_parser=sub.add_parser('audit-reference');audit_parser.add_argument('--spec',required=True);audit_parser.add_argument('--spec-sha',required=True);audit_parser.add_argument('--item',required=True)
    args=parser.parse_args()
    {'freeze':freeze,'run':run,'prepare':prepare,'audit-reference':audit_reference}[args.action](args)
