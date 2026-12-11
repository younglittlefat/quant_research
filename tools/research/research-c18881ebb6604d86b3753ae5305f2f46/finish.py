"""Complete round61 only after five original comparisons and every economic review."""
from pathlib import Path
import argparse
import json
import shutil
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference, load_session, task_progress, close_session, session_scope
from quant_research.core.experiment import canonical_hash
from workflow_v2 import context, RUN, MODELS, SLOTS, trial_name


def main(workspace):
    root, out, report, ledger = context(workspace)
    task, session_path, _ = load_session(ledger)
    require(task['status']=='active' and task['round_number']==61, 'wrong active task')
    progress = task_progress(ledger)
    require(progress['ready'] and progress['N']>=5 and progress['R']==progress['M']==5,
            'five original comparisons and all reviews required')
    state=ledger.status()['state']
    require(canonical_hash(ledger.mandate(state))==canonical_hash(read_json(out/'mandate-before.json')),
            'economic mandate changed')
    first=read_json(out/'candidates/coloss_budget/review-order.json')
    require(first['completed_candidate_trials_at_review']==[trial_name('coloss_budget')],
            'first completed candidate was not immediately reviewed')
    decisions={model:(report/'candidates'/model/'decision.txt').read_text(encoding='utf8').strip() for model in MODELS}
    write_json(report/'economic-conclusions.json',decisions)
    summaries=[];readbacks=[];account_ids=set();computed_roles=0;reused_roles=0
    with session_scope(ledger) as timer, timer.stage('archive_readback'):
        for model in MODELS:
            trial=state['trials'][trial_name(model)]
            require(trial['status']=='completed', 'trial incomplete')
            bundle=trial['artifact_manifest_ref']; destination=out/'readback'/model
            if not destination.exists(): ledger.store.restore_tree(bundle['sha256'],destination)
            manifest=read_json(ledger.store.resolve(bundle['sha256']))
            require(all(file_hash(destination/name)==row['sha256'] for name,row in manifest['files'].items()),
                    'trial archive hash differs')
            books=read_json(destination/'accounts.json')['accounts']; native=RunStore(destination)
            for role,row in books.items():
                native.load_account(row['account_id'],row['identity'],required=True)
                account_ids.add(row['account_id'])
                computed_roles += int(not row['reused'])
                reused_roles += int(row['reused'])
            receipt={'trial_id':trial['trial_id'],'bundle':bundle,'restored':str(destination),
                'members':len(manifest['files']),'role_paths':len(books),
                'native_account_readbacks':len(books),'all_hashes_passed':True}
            rp=report/'receipts'/(model+'-readback.json');rp.parent.mkdir(parents=True,exist_ok=True)
            write_json(rp,receipt);readbacks.append(reference(rp))
            a=read_json(out/'candidates'/model/'economic-analysis.json')
            pick=lambda role:next(row for row in a['metrics'] if row['role']==role)
            summaries.append({'model':model,'name':MODELS[model][0],'slot':SLOTS[model],
                'classification':'variant','trial_id':trial['trial_id'],
                'candidate':pick('candidate:normal'),'base':pick('deployed:normal'),
                'parent7':pick('control:parent7:normal'),'parent_corr':pick('control:parent_corr:normal'),
                'all_roles':a['metrics'],'comparisons':a['comparisons'],
                'qualification':a['qualification'],'failed_checks':a['failed_checks'],
                'decision':decisions[model],'review_ref':reference(report/'candidates'/model/'review.md'),
                'economic_review_ref':reference(out/'candidates'/model/('economic-review.json')),
                'analysis_ref':reference(out/'candidates'/model/'economic-analysis.json'),
                'evaluation_ref':trial['evaluation_ref'],'artifact_manifest_ref':bundle})
    result={'run_id':RUN,'round_number':61,'round_key':task['round_key'],
        'progress':{k:progress[k] for k in ('N','M','R','ready')},'formal_replacements':0,
        'tests_ref':reference(report/'receipts/tests.json'),
        'total_distinct_related_tests':57,
        'additional_tests_refs':[reference(report/'receipts/receipt-regression-tests.json'),reference(report/'receipts/rotation-regression-tests.json')],
        'role_path_count':sum(len(s['all_roles']) for s in summaries),
        'unique_comparison_accounts':len(account_ids),
        'computed_role_paths':computed_roles,'reused_role_paths':reused_roles,
        'representative_new_accounts':1,
        'zero_account_infrastructure_failure':'TREND61-COLOSS-BUDGET',
        'correction_refs':[reference(report/'implementation-error.md'),
            reference(report/'operational-followup.md'),
            reference(report/'candidates/coloss_budget/rotation-correction.md'),
            reference(out/'candidates/coloss_budget/rotation-correction.json'),
            reference(report/'candidates/gap_risk/wording-correction.md')],
        'all_role_participation_ref':reference(report/'actual-participation.json'),
        'base_control_definition_ref':reference(report/'base-controls.md'),
        'candidates':summaries,'economic_mandate_unchanged':True}
    write_json(report/'results.json',result);write_json(report/'progress.json',progress)
    fmt=lambda x:f'{100*x:.3f}'
    text=f'# 趋势研究61：五项完整同cohort比较与经济复盘\n\n中央任务 {RUN}，轮号61；N/M/R=5/5/5，正式替代0，生产策略不变。'
    text+='[收益前冻结方案](plan.md)包含两项第60轮改进、两项独立探索及一项灵活机制。每个角色10万元空仓独立起账，'
    text+='2020-08-13至2026-09-08共1473会话；普通T+1、双滑点、T+2均为原生账户。历史窗口已经暴露，不能作为未来确认。\n\n'
    text+='| 候选 | 类型 | 年化收益 | 年化波动 | 最大回撤幅度 | 对真实Base年化差 | 对强parent_corr年化差 | 科学资格 |\n'
    text+='|---|---|---:|---:|---:|---:|---:|---|\n'
    for item in summaries:
        c=item['candidate']; strong=item['comparisons']['control:parent_corr']['normal']
        text+=f"| [{item['name']}](candidates/{item['model']}/review.md) | {item['slot']} | {fmt(c['annual_return'])}% | {fmt(c['annual_volatility'])}% | {fmt(abs(c['max_drawdown']))}% | {fmt(c['base_annual_return_gap'])}pp | {fmt(strong['annual_return_gap'])}pp | 未通过 |\n"
    text+=f'五项共{computed_roles}个新计算角色路径、{reused_roles}个复用角色路径、{len(account_ids)}个唯一账户身份；代表验证另新算1账户。重复身份不记作缓存节省。\n'
    base=summaries[0]['base'];strong=summaries[0]['parent_corr']
    text+=f"\n同cohort真实部署Base为{fmt(base['annual_return'])}%年化收益、{fmt(base['annual_volatility'])}%年化波动、{fmt(abs(base['max_drawdown']))}%最大回撤幅度。"
    text+=f"强历史parent_corr为{fmt(strong['annual_return'])}%/{fmt(strong['annual_volatility'])}%/{fmt(abs(strong['max_drawdown']))}%；它不是部署Base。\n"
    for item in summaries:
        text+=f"\n## {item['name']}\n\n{item['decision']}\n\n原评价失败项："+', '.join(item['failed_checks'])+'。\n'
    text+='\n## 机制、账本和资格边界\n\n[真实Base与强父的源码定义](base-controls.md)；[全部角色实际参与](actual-participation.md)；[第四项措辞勘误](candidates/gap_risk/wording-correction.md)：原显著为负仅为数值负差，不是相对反向控制的统计显著性结论。\n\n'
    text+='共同下跌预算保留60轮低相关选择，改变联合负收益日频率风险权重；路径稳健性从63日路径中删除一个最大正收益日后重新排名。第三项价格变化/金额缓和另有去金额绝对变化控制；第四项隔夜平方移动占比不等于总方差贡献，第五项全日A/V是成交均价代理，不是逐笔VWAP或主动资金流。\n\n'
    text+='全部7ETF候选与parent7、parent_corr同池，只有相对真实部署Base存在7对20池差；同池父差要从入选、实际仓位、现金、成本与贡献解释。目标变化不等于成交干预，指标相关也不证明因果。\n\n'
    text+='首项目標预检发现receipt DataFrame标量update错误，原TREND61-COLOSS-BUDGET正式infrastructure_failure后零账户abandoned；原字节和失败保留，修复链REPAIR1只改输出元数据，五个有效候选不加重试数。与58轮同类历史错误重复，不声称零错误或长期效率提升。只读检索的路径/语法报错同样保留说明。见[错误说明](implementation-error.md)和[操作问题与防复发补充](operational-followup.md)。\n\n'
    text+='辅助持仓集合切换计数曾因日期类型错配误报0，首项原件保留，已对21角色原账只读更正；候选和精确父均42次。逐资产买卖、公共v2摘要与全部经济结论不变。见[首项集合计数勘误](candidates/coloss_budget/rotation-correction.md)。真实provider的6项输出回归加2项日期回归，连同原49项共57个不同相关测试通过。\n\n'
    text+='全部结果为已暴露修订版历史。原生cash_after/NAV定义严格现金，receivables单列；新规则期是同账户切片，不重起账。'
    text+='源形成点数、目标差、实际成交、相对Base有效干预块、独立事件和功效分开。首发PIT、开盘容量、未来126交易日、20日影子及切换评审门均未闭合；'
    text+='旧历史数值优于Base不赋予认证或生产替代资格。全部trial账户已从NAS异目录逐SHA及原生load_account回读，结案与最终时钟回执见receipts。\n'
    (report/'README.md').write_text(text,encoding='utf-8')
    ledger.decide({'mode':'broad_search','reason':'Round61 five complete substantive candidates and all economic reviews; no certified replacement.',
        'next_action':'Preserve Round61 originals. Any future task must independently address PIT/capacity/power/future/shadow before promotion; read all five reviews and cumulative exposure.'})
    write_json(report/'handoff.json',ledger.handoff(compact=True))
    shutil.copyfile(session_path,out/'session-before-closeout.json')
    extra=[]
    for name,source in [('code',root/'tools/research'/RUN),('reports',report)]:
        bundle=ledger.store.freeze_tree(source); destination=out/'durable-readback'/name
        if not destination.exists(): ledger.store.restore_tree(bundle['sha256'],destination)
        members=read_json(ledger.store.resolve(bundle['sha256']))['files']
        require(all(file_hash(destination/rel)==row['sha256'] for rel,row in members.items()),'code/report readback failed')
        extra.append({'kind':name,'bundle':bundle,'restored':str(destination),'members':len(members),'all_hashes_passed':True})
    write_json(report/'receipts/code-report-readback.json',{'snapshots':extra})
    paths=[p for p in report.rglob('*') if p.is_file()]+list((root/'tools/research'/RUN).glob('*.py'))
    paths += [p for p in out.glob('*') if p.is_file() and p.name!='session.json' and p.suffix!='.jsonl']
    for name in ('history','candidates','representative'):
        paths += [p for p in (out/name).rglob('*') if p.is_file() and p.suffix!='.jsonl']
    receipt=close_session(ledger,evidence_refs=[reference(p) for p in sorted(set(paths))],
        conclusion='Round61 five distinct complete same-cohort historical trend comparisons and all five economic reviews, no qualified replacement or production change.')
    rp=report/'receipts/closeout.json';write_json(rp,receipt)
    body,_,_=load_session(ledger);final_ref=body['closeout_ref']
    destination=out/'final-readback/closeout.json';destination.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ledger.store.resolve(final_ref['sha256']),destination)
    require(file_hash(destination)==final_ref['sha256'],'final closeout NAS byte mismatch')
    clock_ref=receipt['final_clock']
    clock_path=out/'final-readback/timing.jsonl'
    shutil.copyfile(ledger.store.resolve(clock_ref['sha256']),clock_path)
    require(file_hash(clock_path)==clock_ref['sha256'],'final clock NAS byte mismatch')
    final_state=ledger.status()['state']
    pending=[k for k,t in final_state['trials'].items() if t['status'] in ('planned','retryable','running')]
    require(body['status']=='completed' and not pending and final_state['lease'] is None,'central state not closed')
    final={'run_id':RUN,'round_number':61,'round_key':body['round_key'],'task_status':body['status'],
        'closeout_ref':final_ref,'archive':receipt['archive'],'progress':result['progress'],
        'final_clock_ref':clock_ref,'final_timing':receipt['final_timing'],'final_clock_restored':str(clock_path),
        'lease':final_state['lease'],'pending_trials':pending,'mode':final_state['mode'],
        'closeout_restored':str(destination),'trial_readback_refs':readbacks,
        'code_report_readback_ref':reference(report/'receipts/code-report-readback.json'),
        'economic_mandate_unchanged':True,'production_changed':False}
    path=report/'receipts/final-verification.json';write_json(path,final)
    ledger.store.register_objects([ledger.store.stage_object(path,file_hash(path))])
    require(file_hash(ledger.store.resolve(file_hash(path)))==file_hash(path),'final receipt NAS readback failed')
    print(json.dumps({'run_id':RUN,'status':body['status'],'progress':result['progress'],
        'closeout_ref':final_ref,'final_verification_ref':reference(path)},ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--workspace',required=True)
    main(parser.parse_args().workspace)
