"""Render evidence-bounded AER235 round report from completed native results."""
from pathlib import Path
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json
ITEMS=[('AER235-01','振幅冲击：红利替代现金'),('AER235-02-R2','双边费用门槛：国债久期'),
       ('AER235-03','同指数ETF振幅选载体'),('AER235-04','六行业相关性防御'),('AER235-05','低开日内收复')]
counts=read_json(REPORT/'receipts/consumption.json')
history=read_json(ART/'historical-strong-references.json')
assert (counts['public_progress']['N'],counts['public_progress']['M'],counts['public_progress']['R'])==(5,5,5)
lines=['# AER235：五项同cohort适应性ETF研究复盘','',
 f"中央task `{RUN}`，round 235；继承AER234后按2项历史改进、2项独立探索、1项灵活变体验证五个不同机制。",
 '',
 '正式开发窗口为2021-07-01—2023-12-29共609个已暴露交易日，5万元空仓起账。收益盲阶段逐字节核565份保留市场源文件；11只被选载体完整覆盖窗口，实际每日部署Base为44载体。部分未选Base载体并非全窗口均有开盘报价，不能将“44列收益库”概括成44只均可交易。候选、必要控制和真实Base同起点，T收盘已知信号，T+1原始开盘普通5bps或20bps成本压力、T+2延迟5bps；100股整手、3bps佣金至少5元、普通/延迟2bps及压力17bps不利滑点。候选与控制分别以真实Base当日目标gross放大，再按全44资产63日协方差上限只向下缩放；实际现金、风险和费用仍由原生账决定。',
 '',
 '五项均先冻结公式/对照与反证，再做收益盲目标和一手检查；随后逐项完成九个原生账户及各自经济复盘。原12目标事件、42活动收益日、1pp效应/80%规划功效，以及净收益、风险、压力、首发PIT、开盘容量与未来确认门不因描述性正差放宽。',
 '',
 '|机制|候选年化 普通/20bps/T+2|对必要控制年化差 pp|普通对Base差 pp|中心状态|',
 '|---|---:|---:|---:|---|']
for item,name in ITEMS:
    out=ART/'candidates'/item/'evaluation'
    review=read_json(out/'development-review.json');result=read_json(out/'result.json')
    annual=[100*review['roles']['information:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')]
    gaps=[100*review['comparisons']['matched:'+s]['annual_return_gap'] for s in ('normal','cost','delay')]
    base_gap=100*review['comparisons']['deployed:normal']['annual_return_gap']
    assert result['development_accounts']==9 and result['status']=='insufficient_effective_sample'
    fmt=lambda values:' / '.join(f'{x:+.3f}' for x in values)
    lines.append(f'|[{item}](candidates/{item}/review.md) {name}|{fmt(annual)}%|{fmt(gaps)}|{base_gap:+.3f}|样本/功效不足，不认证|')
lines+=['',
 '01 红利替代现金在三情景均输原现金父；新规则现金只从68.012%降到67.538%，红利均重1.059%，费用和负红利贡献抵消了原先设想的现金机会成本，详见[具体决策补充](candidates/AER235-01/decision-addendum.md)。',
 '02 修订后相对频繁久期父有正差并大幅减少成交和费用，但目标路径只从十年债切五年债一次，未回切；同口径历史固定全十年债三情景仍高于候选，不能将正差解释为双向利率择时。',
 '03 两只沪深300载体确有75次主导切换，但三情景均输固定159919，普通209对66笔成交、2402.92对956.96元费用；原始日内振幅不等于真实盘口价差。',
 '04 六行业相关性选择在普通和T+2相对固定红利为正，20bps压力变负；普通波动与回撤均未改善，相关性代理与宽基/红利风格切换、交易费用无法分离。',
 '05 低开日内收复相对收盘正收益控制三情景为正，但候选更偏红利且少换手；相对同轮固定全红利原生对照三情景均明显落后，不能归功于日内路径信息。',
 '',
 '[固定红利与固定十年债强参照核对](historical-strong-references.md)保存AER233-01、AER230-03原文SHA、同cohort/资本/执行核验和跨轮边界。01/02的“精确旧父”另用原冻结provider在当前保留源重放26,796目标格，均与本轮matched零差；原历史目标artifact字节未直接核同，不扩大声明。',
 '',
 '02失败链原样保留：初次trial实际生成3个Base和1个候选普通账户，十年债新规则持有103日但新买0次，错误的`new_trade`声明阻断控制及压力账户；[部分经济复盘](candidates/AER235-02/review-initial-failure.md)已登记，[有符号成交笔数勘误](candidates/AER235-02/partial-order-count-errata.md)把原误标买入数改为买入/卖出/总数。R1只把十年债改成`holding`，发生在原账户暴露后；首次执行因遗漏输出目录零账户失败，见[工程失败记录](candidates/AER235-02-R1/review-zero-account-failure.md)。R2只建目录，候选目标/经济定义不变，完成九账户，既不是新机制也不擦除两次失败。',
 '',
 f"消费与交付分开计：正式trial {counts['formal_trials']}、尝试{counts['formal_attempts']}、已登记comparison {counts['registered_comparisons']}；其中实际有账户的comparison 6（5项九角色完整、1项四账户部分），零账户trial 1项且未登记comparison。完整角色路径45、原始部分路径4，共49条物理路径、{counts['unique_account_ids']}个不同account ID。中央最终N/M/R＝5/5/5、经济复盘率100%。代表性原生交付验证另计，不冒充研究账户；NAS恢复只做校验不重算。详见[消耗回执](receipts/consumption.json)、[账户回读](receipts/account-readback.json)及[支持材料归档](receipts/support-archive.json)。",
 '',
 '所有五项中心结果均为`insufficient_effective_sample`，历史窗口已暴露；没有合格研究Base、正式替代或生产改变。首发版本、真实开盘深度和独立未来样本未获认证。后续若有合法独立观察，须保持对应冻结规则与简单固定载体强对照，核真实成交、原费用/风险、12事件/42日和1pp/80%功效，并完成原PIT、容量、未来确认门。',
 '',
 '[冻结计划](plan.md) · [进度回执](acceptance-progress.json) · [结案回执](receipts/closeout.json)']
(REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
print('AER235 report written')
