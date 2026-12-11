from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
root=Path.cwd().resolve();p=root/'reports/research-dbb40c97f2bd47c9bcc902bb4f8ed928/candidates/AER244-03/analysis.json'
a=read_json(p)
a['decision'] += (' 形成状态中539/546日为原始10%权益、只有7日隔夜下行防御为0%权益；原生沪深300持538日、长债545日，真正退出后又买入，但普通对固定5/95控制少1.552pp。'
                  '候选新规则段现金23.314%对控制4.994%，长债平均权重68.554%对90.496%，普通费用447.34对322.94元；'
                  '相对控制长债净贡献差-1099.56元、沪深300-814.74元。'
                  '因此本次削弱“相对隔夜负风险高就减权益有可用保护”的冻结预算判断；多数日期10%对5%的原始权益暴露与风险封顶混杂，不能从7次防御日推断隔夜信号因果。'
                  '最小重开需独立首发开收盘口径、更多真实退出再入场和有效成交事件，事前同时冻结固定10/90与固定5/95以隔离基准预算，再按原三情景/功效与开盘容量门检验。')
write_json(p,a)
print('AER244-03 decision calibrated before review')
