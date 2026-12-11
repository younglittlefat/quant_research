"""Read-only display of archived continuous-account reviews."""
from hashlib import sha256
import json


CAMPAIGN = 'r105d-aer17-regime-offense'
ACCEPTANCE = 'reports/blind-oracle-r106-20261211/r105d-nomination/root-acceptance.json'
REVIEW_SHA = '7096b9fa290ed042e7417890ae4ea4b1e536aef48a5d0399691686b9b4384e05'
REVIEW_BYTES = 976345
DEFINITIONS = {
    'c5e6d94d94ae46239e13917a4f92dada': '9e96ecaf08f8609de4fc0b5bf25b2b4a5e8583cd51be17ec0f879a81c8e07a91',
    '62b1fc04e0684ad5ae0657a2494c4205': '2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425',
}
ALLOCATION = 'r107c-allocation-close-only'
R107_CAMPAIGNS = {'r107a-aer17-selection', 'r107b-aer17-entry-exit', ALLOCATION}
R107_REF = 'reports/blind-oracle-r107-20261211/validation/website-projection-ref.json'
R108_COMBINATION = 'r108c-factorial'
R108_CAMPAIGNS = {'r108a-aer17-persistence', 'r108b-aer17-volume-breakout',
                  R108_COMBINATION, 'r108d-aer17-exit-recovery'}
R108_REF = 'reports/blind-oracle-r108-20261211/validation/website-projection-ref.json'
R109_REF = 'src/quant_research_observatory/r109_projection_ref.json'
R109_SCHEMA = 'qr-r109-nomination-projection-v1'
R109_ROUTES = {
    'r109a-aer17-catchup': ('A', 'ETF 追赶选品', 'aer_etf'),
    'r109b-leader-reentry': ('B', '退出后何时买回', 'aer_etf'),
    'r109c-mainboard-reopening': ('C', '主板涨停后恢复可买', 'trend_mainboard'),
    'r109d-turnover-buffer': ('D', '旧持仓缓换', 'aer_etf'),
}
R108_C_DEFINITIONS = {
    'C02': 'ffd9ccd788c25f21bc35af6db51af429c18ac91be4b4b2cae7eeb6c118020b7e',
    'C03': '86088055359f3c18f276cdc26207ad7f77e53d72ca8625f07ba58c1488325c42',
    'C04': '60d943b5b5f7d092919994cb5eeb5ba87f02ff46a36cf98d6e7653f6d969549a',
}
R108_LOCKED_DEFINITIONS = {
    'r108a-aer17-persistence': {
        '7013dda9d2a1402f8c9ea146f29abc9e': '2b8f822dbb64bfe17dfad06ccb42a1c63c270229130cdbf55a02035d11899013',
        'ef5c59e55a74441eb5c5f156c07af6cd': 'c77e80880514b7ffe7dc49a29eba23e9a7c44337025bb2a1c272b89f17882d51',
        'b0a788c5d17646aa8b16490b8afa267c': '2cb688c0490122d3eacff092fde3c3655506366bc2b834bba83c16c74665367d',
    },
    'r108b-aer17-volume-breakout': {
        'cca2591e2776413ca01394659ba90e8f': '2b8f822dbb64bfe17dfad06ccb42a1c63c270229130cdbf55a02035d11899013',
        '44512f818d1640fc8b04cf82167bd1d4': '681ff9c27bdfa8988ebaa355cf70ab74df291f8b7a101a4e2c17381a0b692c14',
        '2e2826aa3ec049e1b7cff01494b7d696': '36c4cd5c792593eea20e1be059c5483f2b0a23e4642d24c4f0e7ecdf8d4c02ae',
    },
    'r108d-aer17-exit-recovery': {
        'fa94abe89c6f43afb478b6fd603bc2e3': '83f48f5918f6160a45525c90cb3944b7d7a829c851fa6b300a633f1da96671ba',
        '9cf580fa77a14bf7aec5184e74219246': 'd1bdfe2c7c09fe0e50ec3c049804749b699cf0226a81d9ca5a378c44ab2e3a47',
        '1f19cd84759c45d9b4c726af65250642': '06ad059de4274958703975a62232d47ddddf9cc4337db414d99183ca3429eb55',
    },
}
SCENARIOS = {'normal': '普通执行', 'cost': '2×成本', 'delay': '+1日延迟'}
REFERENCES = {'aer255_central': 'AER255 中央原账户', 'aer255_matched': 'AER255 同执行口径',
              'top1': '修复后实盘 Top1', 'campaign_base': '原研究同池流动性基准'}
METRICS = ('total_return', 'annual_return', 'annual_volatility', 'max_drawdown', 'sharpe', 'sessions')
REASONS = {'deeper_drawdown': '最大回撤更深', 'diagnostics_2020_unverified': '全段实盘对照未观测',
           'within_noise_margin': '收益优势处于 C3 噪声余量内', 'cost_2x_unverified': '2×成本未观测',
           'cost_2x_inverted': '2×成本倒挂', 'delay_1d_inverted': '+1日延迟倒挂',
           'delay_1d_unverified': '+1日延迟未观测'}


def has_nomination(batch, tid):
    return (batch == CAMPAIGN and tid in DEFINITIONS) or batch in R107_CAMPAIGNS | R108_CAMPAIGNS or batch in R109_ROUTES


def allocation_finalists(root, workspace):
    ref = json.loads((workspace / R107_REF).read_bytes())
    projection = _archived_json(root, ref)
    if projection['schema'] != 'qr-r107-nomination-projection-v1':
        raise ValueError('配置账户复核类型不符')
    return [item for item in projection['finalists'] if item['batch_id'] == ALLOCATION]


def r108_combination_finalists(root, workspace):
    ref = json.loads((workspace / R108_REF).read_bytes())
    projection = _archived_json(root, ref)
    if (projection['schema'] != 'qr-r108-nomination-projection-v1'
            or R108_COMBINATION not in projection['campaign_ids']):
        raise ValueError('组合账户复核类型不符')
    finalists = [item for item in projection['finalists'] if item['batch_id'] == R108_COMBINATION]
    if [item['trial_id'] for item in finalists] != list(R108_C_DEFINITIONS):
        raise ValueError('组合冻结入围名单不符')
    if any(item['definition_sha256'] != R108_C_DEFINITIONS[item['trial_id']] for item in finalists):
        raise ValueError('组合候选定义与冻结版本不符')
    return finalists


def r108_campaign_finalists(root, workspace, batch):
    if batch not in R108_LOCKED_DEFINITIONS:
        raise ValueError('R108 campaign is not registered')
    ref = json.loads((workspace / R108_REF).read_bytes())
    projection = _archived_json(root, ref)
    if projection['schema'] != 'qr-r108-nomination-projection-v1' or batch not in projection['campaign_ids']:
        raise ValueError('R108 account review type differs')
    finalists = [item for item in projection['finalists'] if item['batch_id'] == batch]
    expected = R108_LOCKED_DEFINITIONS[batch]
    if [item['trial_id'] for item in finalists] != list(expected):
        raise ValueError('R108 sealed finalist order differs')
    if any(item['definition_sha256'] != expected[item['trial_id']] for item in finalists):
        raise ValueError('R108 finalist definition differs')
    return finalists


def projected_nomination_review(root, workspace, batch, candidate, ref_path, schema, *, published=None):
    if published is None:
        ref = json.loads((workspace / ref_path).read_bytes())
        projection = _archived_json(root, ref)
    else:
        ref, projection = published
    if projection['schema'] != schema or batch not in projection['campaign_ids']:
        raise ValueError('连续账户复核类型不符')
    item, = [r for r in projection['finalists'] if r['batch_id'] == batch and r['trial_id'] == candidate['id']]
    if item['definition_sha256'] != candidate['definition']:
        raise ValueError('连续账户候选定义不符')
    nomination = dict(item['nomination'])
    if nomination['status'] in ('unobserved', 'unavailable'):
        return dict(status='unavailable', title=nomination['title'], summary='连续账户及对照证据待核验。')
    nomination['summary'] = '；'.join(REASONS.get(reason, reason) for reason in nomination['summary'].split(';'))
    labels = {'research_base': '研究 Base', 'parent': '精确父策略', 'live_aer_top1': '实盘 ETF Top1',
              'live_aer228_gold_bond': '实盘 AER228 金债轮动', 'aer255_central': '实盘 AER255'}
    if batch == 'r109c-mainboard-reopening':
        labels['parent'] = '同日、相近流动性的普通股票'
    nomination['comparisons'] = [dict(c, label=labels.get(c['id'], c['label']),
                                    summary='；'.join(REASONS.get(reason, reason) for reason in c['summary'].split(';')))
                                 for c in nomination['comparisons']]
    if (nomination['start'] != '2020-01-02' or type(nomination['sessions']) is not int
            or nomination['sessions'] < 2 or nomination['source']['environment'] != 'engineering'):
        raise ValueError('连续账户复核范围不符')
    if schema == 'qr-r108-nomination-projection-v1' and (
            nomination['end'] != '2026-12-07' or nomination['sessions'] != 1679
            or nomination['initial_cash'] != 50000 or nomination['exposure_class'] != 'contaminated_retest'
            or nomination['qualified'] is not None):
        raise ValueError('R108 连续账户复核范围不符')
    nomination['source'] = dict(nomination['source'], projection_ref=ref)
    # Account selection comes from the review's explicit identities, never from return ranks.
    normal, = [s for s in nomination['scenarios'] if s['id'] == 'normal']
    base, = [c for c in nomination['comparisons'] if c['kind'] == 'research_base']
    control, = [s for s in base['scenarios'] if s['id'] == 'normal']
    def account(value):
        receipt = value['receipt']
        found, = [r for r in nomination['account_refs'] if r['role'] == value['account_role']
                  and r['scenario'] == 'normal' and r['run_id'] == receipt['run_id']
                  and r['artifact_sha256'] == receipt['artifact_sha256']]
        return found
    nomination['continuous_accounts'] = dict(candidate=account(normal['candidate']), base=account(control['control']))
    parents = [c for c in nomination['comparisons'] if c['kind'] == 'parent']
    if len(parents) == 1:
        parent_normal, = [s for s in parents[0]['scenarios'] if s['id'] == 'normal']
        if parent_normal.get('control') and parent_normal['control'].get('receipt'):
            nomination['continuous_accounts']['parent'] = account(parent_normal['control'])
    candidate_ref = nomination['continuous_accounts']['candidate']
    if any(candidate_ref[key] != nomination['source'][key] for key in ('run_id', 'artifact_sha256')):
        raise ValueError('连续账户回执与复核来源不符')
    return nomination


def r107_nomination_review(root, workspace, batch, candidate):
    return projected_nomination_review(root, workspace, batch, candidate, R107_REF,
                                       'qr-r107-nomination-projection-v1')


def r108_nomination_review(root, workspace, batch, candidate):
    return projected_nomination_review(root, workspace, batch, candidate, R108_REF,
                                       'qr-r108-nomination-projection-v1')


def read_r109_projection(root, workspace):
    ref = json.loads((workspace / R109_REF).read_bytes())
    projection = _archived_json(root, ref)
    if projection['schema'] != R109_SCHEMA or set(projection['campaign_ids']) != set(R109_ROUTES):
        raise ValueError('R109 账户复核范围不符')
    for batch in R109_ROUTES:
        identities = [[c['trial_id'], c['definition_sha256']] for c in projection['finalists'] if c['batch_id'] == batch]
        if identities != ref['routes'][batch]['locked']:
            raise ValueError('R109 候选身份与冻结顺序不符')
    return ref, projection


def _archived_json(root, ref):
    digest = ref['sha256']
    raw = (root / 'quant_research/objects/sha256' / digest[:2] / digest[2:4] / digest).read_bytes()
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != digest:
        raise ValueError('连续账户复核归档摘要不符')
    return json.loads(raw)


def read_review(root, workspace):
    acceptance = json.loads((workspace / ACCEPTANCE).read_bytes())
    if acceptance['review_sha256'] != REVIEW_SHA or acceptance['byte_exact'] is not True:
        raise ValueError('连续账户复核验收记录不符')
    index = _archived_json(root, acceptance['index_ref'])
    ref = index['scratch']['review.json']
    if index['schema'] != 'r105d-continuous-engineering-evidence-v1' or ref != dict(sha256=REVIEW_SHA, bytes=REVIEW_BYTES):
        raise ValueError('连续账户复核索引不符')
    review = _archived_json(root, ref)
    for name in ('c5e6d94d', '62b1fc04'):
        receipt = review['receipts'][name]
        accepted, = [run for run in acceptance['runs'] if run['name'] == name]
        if (receipt['run_id'] != accepted['run_id'] or receipt['artifact'] != accepted['artifact']
                or receipt['scope'] != 'engineering' or receipt['formation_authenticated'] is not True):
            raise ValueError('连续账户回执与验收记录不符')
    return review


def _health_checks(flags):
    c1, c2, c3, c8, c9 = (flags[key] for key in ('C1', 'C2', 'C3', 'C8', 'C9'))
    flagged = [key for key, value in c1['clauses'].items() if value['status'] == 'flagged']
    clauses = ('；子条件敏感性告警：' + '、'.join({'breadth': '市场宽度', 'volatility': '波动率'}[key] for key in flagged)
               if flagged else '；未见子条件敏感性告警')
    summaries = [
        ('触发与敏感性', f"{c1['active_formations']}/{c1['formation_days']} 次形成触发，{c1['trigger_count']} 个事件，"
         f"{c1['state_changes']} 次状态变化；最大留一事件收益下降 {c1['worst_drop']:.2%}" + clauses,
         '留一事件为收益归因；完整事件移除及阈值扰动经济账户未观测。'),
        ('收益集中度', f"正收益最大 ETF 占比 {c2['top_asset_share']:.2%}，最大年份占比 {c2['top_year_share']:.2%}，HHI {c2['hhi']:.6f}。",
         '行业及 ETF 穿透收益未观测。'),
        ('噪声与压力', f"全段相对原研究基准：收益差 {c3['unrounded_return_margin']:.2%}，差额/SE {c3['margin_to_se_ratio']:.3f}，"
         f"回撤差 {c3['unrounded_drawdown_margin']:.2%}。实盘对照另见共同区间表。",
         '截至 2026-12-07 的完整实盘对照及其全段 C3 未观测。'),
        ('无切换安慰剂', '无切换消融未同时达到候选的收益和回撤。', '每名候选仅有一个同构消融。'),
        ('多重检验', f"历史研究累计搜索计数 {flags['C5']['historical_search_count']}。", '全段同族 DSR、PBO/CSCV、SPA 未观测。'),
        ('补丁深度', '未观测。', '缺少可验证的前瞻祖先及条件作用域谱系。'),
        ('前瞻衰减', f"可用前瞻配对 {flags['C7']['paired_count']} 组。", '既有分段均属已暴露历史账户。'),
        ('敞口控制', f"消融现金混合比 {c8['ratio']:.2f}，回撤 {c8['mix_max_drawdown']:.2%}，夏普 {c8['mix_sharpe']:.4f}；未见降风险等价告警。",
         '消融原本敞口略低；混合比上限为 1。'),
        ('财富守恒', f"价格损益 {c9['wealth']['price_pnl']:,.2f} 元，ETF 分配 {c9['wealth']['etf_distribution']:,.2f} 元，"
         f"费用 {c9['wealth']['fees']:,.2f} 元，净财富增量 {c9['wealth']['wealth_delta']:,.2f} 元。",
         'FIRE 提款不适用；ETF 底层分红组成未知。'),
        ('来源裁决', f"{flags['C10']['roles_and_scenarios']} 个角色/情景账户使用相同冻结行情及裁决。",
         '矩阵外实盘参考保留各自来源版本。'),
    ]
    return [dict(id=f'C{i}', label=label, status=flags[f'C{i}']['status'], summary=summary, limitations=limits)
            for i, (label, summary, limits) in enumerate(summaries, 1)]


def nomination_review(root, workspace, candidate):
    if candidate['definition'] != DEFINITIONS[candidate['id']]:
        raise ValueError('连续账户候选定义不符')
    review = read_review(root, workspace)
    name = candidate['id'][:8]
    result, receipt = review['candidates'][name], review['receipts'][name]
    diagnostic = result['diagnostics']
    start, end, sessions = (diagnostic[k] for k in ('start', 'end', 'sessions'))
    comparisons = []
    for key, label in REFERENCES.items():
        pair, decision = result['pairs'][key], result['decisions'][key]
        scenarios = []
        for scenario, scenario_label in SCENARIOS.items():
            value = pair['metrics'].get(scenario)
            scenarios.append(dict(id=scenario, label=scenario_label, status='observed' if value else 'unobserved',
                                  candidate={'metrics': value['candidate']} if value else None,
                                  control={'metrics': value['control']} if value else None))
        reasons = decision['reasons']
        summary = '；'.join(REASONS.get(reason, reason) for reason in reasons) if reasons else '通过原研究基准经济比较；不代表实盘点名通过。'
        comparisons.append(dict(id=key, label=label, kind='research_base' if key == 'campaign_base' else 'live',
                                start=start, end=pair['end'], sessions=pair['sessions'], full_window=pair['end'] == end,
                                qualified=decision['qualified'], reason_codes=reasons, summary=summary, scenarios=scenarios,
                                c3={k: v for k, v in pair['C3'].items() if k != 'stress_checks'}))
    # These are the accepted review's observed decisions, not a fresh evaluation or promotion.
    if any(c['qualified'] for c in comparisons if c['kind'] == 'live'):
        raise ValueError('归档实盘复核结论与验收范围不符')
    scenarios = []
    for key, label in SCENARIOS.items():
        account = review['accounts'][name]['candidate/' + key]
        scenarios.append(dict(id=key, label=label, metrics={k: account[k] for k in METRICS},
                              ending_nav_cny=account['final_nav_cny'], filled_orders=account['filled_orders'],
                              fees_cny=account['fees_cny'], average_exposure=account['mean_gross']))
    return dict(status='ineligible', qualified=False, title='2020 起连续账户点名复核',
                summary='共同可比区间内收益优势处于 C3 噪声余量内，回撤更深，匹配压力情景倒挂；不具备实盘点名资格。',
                start=start, end=end, sessions=sessions, initial_cash=50000, exposure_class='contaminated_retest',
                source=dict(review_sha256=REVIEW_SHA, review_bytes=REVIEW_BYTES, run_id=receipt['run_id'],
                            artifact_sha256=receipt['artifact']['sha256'], environment=receipt['scope']),
                scenarios=scenarios, comparisons=comparisons, health_checks=_health_checks(diagnostic['flags']),
                limitations=[
                    'AER255 共同区间止于 2026-11-17，较目标少 14 个交易日；修复后 Top1 止于 2026-09-30，少 43 个交易日。完整实盘对照及全段 C3 未观测。',
                    'AER255 中央原账户无匹配 10 bp 成本账；同执行口径账户补充该敏感性，不替换中央原账户。Top1 保留历史形成认证限制。',
                    '普通账户自 2020-01-02 以 50,000 元空仓起账，持续持仓至 2026-12-07；不拼接 V1/V2/V3 独立账户。既有 p 值及已暴露历史属性不变。',
                    '部分成交缺少完整 ADV20；真实开盘深度、排队位置、来源修订版本及全市场历史退市覆盖未观测。回执未认证实盘开盘可交易性或生产采用。',
                ])


def continuous_window(nomination):
    source = nomination['source']
    window = dict(id='continuous-2020', vault='Continuous', title='连续账户 · 2020–2026', status='done', diagnostic=True,
                receipt=source['run_id'] + '/' + source['artifact_sha256'],
                start=nomination['start'], end=nomination['end'], sessions=nomination['sessions'])
    if 'continuous_accounts' in nomination:
        window['account_refs'] = nomination['continuous_accounts']
    return window
