from common import *
from quant_research.adapters.storage import write_json,file_hash
src=ROOT/'tools/research/research-f117755a74ee4c358bc95dad9ecd0cba';dst=Path(__file__).parent;refs=[]
for name in ('study.py','paths.py','book_checks.py','review.py','reserve_semantics.py','finalize.py','final_timing.py','stable_seal.py','static_check.py'):
    p=src/name;t=p.read_text(encoding='utf8').replace('research-f117755a74ee4c358bc95dad9ecd0cba',RUN).replace('FIRE71','FIRE72').replace('fire71','fire72')
    if name=='study.py':
        t=t.replace('import policy','import policy_v3 as policy').replace('round_number=71','round_number=72').replace("s['round_number']==71","s['round_number']==72")
        a=t.index('TITLES=dict');b=t.index('JOBS=',a)
        t=t[:a]+"""TITLES=dict(zip(policy.KEYS,['下跌以后实际交易金额的滞后响应','剔除资产处置入口的年度现金积累','报告融资余额下降期的价格条件韧性','隔夜与日内价格变动的负协方差','报告信用新借与偿还比例的同期关联']))
CLASS={k:('variant' if i<2 else 'new') for i,k in enumerate(policy.KEYS)}
FORMULAS=dict(zip(policy.KEYS,[
'positive Pearson(loss_left,logCNYamount_right); samepositive同期control; negative Pearson(logamount_left,lossright) parent; meanamountleft extra; exactsameadjacentpairs bothloss/logstd checked;120sessions90valid60pairs first2commonwarmup',
'(annualnetcashincrease-netdisposal_longasset-netdisposal_business)/exact previousyear assets; control cashincrease/assets,parent (CFO+min(invest_CF,0))/assets,extra -bothdisposals/assets; original40pages exactfiscal/values/availability verified; bothdisposals>=0 explicitnonmissing; expiry550',
'mean logfullreturn when rawrzye/priorrzye-1<0; control allvalidmeanr,parent negativemeandecrease,extra negativeVar r;120historycutoffpreviousnative session; finalmarginmask90valid60pairs>=15declines; first2warmup; notforcedliquidation',
'negativepopulationCov(logopen/prevclose,logclose/open),control -Var g,parent -Var(g+h),extra -Var h,identicalfulldaymask andreturnidentitytolerance checked;120sessions90valid60pairs >=15negativeg conservativeeligibility; first2warmup; relatedF67notdirectparent',
'negativePearson(rawrzmre/priorrzye,rawrzche/priorrzye); control negativePearson(rawCNYrzmre,rawCNYrzche); parent negativemeanmin(rateborrow,raterepay); extra negativemeanabs(rzye/priorrzye-1); allfourrole samefinaldailyvalidmask,bothraw/rate std>0,120sessions90valid60pairs; previoussessioncutoff; first2warmup; onlyvendorreportedseriesnotactualrollover']))
"""+t[b:]
        a=t.index('def designs():');b=t.index('def adapter():',a)
        t=t[:a]+"""def designs():
    return [Experiment(item_id=f'FIRE72-{i:02}',lane='bank_fire_cashflow',round_number=72,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否比同池必要强控和真实每日Base改善净财富、风险与实际提款现金？',falsifier='同池强控解释全部优势或真实Base风险、财富、提款不胜则不升级；来源混淆未排除仅描述；只关闭具体冻结实现。',formula=FORMULAS[k]+'; 50%equity10*.05,35/15government; industry+logcap+logADV+beta+vol residual; codeascendingties; reverse mainascending codeascending',formula_key='bank_fire_cashflow:fire72:'+k+':v1',sources=('immutable native actualCNY amount/open/close/prevclose','currentvendor annualcashflow40verifiedpages andexactpriorassets','raw reportedstockmargin rzye/rzmre/rzche CNY','native paidcash actions andlegal two government ETFs','true deployed daily FIRE Base'),timing='alltargets availability conservatively formationclose; originalannual maxann/fann nextsession individually recorded;03/05marginprevioussessioncutoff;T+1/T+2 actualopen; no firstvintagePIT',universe='nativelegal liquidmainboard pastpaidcash positive;100share close*100<=43000; commonpool>=40 industry2tennames;511010/511260 only',comparison='969sessions2022-01-04..2025-12-31 CNY1m emptystart;candidate/control/parent/extra5casesreverse1trueBase5;immutablecost/ADV/14quantityslots/reserve;firstyearwithdraw40000thenannualgrowth2%',historical_delta=CLASS[k]+';2historyimprovementsF71signandarrow/F59F64disposalcash,2independentpressureconditionprice/covprices,1flexdailyreportedcreditcoflow;oldpayrolldenominatorv1withdrawnzeroaccounts;sourceanomalycauseunknown;allwindowexposed',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]
"""+t[b:]
        t=t.replace('f,ev,cash,same=policy.load(a);q=pd.read_parquet(OUT/\'quarter-source.parquet\');','f,ev,cash,same,balance=policy.load(a);').replace('cash,same,q,cache','cash,same,balance,cache')
        a=t.index('    a.research_policy=');b=t.index('    return a',a)
        t=t[:a]+"""    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'source_rules_ref':reference(POLICY.with_name('sources_v3.py')),'common_ref':reference(POLICY.with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v1.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'source-audit-v3.json'),'financial_proof_ref':reference(OUT/'cash-source-common-proof.json'),'margin_origin_ref':reference(OUT/'margin-origin-audit.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'scope':'FIRE72 CNY1m exposeddevelopment50%equityformation60'}
"""+t[b:]
        t=t.replace("    assert read_json(OUT/'source-supplement.json')['different_numeric_values_samekey_groups']==0\n",'')
        t=t.replace("'source_supplement_ref':reference(OUT/'source-supplement.json'),", "'financial_proof_ref':reference(OUT/'cash-source-common-proof.json'),'margin_origin_ref':reference(OUT/'margin-origin-audit.json'),")
        t=t.replace("OUT/'history-originals-v1.json'","OUT/'history-originals.json'").replace("OUT/'history-originals-v2.json'","OUT/'history-extra-originals.json'")
        t=t.replace('(policy.KEYS[0],policy.KEYS[3],policy.KEYS[4])','(policy.KEYS[0],policy.KEYS[2],policy.KEYS[3],policy.KEYS[4])').replace('knownwarmup first2 for01/04/05','knownwarmup first2 for01/03/04/05').replace('annual/quarter/daily','annual/daily')
    if name=='book_checks.py':t=t.replace('po[po.position_after.gt(0)&po.market_value.gt(0)]','po[po.position_after.gt(0)]')
    if name=='review.py':
        a=t.index('PARENT_ROLES=dict');b=t.index('from paths import',a)
        t=t[:a]+"""PARENT_ROLES=dict(zip(policy.KEYS,['同池旧F71负金额左端/损失右端相关；control同号损失/金额同期相关，extra均金额','同池F64经营加负投资CF/前一年资产；control总现金积累，extra负处置入口','负余额下降幅度；control全日均收益，extra全日负方差','同日全日负方差；control隔夜负方差，extra日内负方差，F67仅相关历史','负借还比例联合规模；control同日原始CNY负相关，extra负余额变动绝对幅度']))
ROLE_LEAD=dict(zip(policy.KEYS,['正向损失左端/金额右端相关，同时改变旧F71时间箭头和符号；同号同期控制只识别滞后增量。','从现金净增加减两项披露净处置入口，仍含融资/汇率，不称纯经常现金；40页逐字段同年证明。','报告融资余额下降日的价格条件均值，不证明强平或单日预测；融资源止于形成前一会话。','同一全日有效价格分解负协方差，代数含全日方差，因此全日低波动是必要直接控制。','报告新借/偿还比例同日负相关；原金额负相关直接控制共同分母。借还与余额差异常原源逐值核实，原因未知，只限这些报告序列，不称真实周转。']))

"""+t[b:]
        t=t.replace("OUT/'source-audit-v2.json'","OUT/'source-audit-v3.json'").replace('/source-audit-v2.json','/source-audit-v3.json')
    if name=='finalize.py':
        t=t.replace("'round':71","'round':72").replace('新建task72','新建task73')
    (dst/name).write_text(t,encoding='utf8');refs.append({'helper':name,'source_ref':{'path':str(p),'sha256':file_hash(p)},'current_ref':{'path':str(dst/name),'sha256':file_hash(dst/name)}})
write_json(OUT/'execution-helper-reuse.json',{'references':refs,'source_helpers_reused_no_old_account_claim':True,'quantity_slot_fix':'book_checks uses strictly position_after>0; zero marked value still consumes actual slot','no_targets_generated':True});print('Native driver/review helpers prepared from retained predecessor; no execution calls',flush=True)
