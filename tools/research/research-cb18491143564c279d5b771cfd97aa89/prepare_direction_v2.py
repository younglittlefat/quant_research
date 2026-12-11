from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
refs=read_json(OUT/'history-loan-legacy-readback.json')['references'];items=[]
def scan(x,ref):
    if isinstance(x,dict):
        formula=x.get('formula','')
        if formula and any(t in str(formula).lower() for t in ('margin','rzye','rzmre','rzche','borrow','repay')):
            items.append({'original_ref':ref,**{k:x[k] for k in ('item_id','title','method_id','formula','implementation_spec','holding_exit') if k in x}})
        for v in x.values():scan(v,ref)
    elif isinstance(x,list):
        for v in x:scan(v,ref)
for ref in refs:scan(read_json(ref['response_ref']['path'])['body'],ref)
write_json(OUT/'history-loan-formulas.json',{'related_contracts':items,'related_not_direct_duplicate':True,'coverage':'Six owning MySQL inline contracts, exact field searches; original serialized bytes not registered. No novelty certification.'})
for row in items:print({k:v for k,v in row.items() if k!='original_ref'},flush=True)
draft='''# FIRE72 收益前方向草案 v2

真实新 task research-cb18491143564c279d5b771cfd97aa89 / 中央第72轮，本批4/10。100万元、真实每日部署Base、1872长期参考继承、旧参考重算0；研究和生产分离。此草案仍未调用候选排名/目标/收益，等待父方向放行。

## 五个经济问题与必要控制

统一每60会话形成，股票10×5%=50%，511010/511260分别35%/15%。这是收益前自主预算选择，非继承40/75%，不据收益调整。所有四角色同股票共同池、行业最多2名，最终原值对行业、log市值、logADV、beta、vol做同残差处理后降序，股票代码升序打破同分；反向仅候选分数升序、代码仍升序，不反转同分代码。first2暖机四角色和反向共同实付率，后15形成使用新规则。只有02无暖机。仅120实际会话90有效、最终共同mask60相邻对；不允许缺值填0。

| ID | 候选高选原值 | control | parent（必要诊断名称，非一律历史复制） | extra | 历史与实质差异 |
|---|---|---|---|---|---|
| 01 loss_next_activity | corr(max(-r_left,0),log实际CNY金额_right) | 同号corr(loss_right,log金额_right) | -corr(log金额_left,loss_right)，同池F71-05核 | mean金额_left | 变体。相对F71-05同时换时间箭头与符号（旧负新正），仅同号同期控制回答滞后响应增量，不能把对旧父差全归于箭头。不证明资金回补因果。 |
| 02 cash_without_disposal | (年度现金增加-净处置长期资产收回-净处置业务收回)/恰前一年资产 | 现金增加/同资产 | (CFO+min(投资CF,0))/同资产，F64-03核 | -(两处置)/同资产 | 变体。相对F59-05现金积累水平和F64-03经营扣投资现金，直接排除两个已披露处置入口；仍含融资、汇率等，不称纯经常收入。两处置必须显式非缺、非负。 |
| 03 margin_pressure_response | 融资余额下降日mean全日r | 全有效日mean r | -mean余额下降幅度 | -Var r | 独立问题，信用压力条件的价格韧性，与旧余额状态/银行压力ETF不同；不是预测单日、强平或发行人现金流。 |
| 04 gap_intra_offset | -Cov(隔夜log g,日内log h) | -Var g | -Var(g+h)直接全日低波动强控 | -Var h | 独立问题，同日价格分解协方差；相关历史F67条件均值只是历史，不称直接父。恒等式-Cov=(Var g+Var h-Var(g+h))/2，因此低波动混淆强控不可缺。不是与别因子混合。 |
| 05 loan_coupling | -corr(rzmre/前日rzye,rzche/前日rzye) | 同mask -corr(原始CNY rzmre,原始CNY rzche) | -mean min(新借率,偿还率) | -mean abs(rzye/前rzye-1) | 灵活，股票信用参与者的日度借还联动，不是公司年度借款偿债。F59-04年度企业min联合规模是相关家族，但主体/日度共同变动信息不同；03用余额下降条件的价格响应，本项不含价格于分数。保留共同分母及方差混淆，不能称新家族。 |

前四价格问题共同历史源排除当前/上一会话停牌、公司行动收益日。03/05融资日最大止于形成日前一个交易会话，官方margin_detail上一日约次日8:30发布、深圳周五下一周一上午；不伪造首发PIT。05原始/比例两序列方差均>0，四角色完整同日mask。初稿05‘销售增量/上年职工支付’主要换分母，已收益前撤回、0目标/0候选账户，字节NAS保全，不计五项。

## 实际来源与限制

source-audit-v3.json覆盖全部17形成，最小共同池：01有效期1076、02首期40、03有效期764、04有效期1076（有一形成少1只）、05有效期764；行业2上限足以10名。03修正后的pairs在全部融资条件之后重算；控制与候选共同mask。04每有效形成验证同日r=g+h、协方差恒等式，abs1e-12/relative1e-8容差，仅源一致性，不是候选收益。

02 cash-source-common-proof.json/parquet从40页原cashflow_vip哈希逐页回读，同公司/end_date合并，17实际池所有所用fin年度恰等p.end_date；原五字段数值完全匹配、同字段可用日期fin_available；资产期恰前一年且prior64_balance_visible<形成。550天年龄、maxann/fann后的下一交易会话可用。当前vendor修订版不等于当时首发。

05‘借-还=余额变动’不是已验证恒等式：例如首有效窗口90,840有效原行中3,283行误差>1元，最大158,723,851元；各窗口实际误差在source-audit-v3逐形成列出。不调整、不删除、不归因于某公司强平或特定制度原因，只称reported股票信用借还系列相关。一般交易活跃、共同分母、报告误差、序列趋势、低方差均仍可能解释；原CNY Pearson、联合规模、余额变动控制直接识别部分混淆。公式未将借还之和解释成净流，未多加账户。

精确storage search已查rzye/rzmre/rzche/借还/新借/偿还联动以及前述F59/F64/F67/F58/F69/F71。中央legacy回读六份SQL原正文（早期迭代13/16/28/29/32等），涵盖余额20日变动、北向条件、融资买入/余额压力与ETF状态、符号/未来源负控，未见本项同期借还相关核；原序列文件SHA未登记qr_object，因此SQL原文回执新序列SHA与历史声明SHA分列，不宣称原字节NAS匹配或全历史新颖。history-loan-formulas.json逐项原公式及精确来源。另F59-04相关原文使用继承报告及NASDAQ读回来源；完整相关refs见history-originals.json/history-extra-originals.json。

官方字段文档：[融资明细](https://tushare.pro/document/2?doc_id=59)三金额均元，次晨更新；[现金流量表](https://tushare.pro/document/2?doc_id=44)两个净处置入口与净现金增加分别披露。实际quotes amount千元×1000，且quote close/volume与native数组逐源一致。100股整手，形成close×100<=43000元；目标12名不保证实持12，native正数量槽<=14，退市无close按0不证明真实最终结算归零。

## 冻结与判定

969会话2022-01-04至2025-12-31，真实空仓100万元起账。每项candidate/control/parent/extra普通、双费、T+2、提款、双费提款，reverse普通，真实Base5场景。21非Base+5Base角色；不把场景/控制算候选。原费用/税、1%ADV容量及原科学门不变。提款第一年年额4万元、其后每年增2%；原生储备8%本金、nativeflag max(0,80000-monthly_due)，固定8万元观察独立列，0日不足不意味着无强卖。

冻结原公式/源/控制后prepare目标差、native实现v2，每非Base角色以原identity.delay回读inspect_participation；Base保留合同例外。首完整比较立刻原账复盘与中央注册后做其余。N>=5 M>0 R=M，1872参考整体ready，无lease/pending，真实closeout/NAS异目录回读及结束stdout稳定封存才交权。科学资格与描述性回测分列；已暴露窗口非新样本外、无独立功效/首发PIT/未来确认，不允许正式替代。

源脚本两个失败已保全：financial_proof旧merge同名字段KeyError、legacy SHA误用新对象resolver、v2误以verified_path字段存在；v2财报修正与v3legacy owning API原文回读成功。numpy低方差排除前warning、provider concat FutureWarning保留，不称零错误。
'''
(REPORT/'direction-draft-v2.md').write_text(draft,encoding='utf8')
print('direction-draft-v2 and exact related historical formulas written; no targets',flush=True)
