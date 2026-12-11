"""Collect original results, restore their NAS packages, and close only if ready."""
from pathlib import Path
import argparse
import json
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import reference, session_scope, task_progress, close_session, load_session, economic_review, record_delivery
from quant_research.continuity.contracts import require
from quant_research.core.experiment import canonical_hash
from workflow import context, RUN, MODELS, SLOTS, trial_name
from review import CAUSES


def main(workspace, finish=False):
    root, out, report, ledger = context(workspace)
    state = ledger.status()['state']
    receipt_refs = []
    with session_scope(ledger) as timer, timer.stage('archive_readback'):
        for model in MODELS:
            trial = state['trials'].get(trial_name(model))
            if not trial or trial['status'] != 'completed':
                continue
            bundle = trial['artifact_manifest_ref']
            target = out/'readback'/model
            if not target.exists():
                ledger.store.restore_tree(bundle['sha256'], target)
            manifest = read_json(ledger.store.resolve(bundle['sha256']))
            require(all(file_hash(target/name) == row['sha256'] for name,row in manifest['files'].items()), 'NAS restored bytes differ')
            row = {'trial_id':trial['trial_id'], 'bundle':bundle, 'restored':str(target), 'members':len(manifest['files']), 'all_hashes_passed':True, 'account_manifests':len(list(target.glob('accounts/*/manifest.json')))}
            p = report/'receipts'/(model+'-readback.json')
            if p.exists(): require(read_json(p)==row,'receipt changed')
            else: write_json(p,row)
            receipt_refs.append(reference(p))
    progress = task_progress(ledger)
    write_json(report/'progress.json',progress)
    print(json.dumps({k:progress[k] for k in ('N','M','R','ready')}),flush=True)
    if not finish: return
    require(progress['ready'] and progress['N']>=5 and progress['R']==progress['M'],'round incomplete')
    require(len(receipt_refs)==5,'missing trial archive')
    require(canonical_hash(ledger.mandate(state))==canonical_hash(read_json(out/'mandate-before.json')),'economic mandate changed')
    first = read_json(out/'candidates/downside_overlap/review-order.json')
    require(first['completed_candidate_trials_at_review']==[trial_name('downside_overlap')],'first review happened after later account')
    notes = read_json(report/'economic-conclusions.json')
    summaries=[]
    for model,(name,_) in MODELS.items():
        r=read_json(out/'candidates'/model/'economic-analysis.json')
        pick=lambda role:next(row for row in r['metrics'] if row['role']==role)
        summaries.append({'model':model,'name':name,'slot':SLOTS[model],'classification':'variant','round_number':r['round_number'],'round_key':r['round_key'],'trial_id':r['trial_id'],'mechanism':CAUSES[model],'cohort':r['cohort'],'candidate':pick('candidate:normal'),'base':pick('deployed:normal'),'parent7':pick('control:parent7:normal'),'all_roles':r['metrics'],'comparisons':r['comparisons'],'qualification':r['qualification'],'failed_checks':r['failed_checks'],'economic_conclusion':notes[model],'review_ref':reference(report/'candidates'/model/'review.md'),'analysis_ref':reference(out/'candidates'/model/'economic-analysis.json'),'target_precheck_ref':reference(out/'candidates'/model/'target-precheck.json')})
    result={'run_id':RUN,'round_number':56,'round_key':first.get('round_key', 'task:'+RUN),'progress':{k:progress[k] for k in ('N','M','R','ready')},'formal_replacements':0,'independent_exploration_slots':2,'new_global_family_claims':0,'role_path_count':sum(len(r['all_roles']) for r in summaries),'candidates':summaries,'first_review_ref':reference(out/'candidates/downside_overlap/review-order.json'),'zero_account_failure':'TREND56-DOWNSIDE-OVERLAP','implementation_commit':'18f2cc8939423b83d64d0f17d34387fa39b1feae'}
    write_json(report/'results.json',result)
    pct=lambda x:f'{100*x:.3f}'
    text=f'# 趋势研究56：五候选完整比较，含两项独立探索\n\n任务 `{RUN}`，工程Round9。N={progress["N"]}/5，M={progress["M"]}，R={progress["R"]}，经济复盘100%，正式替代0。研究轮号全56，五个候选、首项修复及continue均沿同round_key；下一新task应57。\n\n'
    text+='[收益前方案](plan.md)冻结2已有改进＋2独立探索＋1灵活；独立指不依附原252日趋势结构，仍是已知价格信息家族variant，不是学术首创或历史全覆盖。每角色10万元、空仓，2020-08-13至2026-09-08共1473会话，原整手/佣金/滑点，普通T+1、双倍滑点、T+2。所有旧窗口已暴露，年度切片不是新cohort。\n\n'
    text+='| 候选 | 名额 | 净年化% | 波动% | 最大回撤幅度% | 对Base年化差pp | 对parent7年化差pp |\n|---|---|---:|---:|---:|---:|---:|\n'
    for r in summaries:
        c=r['candidate'];text+=f'| [{r["name"]}](candidates/{r["model"]}/review.md) | {r["slot"]} | {pct(c["annual_return"])} | {pct(c["annual_volatility"])} | {pct(abs(c["max_drawdown"]))} | {pct(c["base_annual_return_gap"])} | {pct(r["comparisons"]["control:parent7"]["normal"]["annual_return_gap"])} |\n'
    b,p=summaries[0]['base'],summaries[0]['parent7'];text+=f'\n真实部署Base年化{pct(b["annual_return"])}%、波动{pct(b["annual_volatility"])}%、最大回撤{pct(abs(b["max_drawdown"]))}%；七资产历史参考分别{pct(p["annual_return"])}%、{pct(p["annual_volatility"])}%、{pct(abs(p["max_drawdown"]))}%。直接相关冗余父策略及各必要控制的三路径逐项见结果，不把弱Base比较当增量机制证明。\n'
    for r in summaries:text+=f'\n## {r["name"]}\n\n{r["mechanism"]}\n\n{r["economic_conclusion"]}\n\n资格失败：'+', '.join(r['failed_checks'])+'。\n'
    text+='\n## 必要控制的三路径差异\n\n以下均为候选减控制，单位百分点；波动和回撤幅度差为负才表示风险较低。normal=普通T+1，cost=滑点加倍，delay=T+2。全角色绝对指标在各候选metrics.csv和results.json。\n\n| 候选 | 控制 | 路径 | 年化收益差pp | 年化波动差pp | 回撤幅度差pp |\n|---|---|---|---:|---:|---:|\n'
    required_controls={'downside_overlap':['control:parent_corr'],'between_risk':['control:parent_corr'],'overnight_drift':['control:no_trend'],'intraday_reversal':['control:no_trend','control:reverse'],'signal_blend':['control:parent_corr','control:overnight','control:no_trend']}
    for row in summaries:
        for control in required_controls[row['model']]:
            for scenario in ('normal','cost','delay'):
                pair=row['comparisons'][control][scenario]
                text+=f'| {row["name"]} | {control} | {scenario} | {pct(pair["annual_return_gap"])} | {pct(pair["volatility_increment"])} | {pct(pair["drawdown_increment"])} |\n'
    text+='\n## Round9验收与限制\n\nR9-1：新task领取56；五个完成trial和首项repair均56，同round_key；编号未使用工程9或每候选递增。R9-2：收益前固定2＋2＋1，历史原文和输入已核验，两个探索没有252日门，保留I05原件缺失及历史覆盖不全；不能宣称全部新机制。R9-3：真实Base及直接父策略/去方向/反向/组成项的必要控制均完整，首候选先复盘再继续；同目标gross控制重新限仓/限风险可能使暴露更低，实际差异已报告，不冒充强因果识别。\n\n所有回测/worker串行，OMP/MKL/OpenBLAS/NumExpr环境上限为1，没有嵌套agent。一次性provider回执类型错误在收益前发现，原失败零候选账户；旧provider/计划保留，现有repair_of仅修元数据赋值，候选数不增加。准备阶段的失败及补录反思原样保留。第五项登记前另修复去方向控制的可用资产并集，候选及其他角色不变，v2/v3和收益前说明均保留。首项目标预检6638与实际账户6632之差来自最后一日不可执行而省略6个坐标，不是干预次数变化。中央runtime重复登记v51经济条款不变，后续未重复变更或重做代表。\n\n每份trial NAS包异目录恢复并逐成员验SHA通过，见receipts。来源首发、开盘容量、切换、功效与未来确认限制不放宽；生产未变、零正式替代。初次task前阅读时间未补造，最终时钟以公共closeout为准。\n'
    (report/'README.md').write_text(text,encoding='utf-8')
    # Keep the original immediate reviews. Bind the specific final decisions to
    # this existing round report instead of overwriting frozen human evidence.
    for row in summaries:
        candidate_out=out/'candidates'/row['model']
        old=read_json(candidate_out/'economic-review.json')
        analysis={**old['analysis'],'decision':notes[row['model']]}
        binding=economic_review(ledger,trial_id=row['trial_id'],report_ref=reference(report/'README.md'),analysis=analysis,
            evidence_refs=[row['analysis_ref'],row['review_ref'],reference(report/'results.json'),reference(report/'economic-conclusions.json')],output=candidate_out/'economic-review-final.json')
        record_delivery(ledger,item_id=row['trial_id']+'-final-decision',classification='variant',status='completed',trial_id=row['trial_id'],result_ref=row['analysis_ref'],economic_review_ref=binding)
    ledger.decide({'mode':'broad_search','reason':'Authorized Round9 trend research complete: five full comparisons, all economic reviews, no qualified replacement.','next_action':'Read round56 evidence and central history for the next newly authorized task; retain deployed Base.'})
    write_json(report/'handoff.json',ledger.handoff(compact=True))
    refs=receipt_refs+[reference(p) for p in report.glob('*.json')]+[reference(p) for p in (root/'tools/research'/RUN).glob('*.py')]
    refs += [reference(p) for p in (out/'history').glob('*') if p.is_file()]
    refs += [reference(p) for p in out.glob('*.json')] + [reference(p) for p in out.glob('*.log')]
    refs += [reference(p) for p in (out/'candidates').glob('*/*.json')]
    refs += [reference(p) for p in (out/'driver-logs').glob('*.log')]
    refs += [reference(p) for p in (root/'artifacts/continuous-research/trend_following/runs/TREND56-DOWNSIDE-OVERLAP').rglob('*') if p.is_file()]
    receipt=close_session(ledger,evidence_refs=refs,conclusion='Research56 completed five distinct fixed hypotheses and100% economic reviews, including two independent-from-Base explorations. All real-account control paths complete, no formal replacement, no production change.')
    write_json(report/'receipts/closeout.json',receipt)
    body,_,_=load_session(ledger);ref=body['closeout_ref'];resolved=ledger.store.resolve(ref['sha256'])
    require(file_hash(resolved)==ref['sha256'],'closeout object missing')
    write_json(report/'receipts/closeout-object-readback.json',{'run_id':RUN,'closeout_ref':ref,'resolved_path':str(resolved),'sha256_passed':True})
    print(json.dumps({'task_status':receipt.get('task_status'),'report':str(report/'README.md')}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--finish',action='store_true');a=p.parse_args();main(a.workspace,a.finish)
