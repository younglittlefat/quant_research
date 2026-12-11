"""Seal reports and verify native books, source bytes and NAS before central closeout."""
from pathlib import Path
import json
import shutil
import sys
from study_v2 import *
from quant_research.adapters.storage import file_hash
from quant_research.adapters.research_efficiency import summarize as summarize_timing
from review import LABELS, pct, pp


def summarize():
    l=ledger(); progress=session.task_progress(l)
    assert progress['N']==progress['M']==progress['R']==5 and progress['ready']
    write_json(REPORT/'acceptance-progress.json',progress)
    rows=[read_json(REPORT/'candidates'/r['item_id']/'economic-details.json') for r in CANDIDATES]
    write_json(REPORT/'metrics-index.json',rows)
    body,path,_=session.load_session(l)
    timing=summarize_timing(session.task_logs(body,path))
    write_json(REPORT/'receipts/timing-before-closeout.json',timing)
    roles=[];unique=set();new=0;reused=0
    for row in CANDIDATES:
        result=read_json(CAMPAIGN/LANE/'items'/row['item_id']/'result.json')
        for role,v in {**result['accounts'],**result['base_accounts']}.items():
            unique.add(v['account_id']);roles.append({'item_id':row['item_id'],'role':role,'account_id':v['account_id'],'reused':v['reused']})
        for role,v in result['accounts'].items():
            new+=int(not v['reused']);reused+=int(v['reused'])
        for role,v in result['base_accounts'].items():
            if role not in result['base_equivalences']:
                new+=int(not v['reused']);reused+=int(v['reused'])
    write_json(REPORT/'receipts/account-inventory.json',{'roles':roles,'role_paths':len(roles),'unique_account_ids':len(unique),'new_account_records':new,'reused_account_records':reused,'checkpoint_reads_excluded':True,'representative_excluded':True,'complete_comparisons':5,'abandoned_preaccount_designs':1})
    base=rows[0]['primary']['control']
    lines=['# FSTA 第9轮研究与经济复盘','',
        '任务 `'+RUN+'`，中央 round_number=9。完成5个不同候选完整比较，N/M/R=5/5/5、经济复盘100%。正式替代0；研究Base `fsta_nonbank_equal_weight_control_v1` 保留，仅是历史研究比较对象。','',
        '同cohort：2017-01-03—2026-06-09，2288交易日、113原月度形成，1亿元空仓起账；日频信号滞后一会话，年度财报公告后下一交易日且报告不超过550日，T+1复权开盘，原连续份额/一次性订单，无提款。新规则首次信号2017-01-26，执行期分母按原账另列，不重新起账。全窗和旧15家族曝光保留。','',
        '原14角色、5个真实Base费用/延迟场景保持；额外direct_parent角色逐项单独核验，原assess_native只接收精确原14角色/audits。01父为残差标准差，02父为未归一化下跌冲击差，05父为最新股息carry；03/04为Base去机制对照。Base与其他账户身份不相同就独立执行，不因目标相同宣称同ID。金融/银行使用其已准入原生PIT池，候选仍严格94只非银历史资产池。','',
        '选题分配：01/02历史实质改进、03盈利水平与04上涨日广度两个独立经济问题、05灵活股息价格门。五项均如实标注母机制variant；独立选题不等于首次发现。没有新增FIRE式矩阵。','',
        f"Base年化{pct(base['annual_return'])}、波动{pct(base['annual_volatility'])}、最大回撤{pct(base['max_drawdown'])}、Sharpe{base['sharpe']:.4f}。收益差为候选减Base，父差为候选减必要父；回撤为负数。",'',
        '| 候选 | 年化净收益 | Base差 | 父差 | 年化波动 | 最大回撤 | 费用万元 | 判断 |',
        '|---|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        p=r['primary'];c=p['candidate']
        lines.append(f"| [{r['item_id']} {r['name']}](candidates/{r['item_id']}/review.md) | {pct(c['annual_return'])} | {pp(p['annual_return_gap'])} | {pp(r['direct_parent']['annual_return_gap'])} | {pct(c['annual_volatility'])} | {pct(c['max_drawdown'])} | {r['candidate_account']['total_cost_cny']/10000:.4f} | {r['history_judgment']}；未获资格 |")
    lines += ['','原资格逐项实际运行。未满足项与50bps/T+2、反向/随机、近两年、固定三段、容量等见每项报告。统计功效未计算；family_confirmed=False是旧家族/未来独立样本的边界，不冒充数值功效结论。ROE候选首发财报修订链缺失，point_in_time_certified=False。','',
        '组合收益、机制相对父增量、资产池、平均现金、费用、坏阶段和尾部风险分别解释。净PnL按期末持仓市值−净买入−综合交易成本对平，排名只包括实际参与资产。20bps为成交额综合成本，原账没有佣金与税款拆分。公共v2摘要保留全期/新规则真实分母；其资产分类为unknown，原生逐资产PnL字段为空。FSTA专门净PnL归因见economic-details，未把公共摘要缺失当成零贡献，也未静默改写摘要。','',
        '真实问题与更正：原公共检查误把合同21日摘要作为固定间隔，候选/必要控制无收益probe被拒；父公共修复改为精确核原快照113个月末，不改科学门。同步期间一次freeze被runtime preflight正常拦截，0账户；原日志观察保留。原第五项正股息覆盖在数据中发现有限值全正、无零值，退化成缺失排序，收益前弃选且不计N/M；study.py/designs.json与源分布原件保留，study_v2/designs-v2冻结价格下跌陷阱式后才执行。 最终只读核验初版verify.py漏向Base传播配对signal_start，保留原件和失败日志；verify_v2.py按公共delivery的pairs匹配起点修正，仅重读摘要，不改原账或已封复盘。一次schema诊断把comparisons列表误当字典已更正，无经济执行。','',
        '首项完整比较后先完成六方面经济复盘，再执行后续；各候选逐项复盘，不从首份复制经济判断。所有实际尝试均保留，未通过资格仍完成经济解释。','',
        '公共月末修复由父运行88项公共测试（覆盖此前77，不相加）。本轮私有脚本控制字符扫描、py_compile与6项针对性FSTA/现金舍入测试通过；重复运行不重复计数。七步代表账户、原账NAS异目录回读、源快照SHA及support回读见receipts。结案成功及最终真实时钟见receipts/closeout.json；结案前耗时快照不等于最终时钟。task计时前的环境核验和初始入口阅读时间缺口保持未知，不补估。','',
        f"账户清单：{len(roles)}角色引用、{len(unique)}唯一账户ID，候选完整比较5次；新建/复用记录{new}/{reused}（排除后续检查点重复读取及代表账户）。正式部署/账户生产行为未变更。",'']
    (REPORT/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'roles':len(roles),'unique_accounts':len(unique),'new':new,'reused':reused}))


def archive():
    l=ledger();s=l.store
    with session.session_scope(l) as timer,timer.stage('archive_readback'):
        bundle=s.freeze_tree(CAMPAIGN)
        root=Path('D:/quant-research-readback/20260926/fsta9')
        dest=root/('campaign-'+bundle['sha256'][:16])
        if not dest.exists():s.restore_tree(bundle['sha256'],dest)
        files=read_json(s.resolve(bundle['sha256']))['files']
        assert all(file_hash(dest/k)==v['sha256'] for k,v in files.items())
        seen={};roles=[];v2=0
        for row in CANDIDATES:
            result=read_json(dest/LANE/'items'/row['item_id']/'result.json')
            for role,v in {**result['accounts'],**result['base_accounts']}.items():
                if v['account_id'] not in seen:
                    books,manifest=RunStore(dest/'_accounts').load_account(v['account_id'],v['identity'],required=True)
                    assert len(books['daily_equity'])==2288 and manifest['audit']['status']=='passed'
                    check=v['identity'].get('implementation_check')
                    if check:
                        from quant_research.continuity.implementation import inspect_participation
                        actual=inspect_participation(books,check,v['identity']['delay'])
                        assert actual==manifest['audit']['implementation'] and actual['status']=='passed'
                    seen[v['account_id']]={'tables':len(books),'sessions':len(books['daily_equity']),'implementation_schema':check.get('schema') if check else None}
                v2+=int(v['identity'].get('implementation_check',{}).get('schema')==2)
                roles.append({'item_id':row['item_id'],'role':role,'account_id':v['account_id']})
        write_json(REPORT/'receipts/account-readback.json',{'bundle':bundle,'readback_directory':str(dest),'verified_files':len(files),'unique_accounts':len(seen),'role_paths':len(roles),'implementation_v2_role_paths':v2,'base_original_exception_role_paths':len(roles)-v2,'accounts':seen,'roles':roles})
        source=s.freeze_tree(SNAP/'fsta');sd=root/('source-'+source['sha256'][:16])
        if not sd.exists():s.restore_tree(source['sha256'],sd)
        sf=read_json(s.resolve(source['sha256']))['files'];assert all(file_hash(sd/k)==v['sha256'] for k,v in sf.items())
        write_json(REPORT/'receipts/source-readback.json',{'bundle':source,'source_directory':str(SNAP/'fsta'),'readback_directory':str(sd),'verified_files':len(sf),'source_unchanged':True})
        payload=ART/'support-payload';assert not payload.exists()
        paths=list((ROOT/'tools/research'/RUN).glob('*.py'))+[p for p in REPORT.rglob('*') if p.is_file()]
        paths += [p for p in (ART/'history').rglob('*') if p.is_file()]
        paths += [p for p in ART.glob('*.json') if p.name not in ['session.json']]
        paths += list(ART.glob('*.log'))
        mappings=[]
        for p in paths:
            rel=p.relative_to(ROOT);d=payload/rel;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,d)
            mappings.append({'original_path':str(p),'member':rel.as_posix(),'sha256':file_hash(p)})
        write_json(payload/'path-map.json',mappings)
        support=s.freeze_tree(payload);sp=root/('support-'+support['sha256'][:16]);s.restore_tree(support['sha256'],sp)
        mf=read_json(s.resolve(support['sha256']))['files'];assert all(file_hash(sp/k)==v['sha256'] for k,v in mf.items())
        write_json(REPORT/'receipts/support-archive.json',{'bundle':support,'readback_directory':str(sp),'verified_files':len(mf),'storage_measurements':dict(s.measurements)})
        print(json.dumps({'campaign_bundle':bundle,'support_bundle':support,'source_bundle':source,'unique_accounts':len(seen),'roles':len(roles)}))


def close():
    l=ledger();l.preflight();progress=session.task_progress(l);assert progress['ready']
    refs=[ref(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [ref(p) for p in (ROOT/'tools/research'/RUN).glob('*.py')]
    refs += [ref(p) for p in ART.glob('*.json') if p.name not in ['session.json']]
    refs += [ref(p) for p in ART.glob('*.log')]
    receipt=session.close_session(l,conclusion='FSTA round9 completed5 distinct descriptive candidate comparisons/5economic reviews, original14roles+direct parent+actualBase. No qualified replacement. Exact original month-end schedule validated; source-degenerate dividend coverage design abandoned before accounts with evidence preserved. Original1e8capital,2288sessions,113formations,exposure and scientific gates retained; statistical power not computed. No production change.',evidence_refs=refs)
    write_json(REPORT/'receipts/closeout.json',receipt)
    state=l.status()['state'];body,path,rev=session.load_session(l)
    assert body['status']=='completed' and not state['lease'] and not [t for t in state['trials'].values() if t['status'] in ('planned','retryable','running')]
    write_json(REPORT/'receipts/final-state.json',{'run_id':RUN,'session_revision':rev,'task_status':body['status'],'round_number':body['round_number'],'lease':state['lease'],'pending':[],'preflight':l.preflight(),'closeout_ref':body.get('closeout_ref'),'final_clock':receipt.get('final_clock'),'final_timing':receipt.get('final_timing')})
    print(json.dumps({k:receipt.get(k) for k in ['run_id','task_status','publication_revision','final_clock','storage_measurements']},ensure_ascii=False))

if __name__=='__main__':globals()[sys.argv[1]]()
