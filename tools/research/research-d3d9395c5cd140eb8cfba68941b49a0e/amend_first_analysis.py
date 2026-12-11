from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
root = Path.cwd()
p = root / 'reports/research-d3d9395c5cd140eb8cfba68941b49a0e/candidates/AER243-01/analysis.json'
a = read_json(p)
a['decision'] += (' 本项增强了“保留真实债核可减少风格全仓规则现金拖累”的组合判断：新规则段现金从父67.237%降到4.996%，'
                  '普通年化从父−1.340%升至1.502%，但原生十年债净贡献+1816.85元且风格袖仅各持73/66日，'
                  '风格信号自身增量仍不可识别。普通成交92笔少于父98笔，费用却多590.81元；'
                  '高成本费用亦多2262.19元，因此改善不能归因节费。T+2虽然胜父2.954pp，却比真实Base低0.855pp；'
                  '对Base普通仅10个目标/10个有效成交事件且1pp功效3.245%，原门不通过。'
                  '已曝光旧固定159919虽三情景低于本项，资产池和风险袖不同，不提供债核的纯因果估计。'
                  '最小重开须预先锁定独立新窗口、同一父及固定宽基/真实Base，核真实首发PIT与开盘容量，'
                  '让原12事件、42活动日、1pp80%功效及三情景净收益风险门共同通过。')
a['pnl_drivers'] += (' 十年债新规则段+1816.85元占候选载体净改善的重要部分；'
                     '这与风格袖159919 +354.08元和510500 −99.97元同时发生，无法把组合胜父全记为逆向预测。')
write_json(p, a)
print('AER243-01 six-field interpretation strengthened before registration')
