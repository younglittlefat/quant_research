from pathlib import Path
from quant_research.adapters.storage import write_json
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER226-07'
s=(CODE/'review.py').read_text(encoding='utf-8');old="d=read_json(ART/'active-designs.json')['definitions'][int(index)-1]";new="d={**read_json(CODE/'design07.json'),'trial_id':'AER226-GOLD_BOND_RELATIVE_MOMENTUM-DEVELOPMENT'}";assert s.count(old)==1
(CODE/'review07.py').write_text(s.replace(old,new),encoding='utf-8')
analysis={
'hypothesis':'以黄金近20日总收益同时高于可投资国债且为正作为防御资产切换条件，试图相对固定债增加价值。AER221-02四资产收益门槛和AER225-05股金趋势均提供失败历史，本项只比较黄金/国债，既不混权益也不逆波分配；属于已知动量家族变体。07在前项收益暴露后追加，但自身公式与对照在生成其目标/收益前固定，只是同一已暴露历史上的开发比较。',
'pnl_drivers':'候选普通年化-1.028%，固定债+2.912%，差-3.940个百分点，实际每日Base+0.624%，差-1.652个百分点。候选黄金518880原生净贡献-604.5元、国债+597.7元，固定债国债+4817.6元；损益差不能仅归于黄金价格，因为退出国债、整手现金、费用及风险缩放同时改变。黄金与债各真实参与。',
'risk_and_regimes':'候选普通波动3.797%、最大回撤-4.624%，固定债2.071%、-3.133%；成本候选-7.791%收益和-19.168%回撤，固定债+2.437%和-3.895%。延迟候选-0.301%，固定债+3.248%。对固定债最差20日为2023-04-17至2023-05-17，候选相对日收益和约-2.920个百分点；这只是暴露期内路径，不是独立确认。',
'cost_and_exposure':'新规则普通黄金312日、国债233日实持，目标状态约75次切换；黄金47次、国债37次目标对应新买，静态国债控制545日持有且0次新规则买入，holding声明与实持一致。候选普通费用3142.53元，对照212.00元，成交186对15；成本费用10691.14元，现金均重39.73%，说明频繁切换与整手/费用压力显著。原生费用已纳入净收益，不重复扣除。',
'controls_and_qualification':'九个账户均完成同一609日/5万元cohort和普通、成本、延迟审计。相对固定债普通/成本目标事件20、有效17/16，活动收益日530；原1pp功效仅4.473%/3.553%，未达80%。相对Base目标23、有效20/19但功效约1.8%；目标、成交、活动与功效分开。固定债在本轮同口径账再核为普通2.912%，不是直接把历史数字冒充新测。',
'decision':'此冻结黄金/国债相对动量切换在普通、20bps和T+2均明显劣于固定债，也劣于真实每日Base；普通及压力风险不支持替代。黄金实际参与但净贡献为负，国债机会成本与高换仓费用共同解释劣势，不能因此否定所有黄金或所有动量策略。原科学功效、PIT首发、精确开盘容量、独立未来确认仍未获认证；不在旧窗扫门槛或周期。'}
write_json(REPORT/'analysis.json',analysis)
print('prepared07')
