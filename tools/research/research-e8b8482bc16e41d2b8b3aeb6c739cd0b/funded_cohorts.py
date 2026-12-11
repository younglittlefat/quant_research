"""Resume default-service cohort admissions and jobs after the continuous-account reconciliation."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from quant_research_backtest_service.protocol import canonical_bytes
from account_checks import measure


def client(*args):
    shell=shutil.which('pwsh') or shutil.which('powershell.exe')
    raw=subprocess.check_output([shell,'-NoProfile','-File','ops/backtest_service/client.ps1',*map(str,args)])
    return json.loads(raw)


def retain(path, value):
    if path.exists():
        if json.loads(path.read_bytes()) != value:
            raise ValueError(f'changed immutable checkpoint {path}')
    else:
        path.write_bytes(canonical_bytes(value))


def run(root,cohort,study,companion=None):
    folder=root/'phase2b-service'/cohort if companion is None else root/'phase2b-companions'/companion/cohort/'service'
    spec_path=(root/'phase2b-studies'/(cohort+'-study.json') if companion is None
               else folder.parent/'study.json')
    matrix=json.loads(spec_path.read_bytes())['accounts']
    trial='r89-'+(companion or 'formed').replace('_','-')+'-'+cohort.replace('_','-')
    spec=folder/'formation/admitted-spec.json'
    if not spec.exists():
        subprocess.run([sys.executable,'-s','-B','-m','ops.backtest_service.admit_research_orders',
                        '--formed-study-sha256',study['sha256'],'--order-trial',trial,'--output',folder],check=True)
    prepared=folder/'prepared.json'
    if not prepared.exists():
        retain(prepared,client('prepare-orders','--spec',spec))
    plan=json.loads(prepared.read_bytes())
    if plan['trial_id']!=trial or plan['accounts']!=matrix:
        raise ValueError(f'incomplete cohort registration {cohort}')
    submission=folder/'submitted.json'
    if not submission.exists():
        retain(submission,client('submit','--trial-id',trial,'--definition-sha256',plan['definition_sha256'],
                                 '--idempotency-key','r89-'+cohort.replace('_','-')+'-'+study['sha256'][:16]))
    job=json.loads(submission.read_bytes())
    if job['definition_sha256']!=plan['definition_sha256']:
        raise ValueError('submitted plan differs')
    run_id=job['run_id']
    print(cohort,run_id,flush=True)
    verified=folder/'verified.json'
    if not verified.exists():
        while True:
            state=client('status',run_id)
            if state['state'] in ('succeeded','completed','sealed'):
                break
            if state['failure'] or state['state'] in ('failed','cancelled'):
                retain(folder/'failure.json',state)
                raise RuntimeError(str(state))
            time.sleep(20)
        receipt=client('verify',run_id,trial,plan['definition_sha256'],'--tables')
        if receipt['verified_accounts']!=len(matrix) or receipt['run_id']!=run_id:
            raise ValueError('incomplete verified cohort')
        retain(verified,receipt)
    checks=folder/'account-checks.json'
    if not checks.exists():
        retain(checks,measure(json.loads(verified.read_bytes()),root))
    print(cohort,'reconciled',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('cohorts',nargs='+')
    cli.add_argument('--companion',choices=('incumbent_extension','parameter_neighborhood','event_exclusion'))
    args=cli.parse_args()
    index=json.loads((args.root/'phase2b-studies/studies.json').read_bytes())
    for cohort in args.cohorts:
        if cohort!='continuous_2020' and not (args.root/'phase2b-service/continuous_2020/account-checks.json').exists():
            raise ValueError('continuous account reconciliation is pending')
        study=index[cohort]
        if args.companion:
            from ops.backtest_service.admit_research_orders import reference
            study=reference(args.root/'phase2b-companions'/args.companion/cohort/'study.json')
        run(args.root,cohort,study,args.companion)
