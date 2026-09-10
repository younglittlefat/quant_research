"""Isolated 0.5 wheel, adversarial workflow tests, real subprocess rehearsal and restore."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import zipfile


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--archive',type=Path,required=True)
    args=p.parse_args()
    if not sys.flags.no_site: raise RuntimeError('Use python -S to exclude editable startup')
    root=Path(__file__).resolve().parents[1];out=args.out.resolve()
    if out.exists() or args.archive.exists(): raise RuntimeError('Use fresh verification and archive paths')
    out.mkdir(parents=True);package=out/'package';package.mkdir()
    wheel=root/'dist/quant_research-0.5.0-py3-none-any.whl'
    with zipfile.ZipFile(wheel) as z:z.extractall(package)
    deps=root/'.venv/Lib/site-packages'
    sys.path[:0]=[str(package),str(deps)]
    os.environ['PYTHONPATH']=os.pathsep.join([str(package),str(deps)])
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    import quant_research
    from quant_research.adapters.storage import file_hash,read_json,write_json
    from quant_research.continuity.ledger import ResearchLedger
    from quant_research.continuity.execution import evaluate,request_for
    from quant_research.adapters.learning import LearningJournal
    assert quant_research.__version__=='0.5.0' and Path(quant_research.__file__).is_relative_to(package)
    with zipfile.ZipFile(root/'dist/quant_research-0.4.0-py3-none-any.whl') as z:
        prior=json.loads(z.read('quant_research/data/research_memory.json'))
        unchanged=[]
        for name in z.namelist():
            if name.startswith(('quant_research/core/','quant_research/markets/','quant_research/lanes/','quant_research/adapters/')) and name.endswith('.py'):
                assert z.read(name)==(package/name).read_bytes(),name
                unchanged.append(name)
    current=read_json(package/'quant_research/data/research_memory.json')
    assert current==prior and len(current['decisions'])==75
    import pytest
    class Results:
        def __init__(self):self.rows=[]
        def pytest_runtest_logreport(self,report):
            if report.when=='call' or report.failed:
                self.rows.append({'test':report.nodeid,'phase':report.when,'outcome':report.outcome,'seconds':report.duration})
    tests=Results()
    exit_code=pytest.main([str(root/'tests'),'-q','-p','no:cacheprovider','--basetemp',str(out/'pytest')],plugins=[tests])
    assert exit_code==0
    run=runpy.run_path(str(root/'examples/continuous_research.py'))
    rehearsal=out/'rehearsal';result=run['rehearse'](rehearsal)
    ledger=ResearchLedger(rehearsal/'ledger.sqlite',workspace=rehearsal)
    s=ledger.status()['state']
    for t in s['trials'].values():
        if t.get('evaluation_ref'):
            report=read_json(rehearsal/t['evaluation_ref']['path'])
            assert Path(report['evaluator_path']).is_relative_to(package)
    args.archive.parent.mkdir(parents=True,exist_ok=True)
    entries={}
    with zipfile.ZipFile(args.archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.write(wheel,'wheel/'+wheel.name);entries['wheel/'+wheel.name]=file_hash(wheel)
        for path in sorted(rehearsal.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                name='rehearsal/'+path.relative_to(rehearsal).as_posix();z.write(path,name);entries[name]=file_hash(path)
    restored=out/'restored';restored.mkdir()
    with zipfile.ZipFile(args.archive) as z:
        assert set(z.namelist())==set(entries)
        for name in z.namelist():assert hashlib.sha256(z.read(name)).hexdigest()==entries[name]
        z.extractall(restored)
    for name,digest in entries.items():assert file_hash(restored/name)==digest
    restored_root=restored/'rehearsal';restored_ledger=ResearchLedger(restored_root/'ledger.sqlite',workspace=restored_root)
    assert restored_ledger.handoff()==ledger.handoff()
    states=restored_ledger.status()['state'];restored_checks=[]
    for key,t in states['trials'].items():
        if not t.get('evaluation_ref'):continue
        report_path=restored_root/t['evaluation_ref']['path'];before=read_json(report_path)
        after=evaluate(request_for(states,key,restored_root),report_path.parent,restored_root)
        assert before==after
        restored_checks.append({'trial_id':key,'status':after['status'],'account_roles':len(read_json(report_path.parent/'accounts.json')['accounts'])})
    learning=LearningJournal(restored_root/'learning',evidence_root=restored_root).status()
    assert [c['status'] for c in learning]==['refuted','supported']
    assert all(Path(m.__file__).is_relative_to(package) for name,m in sys.modules.items()
        if name.startswith('quant_research') and getattr(m,'__file__',None))
    write_json(args.report,{'status':'passed','version':quant_research.__version__,'wheel_sha256':file_hash(wheel),
        'runtime_import':str(quant_research.__file__),'site_disabled':True,'tests':tests.rows,'test_count':len(tests.rows),
        'unchanged_computation_files':unchanged,'unchanged_research_decisions':75,'rehearsal':result['outcomes'],
        'final_mode':result['handoff']['mode'],'real_lane_trials_started':0,'restored_account_evaluations':restored_checks,
        'restored_learning_status':[c['status'] for c in learning],
        'archive':{'path':str(args.archive.resolve()),'sha256':file_hash(args.archive),'files':len(entries),'bytes':args.archive.stat().st_size},
        'archive_entries':entries,'deployment_allowed':False,
        'limits':['single host, same dependency versions','future confirmation success tested with an explicitly simulated fixture clock',
            'no real lane pilot selected; qualification providers remain lane work']})
    print('0.5 isolated acceptance and actual archive restore passed',len(tests.rows),'tests',len(entries),'archived files')


if __name__=='__main__':main()
