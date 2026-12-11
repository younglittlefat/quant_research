from pathlib import Path
from quant_research.adapters.storage import write_json
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER226-06-R1'
source=(CODE/'review.py').read_text(encoding='utf-8')
old="d=read_json(ART/'active-designs.json')['definitions'][int(index)-1]"
new="d={'item_id':'AER226-06-R1','trial_id':'AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT-REPAIR1','name':'权益机会期逆波股债组合对固定国债：关联实施修复','history':'AER226-06 原静态国债对照误声明 new_trade，已保留原失败和七个账户；关联修复仅将该控制改为 holding，候选仍须实际新买。'}"
assert source.count(old)==1
(CODE/'review_repair06.py').write_text(source.replace(old,new),encoding='utf-8')
analysis={
'hypothesis':'原06权益机会期逆波股债组合对固定511260的价值问题未改。旧06静态国债误声明new_trade导致真实失败；本关联修复只校正对照的持有语义，未改变经济目标、日期、资产、风控或费用。旧失败及账户完整保留，修复不计新候选。',
'pnl_drivers':'普通候选年化1.905%，固定国债2.912%，差-1.007个百分点；候选权益159919原生净贡献-597.1元，国债511260 +4156.4元，固定债国债贡献+4817.6元。相对实际每日Base普通+1.282个百分点来自本窗口低波国债配置优势，不证明逆波权益加入优于固定债。成本和延迟候选分别0.247%、2.953%，固定债2.437%、3.248%，均落后。',
'risk_and_regimes':'候选普通波动2.080%、回撤-3.096%，固定债2.071%、-3.133%，风险几乎同级而收益更低；成本候选回撤-4.418%比固定债-3.895%更深，延迟候选回撤-2.504%与固定债-2.495%接近。对固定债最差20日普通为2021-12-10至2022-01-07，候选相对日收益和约-0.817个百分点，仅作路径描述，不是独立事件。',
'cost_and_exposure':'原生账本费用、现金和成交在上表；候选普通新规则段159919持有182日，511260持有545日，两个载体分别有25次、25次目标对应新买；成本25/26次、延迟24/22次。固定债对照新规则段国债普通/成本持有545日、延迟544日且新买为0；静态对照holding符合实持，不能借此给候选免除new_trade门。现金与费用来自各自真实账户，风险下封顶不强行令实际风险相同。',
'controls_and_qualification':'关联修复九账完整；原06旧比较仍因new_trade失败及缺成本/延迟对照而不完整。修复候选相对固定债普通/成本目标事件15、有效成交13，功效28.435%/18.641%，远低原80%；对Base为目标16、有效15，功效约1.9%。目标数、成交事件、活动日和功效不可混同。收益前固定债强对照回答组合价值，不回答原等权机制增量；历史2.912%在此以本轮同cohort原生固定债账重新核实。',
'decision':'本冻结候选在普通、成本、延迟三情景均不及同口径固定国债，20bps成本下回撤更深；拒绝将其作为固定债替代或声称逆波机制优势。相对真实每日Base虽有收益与风险改善，仍未通过对必要强控制的经济门和原功效门。旧06实施失败保留、修复单独计尝试；PIT首发、精确开盘容量和独立未来确认仍未解决。'}
write_json(REPORT/'analysis.json',analysis)
print('prepared review')
