"""Complete round59 only after five original comparisons and every economic review."""
from pathlib import Path
import argparse
import json
import shutil
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference, load_session, task_progress, close_session, session_scope
from quant_research.core.experiment import canonical_hash
from workflow import context, RUN, MODELS, SLOTS, trial_name


def main(workspace):
    root, out, report, ledger = context(workspace)
    task, session_path, _ = load_session(ledger)
    require(task['status']=='active' and task['round_number']==59, 'wrong active task')
    progress = task_progress(ledger)
    require(progress['ready'] and progress['N']>=5 and progress['R']==progress['M']==5,
            'five original comparisons and all reviews required')
    state=ledger.status()['state']
    require(canonical_hash(ledger.mandate(state))==canonical_hash(read_json(out/'mandate-before.json')),
            'economic mandate changed')
    first=read_json(out/'candidates/relief_direction/review-order.json')
    require(first['completed_candidate_trials_at_review']==[trial_name('relief_direction')],
            'first completed candidate was not immediately reviewed')
    decisions=read_json(report/'economic-conclusions.json')
    summaries=[];readbacks=[];account_ids=set()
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
                'economic_review_ref':reference(out/'candidates'/model/('economic-review-v2.json' if model in ('relief_direction','range_consensus') else 'economic-review.json')),
                'analysis_ref':reference(out/'candidates'/model/'economic-analysis.json'),
                'evaluation_ref':trial['evaluation_ref'],'artifact_manifest_ref':bundle})
    result={'run_id':RUN,'round_number':59,'round_key':task['round_key'],
        'progress':{k:progress[k] for k in ('N','M','R','ready')},'formal_replacements':0,
        'role_path_count':sum(len(s['all_roles']) for s in summaries),
        'unique_comparison_accounts':len(account_ids),
        'v1_reviews_preserved':2,'v2_corrections':2,'representative_new_accounts':0,
        'candidates':summaries,'economic_mandate_unchanged':True}
    write_json(report/'results.json',result);write_json(report/'progress.json',progress)
    fmt=lambda x:f'{100*x:.3f}'
    text=f'# 趋势研究59：五项同cohort比较与经济复盘\n\n中央任务 `{RUN}`，轮号59；N/M/R=5/5/5，正式替代0，生产策略不变。'
    text+='[收益前冻结方案](plan.md)包含两项第58轮改进、两项独立探索和一项灵活机制；旧历史已暴露，不能转为未来确认。'
    text+='每角色10万元空仓独立起账，2020-08-13—2026-09-08共1473会话；普通T+1、双滑点与T+2均为完整原生账户。'
    text+='真实部署Base有20资产，候选七宏观ETF；资产池、现金和风险差异在逐候选复盘中解释。\n\n'
    text+='| 候选 | 类型 | 年化收益 | 年化波动 | 最大回撤幅度 | 对真实Base年化差 | 对强父年化差 | 科学资格 |\n|---|---|---:|---:|---:|---:|---:|---|\n'
    for s in summaries:
        c=s['candidate']; strong=s['comparisons']['control:parent_corr']['normal']; qualified=not s['failed_checks']
        text+=f'| [{s["name"]}](candidates/{s["model"]}/review.md) | {s["slot"]} | {fmt(c["annual_return"])}% | {fmt(c["annual_volatility"])}% | {fmt(abs(c["max_drawdown"]))}% | {fmt(c["base_annual_return_gap"])}pp | {fmt(strong["annual_return_gap"])}pp | {"通过" if qualified else "未通过"} |\n'
    base=summaries[0]['base'];strong=summaries[0]['parent_corr']
    text+=f'\n同cohort真实Base为{fmt(base["annual_return"])}%年化收益、{fmt(base["annual_volatility"])}%年化波动、{fmt(abs(base["max_drawdown"]))}%最大回撤幅度；强历史parent_corr为{fmt(strong["annual_return"])}%/{fmt(strong["annual_volatility"])}%/{fmt(abs(strong["max_drawdown"]))}%。强历史参照不是部署Base。\n'
    for s in summaries:
        text+=f'\n## {s["name"]}\n\n{s["decision"]}\n\n失败项：'+', '.join(s['failed_checks'])+'。\n'
    text+='\n## 历史判断、原生账表与资格边界\n\n第58轮波动缓和风险问题在第一项固定正向确认下被削弱，但仓位与现金差仍未排除；第58轮区间位置的多数日确认在第二项降低风险同时显著损失收益，不能支持该固定改善。后三项分别检验偏度、横截面相对强势和收益序列连续性，其正负结果仅约束各自固定实现。逐项真实订单、资产贡献、成本、坏阶段与对照见候选review。\n\n'
    text+='公共摘要v2从原生cash_after/NAV计算严格现金比例，从原生持仓和公司行动重建损益；前两项v1原文未改，新增[波动缓和更正](candidates/relief_direction/summary-v2-correction.md)和[区间位置更正](candidates/range_consensus/summary-v2-correction.md)。旧“1−实仓”含应收款，不等于严格现金。旧源码SHA冲突通过已登记NAS精确原件兼容读取，原trial和账户不重算。新规则执行期仅是原账户的描述切片，非独立起账。\n\n'
    text+='所有原功效、PIT、开盘容量、未来126交易日、20日影子与切换门保留。历史数值优于真实Base不等于可正式替代；没有用户授权的生产切换。所有trial账户包已从NAS异目录逐SHA和原生load_account回读，最终回执见receipts。\n'
    (report/'README.md').write_text(text,encoding='utf-8')
    ledger.decide({'mode':'broad_search','reason':'Round59 five complete substantive candidates and all economic reviews; no certified replacement.',
        'next_action':'Preserve Round59 originals. Any future task must obtain independent PIT/capacity/future/shadow evidence before promotion; first read these reviews and cumulative exposure.'})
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
    for name in ('history','candidates','representative','representative-v2','representative-v3'):
        paths += [p for p in (out/name).rglob('*') if p.is_file() and p.suffix!='.jsonl']
    receipt=close_session(ledger,evidence_refs=[reference(p) for p in sorted(set(paths))],
        conclusion='Round59 five distinct complete same-cohort historical trend comparisons and all five economic reviews; original v1 and corrected v2 summaries preserved, no qualified replacement or production change.')
    rp=report/'receipts/closeout.json';write_json(rp,receipt)
    body,_,_=load_session(ledger);final_ref=body['closeout_ref']
    destination=out/'final-readback/closeout.json';destination.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ledger.store.resolve(final_ref['sha256']),destination)
    require(file_hash(destination)==final_ref['sha256'],'final closeout NAS byte mismatch')
    final_state=ledger.status()['state']
    pending=[k for k,t in final_state['trials'].items() if t['status'] in ('planned','retryable','running')]
    require(body['status']=='completed' and not pending and final_state['lease'] is None,'central state not closed')
    final={'run_id':RUN,'round_number':59,'round_key':body['round_key'],'task_status':body['status'],
        'closeout_ref':final_ref,'archive':receipt['archive'],'progress':result['progress'],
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
