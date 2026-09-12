"""Archive the complete fixed coverage and settle recorded preparation once."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import time
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from trend_history_inventory import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'
FINAL=OUT/'input-finalization'
REPORT=ROOT/'reports/trend-history-capital-v1'

def preparation_usage():
    catalog=read_json(FINAL/'preparation-usage/catalog.json')['records']
    records={r['ref']['sha256']:dict(receipt_ref=r['ref'],seconds=r['seconds'],classification='unsettled') for r in catalog}
    extra=[*PREP.glob('early-native-fixtures-v*.json'),PREP/'constituent-context-v1/context.json',
        FINAL/'early45-serialization-repair/repair.json',FINAL/'early46-identity-repair/repair.json',
        FINAL/'early46e-sum-repair/repair.json',FINAL/'framework47-decimal-repair/repair.json']
    for path in extra:
        r=ref(path);value=read_json(path)
        if 'seconds' in value:records.setdefault(r['sha256'],dict(receipt_ref=r,seconds=float(value['seconds']),classification='unsettled'))
        if path==FINAL/'framework47-decimal-repair/repair.json':
            records[r['sha256']]['seconds']-=read_json(value['fixture_ref']['path'])['seconds']
            records[r['sha256']]['settled_nested_fixture_ref']=value['fixture_ref']
    # Nested component timers are contained in their parent invocation timer.
    for digest,row in records.items():
        path=Path(row['receipt_ref']['path'])
        parents=[r for h,r in records.items() if h!=digest and Path(r['receipt_ref']['path']).parent!=path.parent
            and Path(r['receipt_ref']['path']).parent in path.parents
            and r['seconds']>=row['seconds']]
        if parents:
            parent=min(parents,key=lambda r:len(Path(r['receipt_ref']['path']).parts))
            row.update(classification='included_in_parent_timer',parent_ref=parent['receipt_ref'])
    charged=[]
    remaining=read_json(OUT/'remaining-admission-latest.json')
    charged.extend(r['receipt_ref'] for r in read_json(Path(remaining['root'])/'preparation-usage.json'))
    charged.extend(ref(PREP/p) for p in ['framework-account-fixture-v1/fixture.json',
        'framework-funded-workload-v1/preparation.json','framework-cohort-input-preflight-v1/preflight.json',
        'accounting-source-snapshot-v1/snapshot.json'])
    special=read_json(FINAL/'special-funded-workload/preparation.json')
    charged.append(special['future_evidence_ref'])
    for r in charged:
        if r['sha256'] in records:records[r['sha256']]['classification']='already_settled_by_registered_admission'
    source41=read_json(PREP/'recent-source-request-plan-v4.json')
    for path in ['supplemental-feature-source-inventory-v1/inventory.json',
                 'remaining-native-source-profiles-v2/profile.json','fund-share-code-horizons-v1/profile.json']:
        digest=ref(PREP/path)['sha256']
        if digest in records:records[digest]['classification']='profile_timer_in_source41_precharge'
    seconds=sum(r['seconds'] for r in records.values() if r['classification']=='unsettled')
    require(seconds>=0,'Preparation timing reconciliation is negative')
    calls=[]
    for row in catalog:
        count=int(row.get('data_calls',{}).get('mysql_queries',0))
        if count:calls.append(dict(receipt_ref=row['ref'],data_calls=count))
    margin=read_json(PREP/'extended-margin-targets-v2/extension.json')
    calls.append(dict(receipt_ref=ref(PREP/'extended-margin-targets-v2/extension.json'),data_calls=margin['queries']))
    context=read_json(PREP/'constituent-context-v1/context.json')
    calls.append(dict(receipt_ref=ref(PREP/'constituent-context-v1/context.json'),data_calls=context['new_mysql_queries']))
    require(sum(r['data_calls'] for r in calls)==173,'Inspect preparation source-call reconciliation')
    return dict(seconds=seconds,data_calls=173,records=list(records.values()),source_call_records=calls,
        already_settled_profile_seconds=source41['supplemental_preparation_seconds'],profile_charge_ref=ref(PREP/'recent-source-request-plan-v4.json'),
        boundary='Recorded command timers only; nested component timers and already settled admission receipts are excluded. The prior169-call summary omitted four margin SELECTs stored under queries instead of mysql_queries. Source41/42 provider and documentation calls are already charged and are not repeated. Assistant reasoning, unmetered read-only shell overhead and review prose have no fabricated exact duration.')

def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state'];before=deepcopy(state['used'])
    require(state['lease'] is None,'Finalization needs all execution leases resolved')
    summary=read_json(FINAL/'final-coverage/summary.json')
    require(summary['status']=='complete_result_coverage' and summary['required_definition_cohort_paths']==34578
        and summary['execution_counts'].get('pending',0)==0,'Coverage is incomplete')
    for name in ['early-reviewed-latest.json','framework-reviewed-latest.json','recent-reviewed-latest.json','special-reviewed-latest.json']:
        require((OUT/name).exists(),'Subset review missing',name=name)
    usage=preparation_usage();proposal=OUT/'finalization-proposal';proposal.mkdir()
    write_json(proposal/'preparation-usage.json',usage)
    archive_reservation=sum(p.stat().st_size for folder in [PREP,FINAL,proposal] for p in folder.rglob('*') if p.is_file())+134217728
    mandate=deepcopy(ledger.mandate(state))
    search=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','trend_following',
        '--query','historical capital source repair','--limit','4'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    write_json(proposal/'history.json',json.loads(search.stdout))
    direction='trend-history-final-coverage-archive';trial='TREND-HISTORY-FINALIZATION-53'
    ledger.direction(dict(direction_id=direction,mechanism='Complete the existing historical coverage and evidence archive',
        difference='No new mechanism, candidate returns, source query or economic comparison. Settle recorded preparation and verify retrieval.',
        scope=dict(assets=mandate['constraints']['assets'],holding_sessions=1,max_gross=1.,tushare_points=8000),
        data_status='available',first_falsifier='A missing path, source explanation, review or immutable evidence object prevents completion.',
        priority_reason='Close the already authorized678-definition request after actual execution and review.',
        memory_query='historical capital source repair',memory_application='Preserve every historical failure, source block, repair charge and unexecuted optional control.',
        history_refs=[ref(proposal/'history.json'),ref(FINAL/'final-coverage/summary.json'),ref(proposal/'preparation-usage.json')]))
    ledger.decide(dict(mode='focused',direction_id=direction,reason='Archive the complete fixed coverage and settle remaining recorded preparation.',
        next_action='Verify NAS retrieval from another working directory, bind the final report, then pause.'))
    ledger.plan(dict(trial_id=trial,direction_id=direction,kind='diagnostic',stage='base_reconciliation',diagnostic_code_ref=ref(__file__),
        window=dict(start='2020-08-13',end='2026-09-08'),data_refs=[ref(proposal/'preparation-usage.json'),ref(FINAL/'final-coverage/summary.json')],
        diagnostic_question='Is every required historical path represented by an audited result or explicit execution/source evidence, and is its evidence retrievable?',
        resources=dict(seconds=12000.,data_calls=173,storage_bytes=archive_reservation),expected='Complete34578-path evidence coverage; zero formal promotions.',
        falsifier='Any missing scope, false zero return, unresolved review or inaccessible archive blocks finalization.',
        memory_application='No statistical, source, capital or budget reset; retain all old and corrected evidence.'))
    lease=ledger.claim(trial,owner='trend-continuous',lease_seconds=3600);root=OUT/trial/lease['token'];root.mkdir(parents=True);started=time.perf_counter()
    try:
        definitions=read_json(FINAL/'final-coverage/definition-index.json');categories=Counter(d['category'] for d in definitions)
        complete_definitions=sum(d['execution_counts'].get('completed_and_audited',0)==51 for d in definitions)
        all17_normal_pass=sum(d['all17_normal_four_pass'] is True for d in definitions)
        labels=dict(completed_and_audited='完成且审计通过',source_blocked='来源缺证',execution_model_blocked='执行模型不支持',
            funding_execution_blocked='资金执行受阻',audit_blocked='审计未通过',execution_error_blocked='原特征或执行链错误')
        counts_text='；'.join(f'{labels.get(k,k)}{v:,}条' for k,v in summary['execution_counts'].items())
        REPORT.mkdir(exist_ok=True)
        lines=['# 678项历史趋势定义：10万元复测','',
            f'已覆盖678个原历史定义、17个独立起账窗口、普通／加倍滑点／T+2三路径，共34,578个结果位置。实际执行状态：{counts_text}。本金均为100,000元，正式替代资格为0。','',
            f'{complete_definitions}个定义具有全部51条实际账户路径，其中{all17_normal_pass}个在全部17个窗口通过普通路径四项固定门槛；{678-complete_definitions}个定义存在至少一条明确缺证或执行受阻路径。普通门槛通过不等于适用控制、来源时点及正式替代资格通过。','',
            '来源缺证、执行模型不支持、资金受阻、审计拒绝及原特征执行链错误分别记录，收益保持N/A。已完成账户的数值失败照常保留；不把工程失败写成策略亏损，也不把期货零手数写成零账户收益。期货等价路径引用实际ETF母账户。','',
            '678项是原历史定义，不是678个独立经济机制。窗口存在重叠，全部属于选择后的历史诊断，未获得新的独立样本外资格。旧本金、旧收益率平均、原代码缺失及来源版本差异，使新旧收益差不能全部归因于本金。','',
            '批次40的473项均未在全部15个旧窗口通过固定门槛。按用户减少过度工程的要求，额外1,740条旧机制控制与近期额外机制置换只保留准备证据；近期执行候选及同总仓位等权控制。Base、现金、原父参照以及已注册早期／T42／期权／路由适用控制按各批次记录保留。未执行的额外控制没有通过结论。','',
            '逐项文件包含原始指标与来源、账户包哈希、窗口收益风险和相对Base结果。费用、资产归因、年度归因及适用控制详见各子批次复盘。全部来源、工程与登记失败、修复证据及累计资源消耗均保留；修复没有放宽审计容差。期权工程现金验收只到2022-12-30，完整来源尝试在2023-01-30触发不支持的到期交割；候选仍按完整窗口尝试并逐路径保留执行阻塞，没有新增交割模型或改用短窗口候选收益。','',
            '| 原类别 | 定义数 |','|---|---:|',*[f'| {k} | {v} |' for k,v in sorted(categories.items())],'',
            '详细入口：[全部路径](definition-cohort-path-index.csv)、[定义汇总](definition-index.json)、[证据索引](final-evidence-index.json)。']
        report=REPORT/'final-review.md';report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        for name in ['definition-cohort-path-index.csv','definition-index.json']:
            shutil.copyfile(FINAL/'final-coverage'/name,REPORT/name)
        write_json(REPORT/'final-evidence-index.json',dict(summary=summary,coverage_evidence_ref=ref(FINAL/'final-coverage/evidence-index.json'),
            preparation_usage_ref=ref(proposal/'preparation-usage.json'),reviews={n:read_json(OUT/n) for n in [
                'early-reviewed-latest.json','framework-reviewed-latest.json','recent-reviewed-latest.json','special-reviewed-latest.json']},
            corrected_review_ref=ref(REPORT/'corrected-review.json'),scope_convergence_ref=ref(FINAL/'scope-convergence/decision.json')))
        bundles=[]
        for folder in [PREP,FINAL,proposal]:
            bundles.append(ledger.store.freeze_tree(folder));ledger.heartbeat(lease['token'],lease_seconds=3600)
        for name in ['final-review.md','definition-cohort-path-index.csv','definition-index.json','final-evidence-index.json']:
            shutil.copyfile(REPORT/name,root/name)
        csv_obj=ledger.store.stage_object(root/'definition-cohort-path-index.csv');ledger.store.register_objects([csv_obj])
        # Use the installed CLI from the old repository, with no worktree PYTHONPATH.
        env=dict(os.environ);env.pop('PYTHONPATH',None)
        result=subprocess.run(['D:/git/quant-research/.venv/Scripts/python.exe','-B','-m','quant_research.cli','storage','object',
            '--sha256',csv_obj['sha256']],cwd='D:/git/backtesting',env=env,capture_output=True,text=True,encoding='utf-8',check=True)
        write_json(root/'cross-cwd-retrieval.json',dict(status='passed',cwd='D:/git/backtesting',sha256=csv_obj['sha256'],cli_result=json.loads(result.stdout)))
        finding=dict(status='passed',coverage=summary,report_ref=ref(root/'final-review.md'),cross_cwd_ref=ref(root/'cross-cwd-retrieval.json'),
            preparation_usage_ref=ref(proposal/'preparation-usage.json'),candidate_returns_computed=0)
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        logical_bytes=sum(p.stat().st_size for folder in [PREP,FINAL,proposal,root] for p in folder.rglob('*') if p.is_file())
        ledger.finish(lease['token'],outcome=dict(finding=finding,evidence_refs=[bundle,*bundles]),
            usage=dict(seconds=time.perf_counter()-started+usage['seconds'],data_calls=usage['data_calls'],storage_bytes=logical_bytes),
            reflection=dict(observed='All34578 required paths are indexed with actual audited results or explicit unavailable-execution evidence; cross-directory NAS retrieval passed.',
                explanation='Fixed historical coverage is complete without omitted-control superiority or formal promotion.',next_action='Pause this completed bounded request.',
                memory_application='Retain every source, economic, execution and infrastructure boundary and all cumulative resource consumption.'))
        current=deepcopy(ledger.mandate(ledger.status()['state']));current['historical_capital_final_review_ref']=ref(root/'summary.json')
        ledger.revise(dict(mandate=current,authorization_ref=current['requirements_ref'],reason='Bind the completed678-definition evidence index and final review; preserve all outcomes, statistical criteria and cumulative budgets.'))
        ledger.decide(dict(mode='paused',reason='The bounded678-definition/17-cohort/three-path historical request is complete and archived.',
            next_action='No pending trial. Any new research requires explicit resumed scope and historical evidence recall.',
            resume_condition='Explicit new research instruction; retain current capital, source qualifications, all failures and cumulative budgets.'))
        handoff=ledger.handoff(compact=True);require(handoff['lease'] is None and not handoff['pending_trials'],'Finalization left pending execution')
        write_json(REPORT/'final-handoff.json',handoff)
        write_json(OUT/'finalized-latest.json',dict(root=str(root),bundle=bundle,report_ref=ref(report),handoff_ref=ref(REPORT/'final-handoff.json')))
        print(json.dumps(dict(status='completed_and_paused',execution_counts=summary['execution_counts'],bundle=bundle['sha256'])),flush=True)
    except BaseException as exc:
        state=ledger.status()['state']
        if state['lease'] and state['lease']['token']==lease['token']:
            ledger.fail(lease['token'],kind='implementation',reason=str(exc))
        raise

if __name__=='__main__':main()
