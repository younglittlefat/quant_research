"""Preserve AER239-02 target-only rejection and pre-return economic definition correction."""
from pathlib import Path
import json
import sys
import pandas as pd
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(CODE))
from provider import generate, quote_panels, CN, ALT

assert not (ART / 'active-designs.json').exists()
folder = ART / 'candidates' / 'AER239-02'
assert (folder / 'probe-plan.json').is_file()
assert (ART / 'target-probe.log').is_file()
assert not (folder / 'evaluation').exists()
mandate = read_json(ART / 'contract.json')
source = read_json(ART / 'source-check.json')
base_p = aer_actual.prepare({
    'workspace': ROOT, 'config': mandate['benchmarks']['deployed']['config'],
    'window': {'start': '2021-07-01', 'end': '2023-12-29'},
    'constraints': mandate['constraints'], 'execution': mandate['execution']})
returns = pd.read_parquet(source['returns']['path']).set_index('trade_date')
observed = pd.read_parquet(source['observed']['path']).set_index('trade_date')
for frame in (returns, observed):
    frame.index = pd.to_datetime(frame.index)
ranges, amounts = quote_panels(pd.read_parquet(ART / 'quote-panel.parquet'))
targets, receipt = generate(base_p['targets'], returns, observed,
                            'turnover_venue', ranges, amounts)
ready = receipt.loc[receipt.risk_ready]
assert len(ready) > 0
v1 = {
    'scope': 'Original AER239-02 absolute-turnover target-only audit; no account, fees or candidate returns.',
    'ready_days': int(len(ready)),
    'selected': {str(k): int(v) for k, v in ready.selected.value_counts().items()},
    'positive_target_days': {role: {code: int(targets[role].loc[ready.formation_date, code].gt(0).sum())
                                    for code in (CN, ALT)} for role in ('information', 'matched')},
    'original_plan_ref': session.reference(folder / 'probe-plan.json'),
    'original_provider_ref': session.reference(CODE / 'provider.py'),
    'failure_log_ref': session.reference(ART / 'target-probe.log'),
    'no_accounts_or_returns': True,
}
assert v1['positive_target_days']['information'][CN] == 0
write_json(ART / '02-v1-target-failure.json', v1)
updates = {
    'name': '同指数ETF按各自历史成交活跃度扩张选择载体',
    'hypothesis': ('两只同指数ETF绝对成交额受基金规模支配，原冻结方案始终选择510300且159919无正目标。'
                   '改看各基金近20日相对自身前43日成交额扩张，可能捕捉边际二级市场参与变化；'
                   '仍不能直接识别可执行价差、开盘深度或净资金流，基金跟踪和换手也会影响账户。'),
    'formula': ('T收盘分别计算159919与510300近20个报价日raw_amount均值除以前43个报价日均值，'
                '选严格更大者，同值选159919。matched仍精确重放AER238-04近20日原始日振幅较窄者。'
                '两角色乘真实Base总目标，经44资产63日协方差独立仅向下封顶；原生固定bps不会因成交额代理改变。'),
    'history': ('AER238-04历史振幅选载体三情景输固定159919；AER234-03同指数相对弱价用于整体减风险。'
                'AER233-04单一ETF成交额收缩做减风险未持续胜对照。本项只比较同指数两载体各自活跃度的相对扩张，'
                '不是原绝对规模主张，也不是可执行成本测量；精确旧振幅公式作必要控制，固定159919与真实Base保留。'),
    'falsifier': ('若相对扩张排序仍无双载体真实新买与切换，或三情景净收益风险相对精确旧振幅父、'
                  '固定159919历史强参照和真实Base不支持，尤其费用/现金差无法排除，则本实现不支持。'),
    'history_items': ['AER238-04', 'AER234-03', 'AER233-04'],
}
correction = {
    'item_id': 'AER239-02', 'timing': 'after original target-only rejection; before any AER239-02 account or return',
    'reason': 'Absolute ETF turnover was size dominated and left required 159919 without a positive target.',
    'original': v1, 'definition_updates': updates,
    'provider_v2_ref': session.reference(CODE / 'provider_v2.py'),
    'status': 'pre-return linked correction; original plan, code, log and target exposure retained',
}
write_json(ART / '02-pre-return-correction.json', correction)
report = REPORT / 'candidates' / 'AER239-02' / 'correction.md'
report.write_text('# AER239-02 收益前目标更正\n\n'
                  '原冻结绝对成交额方案已执行目标探针：159919 无正目标，公共必要参与检查拒绝；'
                  '未产生回测账户，也未查看候选收益。原计划、provider 和失败日志原样保留。\n\n'
                  '新假设：' + updates['hypothesis'] + '\n\n新公式：' + updates['formula'] + '\n\n'
                  '历史差异：' + updates['history'] + '\n\n可推翻条件：' + updates['falsifier'] + '\n',
                  encoding='utf-8', newline='\n')
print(json.dumps({'item': 'AER239-02', 'v1_selected': v1['selected'],
                  'v1_positive': v1['positive_target_days'],
                  'correction_ref': session.reference(ART / '02-pre-return-correction.json')},
                 ensure_ascii=False))