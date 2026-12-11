"""Restore original completed accounts, bind conclusions, and close the one task."""
from pathlib import Path
import argparse
import json
import shutil
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference,load_session,task_progress,close_session,session_scope
from quant_research.core.experiment import canonical_hash
from workflow import context,RUN,MODELS,SLOTS,trial_name
from review import CAUSES


def main(workspace):
    root,out,report,ledger=context(workspace)
    task,session_path,_=load_session(ledger)
    require(task['status']=='active','do not overwrite closed task')
    progress=task_progress(ledger)
    require(progress['ready'] and progress['N']>=5 and progress['R']==progress['M']==5,'incomplete research')
    state=ledger.status()['state']
    require(canonical_hash(ledger.mandate(state))==canonical_hash(read_json(out/'mandate-before.json')),'mandate changed')
    first=read_json(out/'candidates/redistribute/review-order.json')
    require(first['completed_candidate_trials_at_review']==[trial_name('redistribute')],'first review was late')
    notes=read_json(report/'economic-conclusions.json');summaries=[];receipts=[]
    with session_scope(ledger) as timer,timer.stage('archive_readback'):
        for model in MODELS:
            t=state['trials'][trial_name(model)]
            require(t['status']=='completed','trial incomplete')
            bundle=t['artifact_manifest_ref'];dest=out/'readback'/model
            if not dest.exists():ledger.store.restore_tree(bundle['sha256'],dest)
            manifest=read_json(ledger.store.resolve(bundle['sha256']))
            require(all(file_hash(dest/name)==item['sha256'] for name,item in manifest['files'].items()),'archive byte mismatch')
            receipt={'trial_id':t['trial_id'],'bundle':bundle,'restored':str(dest),'members':len(manifest['files']),'all_hashes_passed':True,'account_manifests':len(list(dest.glob('accounts/*/manifest.json')))}
            rp=report/'receipts'/(model+'-readback.json');write_json(rp,receipt);receipts.append(reference(rp))
            a=read_json(out/'candidates'/model/'economic-analysis.json');pick=lambda role:next(x for x in a['metrics'] if x['role']==role)
            summaries.append({'model':model,'name':MODELS[model][0],'slot':SLOTS[model],'classification':'variant','trial_id':t['trial_id'],'round_number':57,'round_key':task['round_key'],'mechanism':CAUSES[model],'cohort':a['cohort'],'candidate':pick('candidate:normal'),'base':pick('deployed:normal'),'parent7':pick('control:parent7:normal'),'parent_corr':pick('control:parent_corr:normal'),'all_roles':a['metrics'],'comparisons':a['comparisons'],'failed_checks':a['failed_checks'],'qualification':a['qualification'],'economic_conclusion':notes[model],'review_ref':reference(report/'candidates'/model/'review.md'),'analysis_ref':reference(out/'candidates'/model/'economic-analysis.json'),'target_precheck_ref':reference(out/'candidates'/model/'target-precheck.json'),'evaluation_ref':t['evaluation_ref'],'artifact_manifest_ref':bundle})
    result={'run_id':RUN,'round_number':57,'round_key':task['round_key'],'progress':{k:progress[k] for k in ('N','M','R','ready')},'formal_replacements':0,'independent_exploration_slots':2,'new_global_family_claims':0,'role_path_count':sum(len(s['all_roles']) for s in summaries),'candidates':summaries,'first_review_ref':reference(out/'candidates/redistribute/review-order.json'),'economic_mandate_unchanged':True}
    write_json(report/'results.json',result);write_json(report/'progress.json',progress)
    pct=lambda v:f'{100*v:.3f}'
    text=f'# 趋势研究57：五候选与全部经济复盘\n\n任务`{RUN}`；N=5/5，M=5，R=5，经济复盘100%，正式替代0。用户新一轮研究，由全新subagent完成，所有回测进程串行、BLAS单线程，无嵌套agent。全部候选沿task领取的57及同一round_key。\n\n'
    text+='[收益前固定方案](plan.md)：2已有改进＋2独立探索＋1交集候选。ERC明确沿用I27已有机制到当前父策略，不声称新家族。历史缺原件不等于证明未重复；五项均variant，两个独立方向指脱离252日趋势结构。\n\n每角色100000元空仓，2020-08-13至2026-09-08共1473实际会话；候选及机制控制使用七只宏观ETF；部署Base保留自己的20只ETF与原生每日决策，不能把资产池差异误称同池纯信号收益。两强父与候选同七资产范围，帮助判断增量改进。同原执行费用、100股整手及500元最低单。普通T+1、滑点加倍、T+2。年度和滚动片段只是同账户描述，不是新cohort；全部已暴露、当前保留数据版本。\n\n'
    text+='| 策略 | 名额 | 净年化% | 波动% | 最大回撤幅度% | 对Base年化差pp | 对强父年化差pp |\n|---|---|---:|---:|---:|---:|---:|\n'
    for s in summaries:
        c=s['candidate'];text+=f'| [{s["name"]}](candidates/{s["model"]}/review.md) | {s["slot"]} | {pct(c["annual_return"])} | {pct(c["annual_volatility"])} | {pct(abs(c["max_drawdown"]))} | {pct(c["base_annual_return_gap"])} | {pct(s["comparisons"]["control:parent_corr"]["normal"]["annual_return_gap"])} |\n'
    b=summaries[0]['base'];p=summaries[0]['parent_corr'];p7=summaries[0]['parent7']
    text+=f'\n部署Base：年化{pct(b["annual_return"])}%、波动{pct(b["annual_volatility"])}%、回撤{pct(abs(b["max_drawdown"]))}%。强历史相关冗余父策略：{pct(p["annual_return"])}% / {pct(p["annual_volatility"])}% / {pct(abs(p["max_drawdown"]))}%；原parent7：{pct(p7["annual_return"])}% / {pct(p7["annual_volatility"])}% / {pct(abs(p7["max_drawdown"]))}%。历史参考不替代部署身份。\n'
    for s in summaries:text+=f'\n## {s["name"]}\n\n{CAUSES[s["model"]]}\n\n{s["economic_conclusion"]}\n\n原评价失败项：'+', '.join(s['failed_checks'])+'。\n'
    text+='\n## 关键对照\n\n以下均为候选减控制，单位百分点；风险差负值才代表改善。所有绝对值和费用/持仓信息在各候选metrics.csv及results.json；normal=普通，cost=滑点加倍，delay=T+2。\n\n| 候选 | 控制 | 情景 | 年化收益差pp | 波动差pp | 回撤幅度差pp |\n|---|---|---|---:|---:|---:|\n'
    roles={'redistribute':['control:parent_corr'],'risk_parity':['control:parent_corr'],'relative_reversal':['control:no_trend','control:reverse'],'volume_direction':['control:no_trend','control:equal_direction'],'recovery_intersection':['control:no_trend','control:relative_reversal','control:volume_direction']}
    for s in summaries:
        for role in roles[s['model']]:
            for scenario in ('normal','cost','delay'):
                q=s['comparisons'][role][scenario]
                text+=f'| {s["name"]} | {role} | {scenario} | {pct(q["annual_return_gap"])} | {pct(q["volatility_increment"])} | {pct(q["drawdown_increment"])} |\n'
    text+='\n## 交付与限制\n\n公共预检、真实部署Base的七步代表验证、正式trial与独立worker、全角色全路径审计均执行。首候选完成后先登记经济复盘，其后逐项闭环。全部原始trial包已NAS异目录恢复、逐成员SHA验证，回执见receipts；结案最终状态及对象回读见receipts/final-verification.json。源报告含实际回看、金额单位、缺值边界，不凭字段存在准入。只读过早查询及ERC预检控制台序列化两项小错误保留在[更正说明](precheck-output-correction.md)；均未更改策略或重算账户。\n\n所有比较保留真实的首发PIT、开盘容量、切换、功效和未来确认缺口；收益比部署Base好不等于具备替代资格。功效仍按原1pp效应及20日有效区块计算，不把1473会话或目标坐标当独立样本。生产、原科学门槛及资金合同未改。任务前首次技能/合同阅读没有补造计时；提交与父整合在研究closeout之后单列。\n'
    (report/'README.md').write_text(text,encoding='utf-8')
    ledger.decide({'mode':'broad_search','reason':'New round57 completed five distinct fixed candidates and all economic reviews; no qualified replacement.','next_action':'Read round57 original evidence for next authorized new task; retain deployed Base and prior scientific limits.'})
    write_json(report/'handoff.json',ledger.handoff(compact=True))
    shutil.copyfile(session_path,out/'session-before-closeout.json')
    paths=[p for p in report.rglob('*') if p.is_file()]
    paths+=list((root/'tools/research'/RUN).glob('*.py'))
    paths += [p for p in out.glob('*.json') if p.name!='session.json']
    for directory in ('history','candidates','representative','representative-reference'):
        paths += [p for p in (out/directory).rglob('*') if p.is_file() and p.suffix!='.jsonl']
    # No active redirected driver log and no mutable live session are frozen.
    receipt=close_session(ledger,evidence_refs=[reference(p) for p in sorted(set(paths))],conclusion='Round57 completed five different full same-cohort comparisons and100% economic reviews; no qualified replacement, production unchanged. Strong parents and meaningful removal controls preserved.')
    write_json(report/'receipts/closeout.json',receipt)
    body,_,_=load_session(ledger);ref=body['closeout_ref'];source=ledger.store.resolve(ref['sha256']);target=out/'final-readback/closeout.json';target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    require(file_hash(target)==ref['sha256'],'final closeout readback differs')
    state=ledger.status()['state'];pending=[key for key,t in state['trials'].items() if t['status'] in ('planned','running','retryable')]
    final={'run_id':RUN,'round_number':57,'round_key':body['round_key'],'task_status':body['status'],'closeout_ref':ref,'archive':receipt['archive'],'progress':result['progress'],'lease':state['lease'],'pending_trials':pending,'mode':state['mode'],'closeout_restored':str(target),'trial_readback_refs':receipts,'economic_mandate_unchanged':True,'production_changed':False}
    require(body['status']=='completed' and not pending and state['lease'] is None,'incomplete final state')
    p=report/'receipts/final-verification.json';write_json(p,final);obj=ledger.store.stage_object(p,file_hash(p));ledger.store.register_objects([obj]);require(file_hash(ledger.store.resolve(file_hash(p)))==file_hash(p),'final verification archive failed')
    print(json.dumps({'run_id':RUN,'status':body['status'],'closeout_ref':ref,'final_verification_ref':reference(p)}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);main(p.parse_args().workspace)
