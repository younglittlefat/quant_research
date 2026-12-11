from common import *
import json
old=ROOT/'tools/research/research-2850aedcad2d402aae2c9a8010c9a75d'
for n in ('multi_control_evaluation.py','runner.py','review.py','mechanism_audit.py','analyze.py','qa_v2.py','base_audit.py','freeze.py','probe.py','scan_compile.py'):
 s=(old/n).read_text(encoding='utf8').replace('research-2850aedcad2d402aae2c9a8010c9a75d',RUN).replace('AER253','AER254').replace('aer253','aer254')
 (CODE/n).write_text(s,encoding='utf8',newline='\n')
s=(CODE/'group_check.py').read_text(encoding='utf8') if (CODE/'group_check.py').exists() else (old/'group_check.py').read_text(encoding='utf8')
a=s.index(' if kind==P.KINDS[0]:');b=s.index(' return ',a)
s=s[:a]+" if kind==P.KINDS[0]:passed=len(buys)>0 and held.trade_date.nunique()>0 and rawmaps>1\n elif kind==P.KINDS[2]:passed=len(buys)>0 and held.trade_date.nunique()>0 and rawswitch>0 and presence_switch>0\n elif kind==P.KINDS[1]:passed=positive>=2 and switches>0 and rawswitch>0\n else:passed=positive==len(focus) and switches>0 and rawswitch>0\n"+s[b:]
a=s.index("'scope':");s=s[:a]+"'scope':'Prespecified: continuous quadratic GOLD realbuy/hold and variable adopted budget; nominal GOLD onoff raw/actualpresence; commodity>=2 reallegs and dominant switch; CN/HK and bank/security both realbuy/hold/selection-switch. Source-ready signals mapped by native lag; no event/power equivalence.'}\n"
(CODE/'group_check.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'analyze.py').read_text(encoding='utf8');a=s.index('NOTES=');b=s.index('assert set(NOTES)',a)
notes={
'bond_conditional_quadratic':'TEN坏日未中心化组合收益平方最小化，正负偏离都计；对全63无条件同目标、精确父c-u均值方向及固定10/90/GOLD/TEN。连续黄金预算是已知条件风险族实质二阶问题，不声称下行损失保险。',
'commodity_common_residual_reversal':'三商品共同logreturn代理含自身；非重叠前63训练/后20残差修复，对后20raw反转/momentum/固定篮子/TEN。matched沿用25305原最弱20公式，在本项83ready/采用相位重实现，完整provider/目标/账户身份另核。',
'us_nominal_curve_shape':'22不同已知US名义5y/10y报价，Decimal原小数精确坡度变化/水平差，零TEN；对同10y水平及固定10/90/GOLD/TEN。名义termshape不是中国债carry或真实融资。',
'cross_venue_lagged_response':'63对一会话滞后CN/HK回报投影及自身相对AR、相对20趋势控制；动态每日采用、静态保持。T收盘nextclose-to-close仅排序代理，T1开盘无法捕获已发生隔夜；T2原延迟压力。',
'financing_recycling_intensity':'83不同已知融资借还gross循环与净流竞争，券商/银行小预算固定机会成本。v单位相消，不推断收入；净流控制不等完整19606资产映射，融券余额不称短贷。'}
s=s[:a]+'NOTES='+repr(notes)+'\n'+s[b:]
a=s.index('def judgment_change');b=s.index('def main(',a)
s=s[:a]+'''def judgment_change(kind,gaps,pp):
 g=gaps('matched');parents={P.KINDS[0]:'原25304条件均值有有限正线索，本轮用二阶组合目标与原父同账区分均值/风险解释',P.KINDS[1]:'原25305raw反转三景失败，本轮检验分段共同风险剥离后的修复能否改变该判断',P.KINDS[2]:'原24904实际利率方向失败，本轮名义形状独立问题不能据名称推翻旧失败',P.KINDS[3]:'旧跨市场GMV/FX趋势不认证滞后响应，本轮每日预测实现与自身AR比较',P.KINDS[4]:'原19606精确净流映射关闭，本轮不同gross循环量只检验新的中介代理'}
 sign='三景对matched均有正增量，保留本定义局部线索，尚不能认证因果或替代资格' if all(x>0 for x in g) else '三景对matched均负，削弱本精确实现' if all(x<0 for x in g) else '对matched变号或为零，证据不稳定'
 return parents[kind]+'；最小改变判断的证据为matched三景年化差'+'/'.join(pp(x) for x in g)+'；'+sign+'，还须核强静态、净风险、现金与期限贡献。'
''' +s[b:]
s=s.replace('完整负结果关闭本精确实现，不关闭全家族。','按本项实际正负决定关闭或保留有限线索，不以全资格未过冒称经济负结果。')
s=s.replace("analysis={'hypothesis':", "yearnote='；'.join(str(y)+':候选'+pct(a)+'、matched'+pct(v['roles']['matched:normal']['annual_regimes'][str(y)]])+'、差'+pp(a-v['roles']['matched:normal']['annual_regimes'][str(y)]) for y,a in v['roles']['information:normal']['annual_regimes'].items());analysis={'hypothesis':")
s=s.replace("'。已曝光阶段，非独立确认。'+bestnote", "'。普通年度累计回报：'+yearnote+'。已曝光阶段，非独立确认。'+bestnote")
(CODE/'analyze.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'freeze.py').read_text(encoding='utf8');a=s.index("text+='\\n\\n");b=s.index('write_json(REPORT',a)
s=s[:a]+"text+='\\n\\n父统一放行后补充精确性边界：02 matched沿用AER253-05最弱20日原公式，但在本项共同83日ready及采用相位重实现；不称原完整provider/全期目标/原账户身份相同，只有实际同坐标数值与完整身份核验后分别称exact或allclose。04动态information/AR matched/price每日最新采用，静态固定，01/02/03/05保持20相位。\\n';(REPORT/'plan.md').write_text(text,encoding='utf8',newline='\\n')\n"+s[b:]
s=s.replace("for k in ('shibor','shares')","for k in ('treasury','margin')")
a=s.index(";extra['semiconductor']");b=s.index(";write_json(ART/'current-source-bindings.json'",a);s=s[:a]+s[b:]
s=s.replace("ref(ART/'history-predecessor-links.json')","ref(ART/'predecessor-links.json')").replace("x['restored']","x['restored_ref']")
a=s.index("+[x['restored_ref'] for x in read_json(ART/'semiconductor-source-audit.json')");b=s.index(';window=',a);s=s[:a]+s[b:]
s=s.replace("print(session.stage_session(l,span_id=read_json(ART/'replacement-work-span.json')['span_id']))","# Actual waiting closed by approval_setup before QA.")
s=s.replace('round_number=253','round_number=254').replace("known semiconductor3MMA/NAV/SHIBOR perkind","known nominal US treasury/margin perkind").replace("qualified consecutive regional months, common20 NAV,64SHIBOR,63real condition/commodity audit","63/83/64 actual ETF observations; Treasury22 known and margin83 age10; real condition/rank/source audit")
(CODE/'freeze.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'probe.py').read_text(encoding='utf8');a=s.index(" if d['kind'] in P.KINDS[:2]:");b=s.index(" activity=",a)
rep=''' if d['kind'] in P.KINDS[:2]:
  old=load('aer253_parent',ROOT/'tools/research/research-2850aedcad2d402aae2c9a8010c9a75d/provider.py');ok=old.KINDS[3 if d['kind']==P.KINDS[0] else 4];role='parent' if d['kind']==P.KINDS[0] else 'matched'
  oldt,oldr=old.generate(base,returns,observed,ok,'information',panels);restricted=dict(panels);restricted['eligible']=panels['eligible'].copy();restricted['eligible'].loc[~receipts[role].risk_ready.to_numpy(),list(old.SOURCE_CODES[ok])]=False;same,sr=old.generate(base,returns,observed,ok,'information',restricted)
  gap=float((same-targets[role]).abs().to_numpy().max());fullgap=float((oldt-targets[role]).abs().to_numpy().max());tid='AER253-'+ok.upper()+'-DEVELOPMENT';pst=l.status()['state']['trials'][tid]
  write_json(f/'original-parent-replay.json',{'original_provider_code_ref':ref(Path(old.__file__)),'original_registered_candidate_provider':pst['candidate'],'new_registered_control_provider':providers[role],'control_role':role,'original_formula_under_shared_ready_max_target_gap':gap,'original_formula_under_shared_ready_exact_equal':same.equals(targets[role]),'original_formula_under_shared_ready_allclose_1e12':gap<=1e-12,'original_complete_target_max_gap':fullgap,'original_complete_target_exact_equal':oldt.equals(targets[role]),'original_ready_equals_new':oldr.risk_ready.reset_index(drop=True).equals(receipts[role].risk_ready.reset_index(drop=True)),'original_ready_days':int(oldr.risk_ready.sum()),'new_ready_days':len(ready),'full_provider_identity_equal':pst['candidate']==providers[role],'full_original_provider_prepare_executed':False,'scope':'Original formula replay with identical source bindings; shared-ready restriction adopts its corresponding phase. Full targets/provider identity separately measured. Historical accounts not reexecuted.'});assert gap<=1e-12,(d['item_id'],'original formula sharedready differs',gap)
'''
s=s[:a]+rep+s[b:];(CODE/'probe.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'base_audit.py').read_text(encoding='utf8').replace('actual-base-audit.json','actual-base-audit-v254.json');(CODE/'base_audit.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'qa_v2.py').read_text(encoding='utf8').replace('main32b0070df74c1cb8f36b9077ff670c41de47b438','main470ba83cf226b07cdd92bb43a9f7545a9fa3f514');(CODE/'qa_v2.py').write_text(s,encoding='utf8',newline='\n')
P=provider();write_json(ART/'private-role-map.json',{'roles':P.ROLES,'static':P.STATIC,'dynamic':P.DYNAMIC,'participation':P.REQUIRED,'analysis_kind_mapping':notes,'per_role_empty_or_holding_reasons':{k:{r:'Frozen static holding: positive target plus native delay-aligned holding; dynamic gold new_trade, otherwise TEN holding plus private multiasset realbuy/hold/switch checks.' for r in P.ROLES[k]} for k in P.KINDS}})
print('Prepared new-run-only code mappings; no targets or accounts executed.')
