"""Summarize completed original comparisons without replaying any account."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
fmt=lambda x:f'{100*x:.3f}%'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('research_summary'):
    progress=session.task_progress(l);assert progress['N']>=5 and progress['R']==progress['M']==6 and progress['ready']
    defs=read_json(ART/('expanded-designs.json' if (ART/'expanded-designs.json').exists() else 'frozen-designs.json'))['definitions'];rows=[]
    lines=['# AER220：六项配置研究与实现核验','',
      '完成6个不同候选、54个角色情景账户路径，中央描述性N/M/R=6/6/6；排除05国债腿未实现的机制后，保守经济交付5/5，经济复盘100%。本轮没有取得正式替代每日策略或认证研究Base的资格，生产未改变。中央task为`'+RUN+'`，round_number=220，round_key=`task:'+RUN+'`。','',
      '同cohort为2021-07-01—2023-12-29的609个交易日，50000元、空仓独立起账。部署Base为中央合同adaptive_etf_rotation_top1/current_rule_daily_prefix，44个执行载体完整保留。当前没有已认证研究冠军。该窗口已暴露，不能称未来样本外。','',
      '普通5bps/T+1、费用20bps/T+1、延迟5bps/T+2；每候选均有真实Base和事前冻结必要控制。原生100股整手、最低佣金、真实订单/持仓/现金/NAV及容量审计保留。费用字段commission_cny是券商佣金加不利滑点，不是纯佣金；逐笔分解见各候选mechanism-audit.json。必要控制不凑候选数。','',
      '初始选题为2已有改进、2独立权重生成探索和1灵活配置项；05独立期国债腿未实现后，追加机制不同的06长仓GMV，对照为对角GMV。六项收益和失败全部保留。03/04/05/06不混Base资产权重，但Base总仓位、共同63日事前方差上限和预热回退仍是依赖。风险上限仅向下缩小，不保证实际gross/现金/波动相同。原5日相对反转已有五轮C13，本次20日反转草案在看目标与收益前撤下；没有通过改窗口包装它。','',
      '|候选|分配类别|普通年化收益 候选/Base/控制|年化波动 候选/Base/控制|最大回撤 候选/Base/控制|候选−Base / −控制 pp|',
      '|---|---|---|---|---|---|']
    for d in defs:
        out=ART/'candidates'/d['item_id']/'evaluation';review=read_json(out/'development-review.json');result=read_json(out/'result.json');analysis=read_json(REPORT/'candidates'/d['item_id']/('analysis-addendum.json' if (REPORT/'candidates'/d['item_id']/'analysis-addendum.json').exists() else 'analysis.json'))
        normal=[review['roles'][role+':normal']['metrics'] for role in ['information','deployed','matched']]
        cells=['/'.join(fmt(v[key]) for v in normal) for key in ['annual_return','annual_volatility','max_drawdown']]
        gaps=[normal[0]['annual_return']-normal[j]['annual_return'] for j in [1,2]]
        lines.append('|'+d['item_id']+' '+d['name']+'|'+d['allocation']+'|'+'|'.join(cells)+f'|{gaps[0]*100:+.3f} / {gaps[1]*100:+.3f}|')
        rows.append({'candidate_id':d['item_id'],'name':d['name'],'allocation':d['allocation'],'trial_id':d['trial_id'],'roles':review['roles'],'comparisons':review['comparisons'],'gates':result['gates'],'stop_stage':result['stop_stage'],'decision':analysis['decision'],'deployment_qualified':result['deployment_qualified']})
    lines+=['','下表三元组均为候选/Base/必要控制；费用为CNY，平均现金为实际账户比例。','',
      '|候选|20bps年化|T+2年化|普通费用|普通现金|','|---|---|---|---|---|']
    for d,row in zip(defs,rows):
        roles=row['roles'];cells=['/'.join(fmt(roles[role+':'+v]['metrics']['annual_return']) for role in ['information','deployed','matched']) for v in ['cost','delay']]
        fees='/'.join(f"{roles[r+':normal']['fees_cny']:.2f}" for r in ['information','deployed','matched'])
        cash='/'.join(fmt(roles[r+':normal']['mean_cash_weight']) for r in ['information','deployed','matched'])
        lines.append('|'+d['item_id']+'|'+'|'.join(cells)+f'|{fees}|{cash}|')
    for d in defs:
        analysis=read_json(REPORT/'candidates'/d['item_id']/('analysis-addendum.json' if (REPORT/'candidates'/d['item_id']/'analysis-addendum.json').exists() else 'analysis.json'))
        qualification=analysis['controls_and_qualification']
        links=f"[完整复盘](candidates/{d['item_id']}/review.md)；[冻结计划](candidates/{d['item_id']}/plan.md)。"
        if d['item_id']=='AER220-04':
            qualification=qualification.split(' 控制保留了候选')[0]
            links+=' [控制含义补充](candidates/AER220-04/review-addendum.md)。'
        lines+=['','## '+d['item_id']+' '+d['name'],'',analysis['hypothesis'],'',analysis['pnl_drivers'],'',qualification,'',analysis['decision'],'',links]
    lines+=['','## 来源、实际实现与证据边界','',
      '来源来自已有8000积分权限内原件，新增外部数据调用0。565份市场原件SHA核验，四载体609日无缺失收益/观察、无非正成交额。全部1222日输入存在，但本次仅该609日开发cohort，不因更多数据文件存在而拓展暴露窗口。','',
      '四载体首个63日观察在2021-09-29就绪；44维协方差完整性还受2021-07-01的9个非有限列影响（510180、510900、512010、512100、512690、513100、515000、588000、159930）。实际六项前63日回退Base，2021-09-30开始候选规则，546日就绪。冻结后收益前补充保留这一差异，未改原计划、代码或数据。输入risk library始于2021-07-01，不宣称其他广泛来源也不存在此前行情。','',
      '全部实际目标和形成频率在收益前检查；原五项7个未来数据扰动/风险边界/配置平均与延迟/定期重置和漂移测试通过，补项3个GMV数值/因果/风险测试通过，共10项。单agent顺序执行，每个候选完整比较后先写并登记人读复盘，再下一项。首候选原件顺序见receipts/first-review-order.json。代表账户prepare/replay/save/audit/compare/report/NAS回读已通过。','',
      '初始八个加补项两个精确中央检索和九份NAS历史原文已读，并核AER219/执行摩擦原文。部分检索有截断和未登记旧文档，AER104/105仍有历史原件缺口；读到的I105旧执行合同不能冒充那两份缺件。所有本轮定义标为已知家族variant，独立探索仅指权重生成相对Base独立，不宣称首创。','',
      '原12目标/实际干预、42活动收益日、1pp年化效果的80%开发功效均保留，目标形成次数、有效成交干预和活动日分别报告。合法描述性9账户完成不代表全窗口已开放；原科学函数裁决、历史首发、开盘深度、未来确认、生产等价等不足不变。','',
      '收益前只读准备错误及异步重复检索的处理见pre-execution-clarification.md；没有并行回测、新增引擎或删除失败原件。接手到中央task启动前数分钟未记录总时钟，保持未知；任务开始后的原时钟与未标注间隔不重置。','',
      '新规则实际生效后的持仓、成交及关键腿核验见[经济机制验收](receipts/economic-mechanism-acceptance.json)：01/02/03/04/06实现，05三个情景独立期国债持仓均为0；Base预热持仓不补足该腿。','',
      '54个角色路径涉及39个唯一账户；共同Base按同一配置复用身份，不把重复路径说成不同账户。账户归档异目录恢复、逐文件SHA和原生load_account读取见[账户回读](receipts/account-readback.json)；支持原件及代码见receipts/support-archive.json；最终中央完成状态、NAS/MySQL回执和结束时钟以receipts/closeout.json为准。若尚未生成，该页不能代替成功结案。父任务独立核验并合并后处理工作区，本执行者不清理。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(REPORT/'summary.json',{'run_id':RUN,'round_number':220,'round_key':'task:'+RUN,'N':progress['N'],'M':progress['M'],'R':progress['R'],'candidates':rows,'base_changed':False,'economically_testable_candidates':5,'excluded_from_economic_quota':['AER220-05']})
    events=[json.loads(x) for x in (ART/'timing.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    starts=[e['started_at'] for e in events if e.get('phase')=='development_evaluation' and e.get('event')=='started']
    reviews=[e['at'] for e in events if e.get('event')=='research_delivery' and str(e.get('item_id','')).endswith('-review')]
    assert len(starts)==6 and len(reviews)==6 and all(reviews[i]<starts[i+1] for i in range(5))
    write_json(REPORT/'receipts/first-review-order.json',{'events':[e for e in events if e.get('event')=='research_delivery' or e.get('phase') in ['economic_review','development_evaluation']],'all_reviews_preceded_next_candidate':True,'evaluation_starts':starts,'review_deliveries':reviews,'rule':'First candidate review completed before second study.py run invocation; events and immutable economic-review refs retain chronology.'})
    print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'report':str(REPORT/'README.md')}))
