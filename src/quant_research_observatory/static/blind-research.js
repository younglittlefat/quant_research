const stages = { open: '探索中', sealed: '已锁定', unsealed: '已验真' };
const titles = { 'V3-Early': '早段留出 (V3-Early)', V1: '探索期 (V1)', V2: '交叉验证 (V2)', 'V3-Recent': '近段留出 (V3-Recent)' };
const shortTitles = { V1: ['探索期', 'V1'], V2: ['交叉验证', 'V2'], 'V3-Early': ['早段留出', 'V3-Early'], 'V3-Recent': ['近段留出', 'V3-Recent'] };
const colors = { strategy: '#0f766e', liquidity_base: '#64748b', aer255_live_base: '#d97706',
  pool_equal_weight: '#0891b2', csi300_etf: '#2563eb', sp500_etf: '#be5796', nasdaq100_etf: '#7c3aed', treasury_etf: '#876c36', live_aer_top1: '#386046',
  live_aer228_gold_bond: '#ac4136', live_t43_opening: '#375ba2', live_fire_i9a3: '#85476b', live_bank_income: '#3a7787' };
const exposureLabels = { contaminated_retest: '已暴露样本复测', clean_lockbox: '未暴露留出样本', exploration: '探索样本' };
const pValue = n => Number.isFinite(n) ? (n === 1 ? '1.0' : n.toFixed(4)) : '—';
const runStates = { failed: '失败', done: '已完成', pending: '等待结果' };
const table = (head, rows, cls = '') => `<div class="table-container ${cls}"><table><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
const heading = title => `<div class="section-heading"><h2>${title}</h2></div>`;
// Strip the wrapper and de-indent the body so the expanded formula reads as written.
const formula = spec => {
  const lines = (spec?.signal_code || '').replace(/^\s*def f\(X\):[^\n]*\n?/, '').split('\n');
  const indent = Math.min(...lines.filter(l => l.trim()).map(l => l.match(/^ */)[0].length), 99);
  return lines.map(l => l.slice(indent === 99 ? 0 : indent)).join('\n').trim();
};
const unique = values => [...new Set(values)];
const factors = spec => unique([...(spec?.signal_code || '').matchAll(/X\[\s*["']([^"']+)["']\s*\]/g)].map(m => m[1]));
const operators = spec => unique([...(spec?.signal_code || '').matchAll(/\b([a-z_][a-z0-9_]*)\s*\(/g)].map(m => m[1]))
  .filter(name => !['f', 'fillna'].includes(name));
const shortPct = v => Number.isFinite(v) ? `${+(v * 100).toFixed(2)}%` : '—';
const tone = v => Number.isFinite(v) ? (v > 0 ? ' pos' : v < 0 ? ' neg' : '') : '';
const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

export async function showBlindResearch({ page, api, esc, pct, signedPct, decimal, navChart, bindInteractiveChart,
  loading, renderError, active, preferredBatch, laneId }) {
  const root = '/api/blind-research/batches';
  let batch, curves, selected, selectedBatch, windowId, lane, checked;
  let revision = 0, batchRevision = 0;
  const locked = '批次仍在探索或已锁定，验真后可查看入围策略、交易日期和账户曲线。';
  const cell = text => `<td>${text}</td>`;
  const row = values => `<tr>${values.map(cell).join('')}</tr>`;
  const badge = (text, good) => `<span class="badge badge-${good ? 'teal' : 'neutral'}">${esc(text)}</span>`;
  const num = (v, text = signedPct(v)) => `<span class="blind-num${tone(v)}">${esc(text)}</span>`;
  const windowTitle = w => `${titles[w.vault] || w.vault}${w.view && w.view !== 'original' ? ' · ' + w.view : ''}${w.diagnostic ? ' · 补充诊断' : ''}`;
  const card = (label, value, hint) => `<div class="summary-item tone-teal"><p class="summary-label">${label}</p>
    <p class="blind-value">${esc(value)}</p><p class="summary-hint">${esc(hint)}</p></div>`;
  const paramNames = {rebalance_step: '调仓间隔', top_k: '入选数', volatility_target: '波动率目标', weight_cap: '单只上限'};
  const params = spec => Object.entries(spec?.construction || {}).map(([k,v]) => {
    if (k === 'mode') return v === 'long_only' ? '只做多' : v;
    const value = k === 'volatility_target' || k === 'weight_cap' ? pct(v) : v;
    return `${paramNames[k] || k} ${value}${k === 'rebalance_step' ? ' 日' : ''}`;
  }).join(' · ');
  const paramChip = ([k, v]) => {
    const text = k === 'mode' ? (v === 'long_only' ? '只做多' : v) : k === 'rebalance_step' ? `${v} 日调仓`
      : k === 'top_k' ? `入选 ${v}` : k === 'volatility_target' ? `波动 ${shortPct(v)}` : k === 'weight_cap' ? `上限 ${shortPct(v)}` : `${k} ${v}`;
    return `<span class="blind-chip" title="${esc(paramNames[k] || k)}">${esc(text)}</span>`;
  };
  // The leaderboard shows at most `limit` chips; the full list lives in the selected-strategy card.
  const signalChips = (spec, limit = Infinity) => {
    const items = [...factors(spec).map(f => [f, '']), ...operators(spec).map(f => [f, ' is-fn'])];
    const rest = items.slice(limit);
    return `<div class="blind-chips">${items.slice(0, limit).map(([f, cls]) => `<code class="blind-chip${cls}"${cls ? ' title="算子"' : ''}>${esc(f)}</code>`).join('')}${rest.length
      ? `<span class="blind-chip is-more" title="${esc(rest.map(([f]) => f).join(' · '))}">+${rest.length} 项</span>` : ''}</div>`;
  };
  const paramChips = spec => `<div class="blind-chips blind-params">${Object.entries(spec?.construction || {}).map(paramChip).join('')}</div>`;
  const v2Badge = t => {
    const result = t.feedback?.threshold ?? t.threshold;
    return badge(result === 'pass' ? '通过' : result === 'fail' ? '未通过' : runStates[t.status] || '未登记', result === 'pass');
  };
  const rankOf = (batchId, id) => lane.leaderboard.findIndex(r => r.id === id && r.batch_id === batchId);

  function windowBlock(w) {
    const tag = w.diagnostic ? '补充诊断' : w.view && w.view !== 'original' ? w.view : '';
    const head = `${tag ? `<span class="blind-tag">${esc(tag)}</span>` : ''}${w.vault === 'V2' && w.status !== 'failed' ? v2Badge(w) : ''}`;
    if (w.status === 'failed') return `<div class="blind-win">${head}${badge('原验真失败', false)}<small>Holm p ${num(null, pValue(w.p_holm))}</small></div>`;
    const m = w.metrics;
    if (!m) return `<div class="blind-win">${head}<small>${esc(w.error || runStates[w.status] || '—')}</small></div>`;
    return `<div class="blind-win">${head}<p class="blind-win-main">${num(m.annual_return)}<span>年化</span></p>
      <small>回撤 ${num(null, pct(m.max_drawdown))}</small><small>累计 ${num(null, signedPct(m.total_return))}</small>
      ${w.p_value != null ? `<small>p ${num(null, pValue(w.p_value))}</small>` : ''}</div>`;
  }

  function shortTable() {
    if (!lane.leaderboard.length) return '<p>暂无已验真的入围策略。</p>';
    const windows = ['V1', 'V2', 'V3-Early', 'V3-Recent'];
    const head = ['策略<small>排名 · 批次</small>', '信号与构建<small>因子 · 参数</small>',
      ...windows.map(v => `${shortTitles[v][0]}<small>${shortTitles[v][1]}</small>`)];
    const rows = lane.leaderboard.map((r, i) => {
      const v1 = r.windows.find(w => w.vault === 'V1');
      const exposure = v1?.average_exposure != null
        ? `<small title="现金 ${esc(pct(v1.cash_ratio))}">仓位 ${num(null, pct(v1.average_exposure))}</small>` : '';
      return `<tr data-candidate="${esc(r.id)}" data-batch="${esc(r.batch_id)}">
        <td data-label="策略"><button class="blind-pick" type="button" data-pick="${esc(r.id)}" aria-pressed="false"
          aria-label="查看第 ${i + 1} 名策略的收益与风险对比" title="${esc(r.definition)}"><span class="blind-rank">#${i + 1}</span><span>${esc(r.definition.slice(0, 8))}</span></button>
          <span class="blind-batch" title="所属批次">${esc(r.batch_id)}</span><small>批内 #${r.rank_in_batch}</small></td>
        <td data-label="信号与构建" title="${esc(formula(r.spec))}">${signalChips(r.spec, 4)}${paramChips(r.spec)}</td>
        ${windows.map(v => `<td data-label="${esc(titles[v])}">${r.windows.filter(w => w.vault === v).map(windowBlock).join('') || '—'}${v === 'V1' ? exposure : ''}</td>`).join('')}</tr>`;
    }).join('');
    return `<div class="table-container blind-board"><table><colgroup><col class="c-id"><col class="c-sig"><col class="c-win" span="4"></colgroup>
      <thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  function trialsTable() {
    const v2 = batch.trials.filter(t => t.vault === 'V2');
    const rows = batch.trials.filter(t => t.vault === 'V1').map(t => {
      const m = t.feedback?.metrics || {}, spec = t.spec;
      const hit = t.feedback?.prediction_hit;
      return row([
        `<abbr title="${esc(t.id)}">${esc(t.id.slice(0,8))}</abbr><small>${esc(runStates[t.status])}</small>`,
        spec ? `${signalChips(spec)}<details><summary>公式、假设与参数</summary><code class="blind-code">${esc(formula(spec))}</code>
          <p class="blind-hypothesis">${esc(spec.hypothesis)}</p><small>${esc(params(spec))}</small></details>` : '验真后展示',
        `${esc(spec?.regime_prediction || '—')}<small>${hit === true ? '命中' : hit === false ? '未命中' : '—'}</small>`,
        decimal(m.excess_sharpe?.[0]), [1,5,10,20,60].map(n => decimal(m['rank_ic_' + n]?.[0])).join(' / '),
        [m.turnover, m.double_cost_delta, m.delay_delta].map(v => decimal(v?.[0])).join(' / '),
        v2.filter(other => other.definition === t.definition).map(v2Badge).join(' ') || '未提交',
      ]);
    }).join('');
    return table(['V1 实验', '信号与假设', '状态预测', '量化超额 Sharpe', 'Rank-IC · 1/5/10/20/60d', '换手 / 双倍成本Δ / 延迟Δ', 'V2'], rows, 'blind-trials')
      + `<details class="panel-card"><summary>交叉验证 (V2) · ${v2.length} 次</summary>${table(['实验', '定义', '结果'], v2.map(t =>
        row([esc(t.id), esc(t.definition.slice(0,12)), v2Badge(t)])).join(''))}</details>
      ${batch.proposer_log ? `<details class="panel-card"><summary>迭代推理日志</summary><pre>${esc(batch.proposer_log)}</pre></details>` : ''}`;
  }

  const laneHref = id => `#blind-research/lane/${encodeURIComponent(id)}`;
  const bestHint = best => {
    const w = best?.v3.find(w => w.vault === 'V3-Recent' && !w.diagnostic && (!w.view || w.view === 'original'));
    return w ? `同策略近段留出年化 ${signedPct(w.metrics.annual_return)}` : '暂无同策略近段留出收益';
  };
  const progress = l => `已验真 ${l.unsealed_count} · 探索中 ${l.open_count} · 已锁定 ${l.sealed_count}`;
  function showOverview(lanes) {
    const total = key => lanes.reduce((n,l) => n+l[key], 0);
    const best = lanes.map(l => l.best_verified).filter(Boolean).sort((a,b) => b.v1.annual_return-a.v1.annual_return)[0];
    page.innerHTML = `<div class="blind-view"><header class="page-heading"><div><p class="eyebrow">BLIND RESEARCH</p><h1>盲测研究总览</h1></div></header>
      <div class="summary-strip blind-kpis">
      ${card('研究方向', lanes.length, `${total('batch_count')} 个研究批次`)}
      ${card('已验真批次', total('unsealed_count'), `探索中 ${total('open_count')} · 已锁定 ${total('sealed_count')}`)}
      ${card('入围策略', total('shortlisted_count'), '已验真批次合计')}
      ${card('已验真最优 V1 年化', signedPct(best?.v1.annual_return), bestHint(best))}</div>
      <section>${heading('盲测研究方向')}<div class="blind-lanes">${lanes.map(l => `<a class="panel-card blind-lane" href="${laneHref(l.id)}">
      <div class="blind-lane-head"><h3>${esc(l.name)}</h3><span aria-hidden="true">↗</span></div>
      <p>${esc(progress(l))}</p><dl><div><dt>入围策略</dt><dd>${l.shortlisted_count}</dd></div>
      <div><dt>最优 V1 年化</dt><dd>${signedPct(l.best_verified?.v1.annual_return)}</dd></div></dl>
      <small>${esc(bestHint(l.best_verified))}</small><footer><span>${l.batch_count} 个批次</span>
      ${badge(`越界披露 ${l.contamination_count} 次`, !l.contamination_count)}</footer></a>`).join('') || '尚无登记的研究方向。'}</div></section></div>`;
  }

  function showLane(lanes) {
    const best = lane.best_verified;
    const statuses = [...new Set(lane.batches.map(b => b.promotion_status))].join(' · ');
    const hasBoard = lane.leaderboard.length > 0;
    page.innerHTML = `<div class="blind-view"><header class="page-heading"><div>
      <nav aria-label="盲测导航"><a href="#blind-research">盲测研究</a> / ${esc(lane.name)}</nav><h1>${esc(lane.name)}</h1></div></header>
      <nav class="blind-tabs" aria-label="切换研究方向">${lanes.map(l => `<a href="${laneHref(l.id)}" ${l.id === lane.id ? 'aria-current="page"' : ''}>${esc(l.pool_label)}</a>`).join('')}</nav>
      <div class="summary-strip blind-kpis">${card('批次进度', `${lane.unsealed_count} / ${lane.batch_count} 已验真`, progress(lane))}
      ${card('入围策略', lane.shortlisted_count, '来自已验真批次')}
      ${card('已验真最优 V1 年化', signedPct(best?.v1.annual_return), bestHint(best))}
      ${card('越界披露', `${lane.contamination_count} 次`, statuses)}</div>
      <section id="blind-board-section" aria-labelledby="blind-board-title"><div class="section-heading"><h2 id="blind-board-title">跨批次入围策略总榜</h2>
        ${hasBoard ? '<p>按探索期 (V1) 年化排序。点击任一策略，页面直接转到其收益与风险对比。</p>' : ''}</div>${shortTable()}</section>
      <section id="blind-compare" class="blind-compare" aria-labelledby="blind-compare-title"><div class="section-heading">
        <h2 id="blind-compare-title" tabindex="-1">收益与风险对比 <span>净值曲线 · 两类基准</span></h2></div>
        <div id="blind-selected"></div><div id="blind-chart" aria-live="polite">${hasBoard ? '' : locked}</div></section>
      <section>${heading('批次下钻')}<label>研究批次 <select id="blind-batch">${lane.batches.map(b =>
        `<option value="${esc(b.id)}">${esc(b.id)} · ${esc(stages[b.phase] || '状态待核')}</option>`).join('')}</select></label>
      <div id="blind-records" aria-live="polite"></div></section></div>`;
    page.querySelector('#blind-batch').onchange = e => loadBatch(e.target.value);
    page.querySelectorAll('[data-candidate]').forEach(tr => {
      tr.onclick = () => loadCandidate(tr.dataset.batch, tr.dataset.candidate, { reveal: true });
    });
  }

  // Bring a section to the top of the viewport, below the sticky top bar, then move focus there.
  function reveal(section, focusTarget) {
    const bar = document.querySelector('.topbar');
    const sticky = bar && ['sticky', 'fixed'].includes(getComputedStyle(bar).position);
    section.style.scrollMarginTop = `${(sticky ? bar.getBoundingClientRect().height : 0) + 12}px`;
    section.scrollIntoView({ block: 'start', behavior: reducedMotion() ? 'auto' : 'smooth' });
    focusTarget?.focus({ preventScroll: true });
  }

  function selectedCard(r) {
    const rank = rankOf(r.batch_id, r.id) + 1;
    return `<div class="blind-selected"><div class="blind-selected-head"><span class="blind-rank-big">#${rank}</span>
      <div><p class="blind-selected-id" title="${esc(r.definition)}">定义 ${esc(r.definition.slice(0, 12))}</p>
      <small>所属批次 ${esc(r.batch_id)} · 批内 #${r.rank_in_batch} · 实验 ${esc(r.id.slice(0, 12))}</small></div>
      <button class="button button-quiet" type="button" data-back>↑ 返回总榜</button></div>
      ${signalChips(r.spec)}${paramChips(r.spec)}${r.spec?.hypothesis ? `<p class="blind-hypothesis">${esc(r.spec.hypothesis)}</p>` : ''}
      <details class="blind-formula"><summary>完整信号公式</summary><code class="blind-code">${esc(formula(r.spec))}</code></details></div>`;
  }

  function annualChart(w) {
    const eligible = curves.windows.filter(r => r.annual_excess && r.vault !== 'V2' &&
      (r.vault !== w.vault || r.id === w.id));
    const years = eligible.flatMap(r => Object.entries(r.annual_excess).map(([year, value]) =>
      ({ year, value, note: windowTitle(r), diagnostic: r.diagnostic }))).sort((a,b) => a.year.localeCompare(b.year));
    const scale = Math.max(.001, ...years.map(y => Math.abs(y.value)));
    return `<figure><figcaption>分年度相对同池基准超额收益</figcaption>
      <div class="blind-bars">${years.map(y => `<div title="${esc(y.note)}"><span>${esc(y.year)}${y.diagnostic ? '*' : ''}</span>
        <span class="blind-bar-track"><i class="${y.value < 0 ? 'negative' : ''}" style="width:${Math.abs(y.value)/scale*50}%"></i></span>
        <b>${signedPct(y.value)}</b></div>`).join('') || '暂无同池基准'}</div>
      <small>各窗口按实际交易日分别复利后相减。星号标示补充诊断。</small></figure>`;
  }

  function exposureChart(s) {
    const path = s.exposure.map((v,i) => `${i?'L':'M'}${(i/(s.exposure.length-1)*400).toFixed(2)},${(100-100*v).toFixed(2)}`).join(' ');
    return `<figure><figcaption>实际权益仓位占比</figcaption>
      <p class="blind-value">${pct(s.metrics.average_exposure)}</p><small>期内日均 · 现金占比 ${pct(s.metrics.cash_ratio)}</small>
      <svg class="blind-exposure" viewBox="-42 -7 442 117" role="img" aria-label="逐日权益仓位，纵轴从 0% 至 100%">
        <path d="${path} L400,100 L0,100 Z" fill="var(--teal-soft)"/>
        ${[0,50,100].map(n => `<text x="-5" y="${104-n}" text-anchor="end" fill="var(--muted)" font-size="12">${n}%</text>
          <line x1="0" x2="400" y1="${100-n}" y2="${100-n}" stroke="var(--line-strong)" stroke-dasharray="3 3"/>`).join('')}
        <path d="${path}" fill="none" stroke="var(--teal)" stroke-width="1.3"/></svg>
      <small>${esc(s.dates[0])} 至 ${esc(s.dates.at(-1))} · 每日 1 − 现金 / 净资产</small></figure>`;
  }

  function draw() {
    const target = page.querySelector('#blind-chart');
    target.style.minHeight = '';
    const order = Object.keys(titles);
    const available = curves.windows.filter(w => w.series || w.error).sort((a,b) => order.indexOf(a.vault) - order.indexOf(b.vault));
    const w = available.find(r => r.id === windowId);
    if (!w) { target.textContent = '暂无已核验的账户曲线。'; return; }
    const selector = `<label>观察窗口 <select id="blind-window">${available.map(r =>
      `<option value="${esc(r.id)}" ${r.id === w.id ? 'selected' : ''}>${esc(windowTitle(r))}</option>`).join('')}</select></label>`;
    const labels = { strategy: '入围策略', ...curves.benchmarks };
    const span = line => `${line.dates[0]} 至 ${line.dates.at(-1)}`;
    target.innerHTML = `<div class="blind-controls">${selector}${w.series ? `<span>${esc(span(w.series.strategy))} · ${w.series.strategy.metrics.sessions ?? w.series.strategy.dates.length} 个交易日</span>` : ''}</div>`;
    target.querySelector('select').onchange = e => { windowId = e.target.value; draw(); target.querySelector('select').focus(); };
    if (!w.series) { target.insertAdjacentHTML('beforeend', `<p>${esc(w.error)}</p>`); return; }
    const lines = w.series, s = lines.strategy;
    const ids = ['strategy', ...Object.keys(curves.benchmarks).filter(k => checked.has(k) && lines[k])];
    const points = new Map(s.dates.map((date,i) => [date, { date, strategy: s.nav[i] }]));
    for (const id of ids.slice(1)) lines[id].dates.forEach((d,i) => { points.get(d)[id] = lines[id].nav[i]; });
    const statsRow = (cls, color, label, sub, m, excess) => `<tr class="${cls}"><th scope="row"><span class="blind-series">
      <i class="blind-dot" style="--dot:${color}" aria-hidden="true"></i><span>${esc(label)}<small>${esc(sub)}</small></span></span></th>
      <td class="n">${num(m.total_return)}</td><td class="n">${num(m.annual_return)}</td><td class="n">${excess == null ? '—' : num(excess)}</td>
      <td class="n">${num(null, pct(m.annual_volatility))}</td><td class="n">${num(null, pct(m.max_drawdown))}</td><td class="n">${num(null, decimal(m.sharpe))}</td></tr>`;
    const stats = ids.map(k => {
      const line = lines[k], paired = line.candidate_metrics || s.metrics;
      const group = k === 'strategy' ? '入围策略' : curves.benchmark_groups.live.includes(k) ? '实盘基准' : '市场基准';
      const excess = k === 'strategy' ? null : paired.annual_return - line.metrics.annual_return;
      const overlap = line.candidate_metrics && (line.dates.length !== s.dates.length || group === '实盘基准');
      return statsRow(k === 'strategy' ? 'is-strategy' : '', colors[k] || '#64748b', labels[k], `${group} · ${span(line)}`, line.metrics, excess)
        + (overlap ? statsRow('is-paired', colors.strategy, `同区间 · ${labels[k]}`, `入围策略 · ${span(line)}`, paired, null) : '');
    }).join('');
    const checks = Object.entries(curves.benchmark_groups).map(([group, keys]) =>
      `<fieldset class="blind-checks" data-group="${group}"><legend>${group === 'market' ? '第一类 · 市场股债 ETF 基准' : '第二类 · 当前实盘策略基准'}</legend>
      <div class="blind-pills">${keys.map(k => `<label class="blind-pill" style="--dot:${colors[k] || '#64748b'}"><input type="checkbox" value="${esc(k)}" ${ids.includes(k)?'checked':''} ${lines[k]?'':'disabled'}><span>${esc(labels[k])}${lines[k]?'':' · 无同窗数据'}</span></label>`).join('')}</div></fieldset>`).join('');
    const specs = ids.map(k => [k, labels[k], colors[k], k === 'liquidity_base' ? '6 4' : '', k === 'strategy' ? 2.6 : 1.7]);
    const [run, sha] = w.receipt.split('/');
    target.insertAdjacentHTML('beforeend', `<div class="panel-card"><div class="blind-bench">${checks}</div>
      ${w.diagnostic ? '<p class="comparison-note">补充诊断 · 正式 Holm p 以跨期表现表为准。</p>' : ''}
      ${navChart([...points.values()], { seriesSpecs: specs })}
      ${ids.filter(k => lines[k].note).map(k => `<p class="comparison-note">${esc(labels[k])} · ${esc(lines[k].note)} ${esc(lines[k].coverage_note || '')}</p>`).join('')}
      <p class="comparison-note">相对超额年化按候选减去基准计算，两者使用同一统计区间。</p>
      ${table(['账户或基准', '累计收益', '年化收益', '相对超额年化', '年化波动', '最大回撤', 'Sharpe'], stats, 'blind-stats')}
      <div class="blind-figures">${annualChart(w)}${exposureChart(s)}</div>
      <p class="blind-source">Rust run ID <code>${esc(run)}</code> · 归档 SHA-256 <code>${esc(sha)}</code></p>
      ${ids.some(k => lines[k].provenance) ? `<details class="blind-ledger-source"><summary>实盘基准账表来源</summary>${ids.filter(k => lines[k].provenance).map(k => {
        const p = lines[k].provenance;
        return `<p>${esc(labels[k])} · ${esc(p.source)} ${esc(p.run_id || p.computation_id)}<br>净值表 SHA-256 <code>${esc(p.daily_equity_sha256)}</code> · ${p.bytes} 字节</p>`;
      }).join('')}</details>` : ''}</div>`);
    target.querySelectorAll('.blind-checks input').forEach(box => { box.onchange = () => {
      if (box.checked) checked.add(box.value); else checked.delete(box.value);
      draw(); target.querySelector(`input[value="${box.value}"]`).focus({preventScroll:true});
    }; });
    bindInteractiveChart();
  }

  async function loadCandidate(batchId, id, { reveal: show = false } = {}) {
    const rev = ++revision;
    selected = id;
    selectedBatch = batchId;
    page.querySelectorAll('[data-pick]').forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.pick === id && btn.closest('tr').dataset.batch === batchId)));
    const entry = lane.leaderboard[rankOf(batchId, id)];
    const head = page.querySelector('#blind-selected');
    head.innerHTML = entry ? selectedCard(entry) : '';
    head.querySelector('[data-back]')?.addEventListener('click', () => {
      const board = page.querySelector('#blind-board-section');
      reveal(board, page.querySelector(`tr[data-batch="${CSS.escape(selectedBatch)}"] [data-pick="${CSS.escape(selected)}"]`));
    });
    const target = page.querySelector('#blind-chart');
    // Hold the current height while loading so the scroll target does not jump.
    if (target.offsetHeight) target.style.minHeight = `${target.offsetHeight}px`;
    target.innerHTML = loading('正在核对归档账表与基准…');
    if (show) reveal(page.querySelector('#blind-compare'), page.querySelector('#blind-compare-title'));
    try {
      const result = await api(`${root}/${encodeURIComponent(batchId)}/candidates/${encodeURIComponent(id)}/curves`);
      if (!active() || rev !== revision) return;
      if (result.locked) { location.reload(); return; }
      curves = result;
      windowId = (curves.windows.find(w => w.vault === 'V1' && w.series) || curves.windows.find(w => w.series || w.error))?.id;
      draw();
    } catch (e) { if (active() && rev === revision) { target.style.minHeight = ''; renderError(target, e.message); } }
  }

  async function loadBatch(id) {
    const version = ++batchRevision;
    const target = page.querySelector('#blind-records');
    target.innerHTML = loading('正在读取全量迭代实验记录…');
    try {
      const result = await api(`${root}/${encodeURIComponent(id)}`);
      if (!active() || version !== batchRevision) return;
      batch = result;
      const counts = batch.counts, budgets = batch.budgets;
      const p = Object.values(batch.holm || {});
      const exposure = [...new Set((batch.vaults || []).filter(v => v.name !== 'V0').map(v => exposureLabels[v.exposure_status] || v.exposure_status))];
      target.innerHTML = `<h3>${esc(batch.id)}</h3><p>${badge(stages[batch.phase] || '状态待核', batch.phase === 'unsealed')}
        ${esc(batch.promotion_status)} · C5 ${batch.c5} · V1 ${counts.V1}/${budgets.V1} · V2 ${counts.V2}/${budgets.V2} · V3 ${counts.V3}</p>
        <p>${batch.phase === 'unsealed' ? esc(exposure.join(' · ')) : locked}
        ${p.length ? ` · Holm p ${pValue(Math.min(...p))} 至 ${pValue(Math.max(...p))}` : ''}</p>
        ${heading('全量迭代实验记录')}${trialsTable()}`;
    } catch (e) { if (active() && version === batchRevision) renderError(target, e.message); }
  }

  page.setAttribute('aria-busy','true');
  page.innerHTML = loading('正在读取研究方向…');
  try {
    const [catalog, detail] = await Promise.all([api('/api/blind-research/lanes'),
      laneId ? api(`/api/blind-research/lanes/${encodeURIComponent(laneId)}`) : null]);
    if (!active()) return;
    if (!detail) { showOverview(catalog.lanes); return; }
    lane = detail;
    checked = new Set(lane.default_benchmarks);
    showLane(catalog.lanes);
    const select = page.querySelector('#blind-batch');
    if (lane.batches.some(b => b.id === preferredBatch)) select.value = preferredBatch;
    const first = lane.leaderboard[0];
    await Promise.all([loadBatch(select.value), first && loadCandidate(first.batch_id, first.id)]);
  } catch (e) { if (active()) renderError(page, e.message); }
  finally { if (active()) page.setAttribute('aria-busy','false'); }
}
