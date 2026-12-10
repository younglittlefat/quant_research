const stages = { open: '探索中', sealed: '已锁定', unsealed: '已验真' };
const titles = { 'V3-Early': '早段留出 (V3-Early)', V1: '探索期 (V1)', V2: '交叉验证 (V2)', 'V3-Recent': '近段留出 (V3-Recent)' };
const pools = { aer_etf: '17 只 ETF', trend_etf: 'ETF 池', trend_mainboard: '主板股票池' };
const colors = { strategy: '#0f766e', liquidity_base: '#64748b', aer255_live_base: '#d97706',
  pool_equal_weight: '#0891b2', csi300_etf: '#2563eb', sp500_etf: '#be5796', nasdaq100_etf: '#7c3aed' };
const defaults = ['liquidity_base', 'aer255_live_base'];
const exposureLabels = { contaminated_retest: '已暴露样本复测', clean_lockbox: '未暴露留出样本', exploration: '探索样本' };
const pValue = n => Number.isFinite(n) ? (n === 1 ? '1.0' : n.toFixed(4)) : '—';
const runStates = { failed: '失败', done: '已完成', pending: '等待结果' };
const table = (head, rows) => `<div class="table-container"><table><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
const heading = title => `<div class="section-heading"><h2>${title}</h2></div>`;
const formula = spec => (spec?.signal_code || '').replace(/^def f\(X\):\s*/, '').trim();

export async function showBlindResearch({ page, api, esc, pct, signedPct, decimal, navChart, bindInteractiveChart,
  loading, renderError, active, preferredBatch }) {
  const root = '/api/blind-research/batches';
  let batch, curves, selected, windowId, batches = [], checked = new Set(defaults);
  let revision = 0;
  const locked = '批次仍在探索或已锁定，验真后可查看入围策略、交易日期和账户曲线。';
  const cell = text => `<td>${text}</td>`;
  const row = values => `<tr>${values.map(cell).join('')}</tr>`;
  const badge = (text, good) => `<span class="badge badge-${good ? 'teal' : 'neutral'}">${esc(text)}</span>`;
  const windowTitle = w => `${titles[w.vault] || w.vault}${w.view && w.view !== 'original' ? ' · ' + w.view : ''}${w.diagnostic ? ' · 补充诊断' : ''}`;
  const card = (label, value, hint) => `<div class="summary-item tone-teal"><p class="summary-label">${label}</p>
    <p class="blind-value">${esc(value)}</p><p class="summary-hint">${esc(hint)}</p></div>`;
  const paramNames = {rebalance_step: '调仓间隔', top_k: '入选数', volatility_target: '波动率目标', weight_cap: '单只上限'};
  const params = spec => Object.entries(spec?.construction || {}).map(([k,v]) => {
    if (k === 'mode') return v === 'long_only' ? '只做多' : v;
    const value = k === 'volatility_target' || k === 'weight_cap' ? pct(v) : v;
    return `${paramNames[k] || k} ${value}${k === 'rebalance_step' ? ' 日' : ''}`;
  }).join(' · ');
  const v2Badge = t => {
    const result = t.feedback?.threshold ?? t.threshold;
    return badge(result === 'pass' ? '通过' : result === 'fail' ? '未通过' : runStates[t.status] || '未登记', result === 'pass');
  };

  function shortTable() {
    if (!batch.shortlisted.length) return `<p class="panel-card">${batch.phase === 'unsealed' ? '本批次暂无入围策略。' : locked}</p>`;
    const windows = ['V1', 'V2', 'V3-Early', 'V3-Recent'];
    const outcome = w => {
      if (w.status === 'failed') return badge(`原验真失败 (p=${pValue(w.p_holm)})`, false);
      const label = w.diagnostic ? '补充诊断' : w.view && w.view !== 'original' ? w.view : '';
      const value = w.error || signedPct(w.metrics?.total_return);
      return `<div>${w.vault === 'V2' ? v2Badge(w) : ''} ${esc(label)} ${esc(value)}</div>
        <small>${w.metrics ? '回撤 ' + pct(w.metrics.max_drawdown) : esc(runStates[w.status])}${w.p_value != null ? ' · p ' + pValue(w.p_value) : ''}</small>`;
    };
    return table(['排名 / 定义', '信号公式与构建参数', 'V1 仓位 / 现金', ...windows.map(v => titles[v])],
      batch.shortlisted.map((r, i) => {
        const v1 = r.windows.find(w => w.vault === 'V1');
        return `<tr data-candidate="${esc(r.id)}"><td><button class="button button-quiet" type="button" data-pick="${esc(r.id)}"
          aria-label="查看第 ${i + 1} 名策略" title="${esc(r.definition)}">#${i+1} · ${esc(r.definition.slice(0,8))}</button></td>
          <td><code>${esc(formula(r.spec))}</code><small>${esc(params(r.spec))}</small></td>
          <td>${pct(v1?.average_exposure)}<small>现金 ${pct(v1?.cash_ratio)}</small></td>
          ${windows.map(v => cell(r.windows.filter(w => w.vault === v).map(outcome).join('') || '—')).join('')}</tr>`;
      }).join(''));
  }

  function trialsTable() {
    const v2 = batch.trials.filter(t => t.vault === 'V2');
    const rows = batch.trials.filter(t => t.vault === 'V1').map(t => {
      const m = t.feedback?.metrics || {}, spec = t.spec;
      const hit = t.feedback?.prediction_hit;
      return row([
        `<abbr title="${esc(t.id)}">${esc(t.id.slice(0,8))}</abbr><small>${esc(runStates[t.status])}</small>`,
        spec ? `<code>${esc(formula(spec))}</code><details><summary>经济假设与参数</summary>${esc(spec.hypothesis)}<small>${esc(params(spec))}</small></details>` : '验真后展示',
        `${esc(spec?.regime_prediction || '—')}<small>${hit === true ? '命中' : hit === false ? '未命中' : '—'}</small>`,
        decimal(m.excess_sharpe?.[0]), [1,5,10,20,60].map(n => decimal(m['rank_ic_' + n]?.[0])).join(' / '),
        [m.turnover, m.double_cost_delta, m.delay_delta].map(v => decimal(v?.[0])).join(' / '),
        v2.filter(other => other.definition === t.definition).map(v2Badge).join(' ') || '未提交',
      ]);
    }).join('');
    return table(['V1 实验', '信号与假设', '状态预测', '量化超额 Sharpe', 'Rank-IC · 1/5/10/20/60d', '换手 / 双倍成本Δ / 延迟Δ', 'V2'], rows)
      + `<details class="panel-card"><summary>交叉验证 (V2) · ${v2.length} 次</summary>${table(['实验', '定义', '结果'], v2.map(t =>
        row([esc(t.id), esc(t.definition.slice(0,12)), v2Badge(t)])).join(''))}</details>
      ${batch.proposer_log ? `<details class="panel-card"><summary>迭代推理日志</summary><pre>${esc(batch.proposer_log)}</pre></details>` : ''}`;
  }

  function showDetail() {
    const {phase, counts, budgets, holm} = batch;
    const exposure = [...new Set((batch.vaults || []).filter(v => v.name !== 'V0').map(v => exposureLabels[v.exposure_status] || v.exposure_status))].join(' · ');
    const p = Object.values(holm || {});
    const status = batch.contamination_count ? '存在越界披露' : '合规';
    page.innerHTML = `<div class="blind-view"><div class="page-heading"><div><p class="eyebrow">BLIND RESEARCH</p><h1>盲测研究</h1></div>
      <label>研究批次 <select id="blind-batch">${batches.map(b => `<option value="${esc(b.id)}" ${b.id===batch.id?'selected':''}>${esc(b.id)}</option>`).join('')}</select></label></div>
      <div class="summary-strip blind-kpis">
      ${card('批次状态', stages[phase] || '状态待核', `${pools[batch.adapter] || batch.asset_class} · ${batch.feature_count} 项特征`)}
      ${card('查询预算', 'C5 · ' + batch.c5, `V1 ${counts.V1}/${budgets.V1} · V2 ${counts.V2}/${budgets.V2} · V3 ${counts.V3}`)}
      ${card('样本暴露', status, `${exposure || '样本信息待验真'} · 越界披露 ${batch.contamination_count} 次`)}
      ${card('准入状态', batch.promotion_status, p.length ? `正式 Holm p · ${pValue(Math.min(...p))}${Math.max(...p) !== Math.min(...p) ? ' 至 ' + pValue(Math.max(...p)) : ''}（${p.length} 项）` : '正式 Holm p 待验真')}
      </div><section>${heading('入围策略跨期表现')}${shortTable()}</section>
      <section>${heading('净值曲线与基准对比')}<div id="blind-chart" aria-live="polite">${batch.shortlisted.length ? '' : `<p>${phase !== 'unsealed' ? locked : '暂无可读账户。'}</p>`}</div></section>
      <section>${heading('全量迭代实验记录')}${trialsTable()}</section></div>`;
    page.querySelector('#blind-batch').onchange = e => loadBatch(e.target.value);
    page.querySelectorAll('[data-candidate]').forEach(tr => { tr.onclick = () => loadCandidate(tr.dataset.candidate); });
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
      <small>${esc(s.dates[0])} — ${esc(s.dates.at(-1))} · 每日 1 − 现金 / 净资产</small></figure>`;
  }

  function draw() {
    const target = page.querySelector('#blind-chart');
    const order = Object.keys(titles);
    const available = curves.windows.filter(w => w.series || w.error).sort((a,b) => order.indexOf(a.vault) - order.indexOf(b.vault));
    const w = available.find(r => r.id === windowId);
    if (!w) { target.textContent = '暂无已核验的账户曲线。'; return; }
    const selector = `<label>观察窗口 <select id="blind-window">${available.map(r =>
      `<option value="${esc(r.id)}" ${r.id === w.id ? 'selected' : ''}>${esc(windowTitle(r))}</option>`).join('')}</select></label>`;
    const labels = { strategy: '入围策略', ...curves.benchmarks };
    target.innerHTML = `<div class="blind-controls">${selector}<strong>策略 ${esc(selected.slice(0,12))}</strong></div>`;
    target.querySelector('select').onchange = e => { windowId = e.target.value; draw(); target.querySelector('select').focus(); };
    if (!w.series) { target.insertAdjacentHTML('beforeend', `<p>${esc(w.error)}</p>`); return; }
    const lines = w.series, s = lines.strategy;
    const ids = ['strategy', ...Object.keys(curves.benchmarks).filter(k => checked.has(k) && lines[k])];
    const points = new Map(s.dates.map((date,i) => [date, { date, strategy: s.nav[i] }]));
    for (const id of ids.slice(1)) lines[id].dates.forEach((d,i) => { points.get(d)[id] = lines[id].nav[i]; });
    const statsRow = (label, line, m = line.metrics) => row([esc(label), `${esc(line.dates[0])} — ${esc(line.dates.at(-1))}`,
      signedPct(m.total_return), signedPct(m.annual_return), pct(m.annual_volatility), pct(m.max_drawdown), decimal(m.sharpe)]);
    const stats = ids.map(k => statsRow(labels[k], lines[k]) + (lines[k].candidate_metrics ? statsRow('候选 · 同重叠区间', lines[k], lines[k].candidate_metrics) : '')).join('');
    const specs = ids.map(k => [k, labels[k], colors[k], k === 'liquidity_base' ? '6 4' : '', k === 'strategy' ? 2.6 : 1.7]);
    const [run, sha] = w.receipt.split('/');
    target.insertAdjacentHTML('beforeend', `<div class="panel-card"><fieldset class="blind-checks"><legend>叠加基准</legend>${Object.entries(curves.benchmarks).map(([k,label]) =>
      `<label><input type="checkbox" value="${esc(k)}" ${ids.includes(k)?'checked':''} ${lines[k]?'':'disabled'}>${esc(label)}${lines[k]?'':' · 无同窗数据'}</label>`).join('')}</fieldset>
      ${w.diagnostic ? '<p class="comparison-note">补充诊断 · 正式 Holm p 以跨期表现表为准。</p>' : ''}
      ${navChart([...points.values()], { seriesSpecs: specs })}
      ${ids.filter(k => lines[k].note).map(k => `<p class="comparison-note">${esc(labels[k])} · ${esc(lines[k].note)}</p>`).join('')}
      ${table(['账户或基准', '统计区间', '累计收益', '年化收益', '年化波动', '最大回撤', 'Sharpe'], stats)}
      <div class="blind-figures">${annualChart(w)}${exposureChart(s)}</div>
      <p class="blind-source">Rust run ID <code>${esc(run)}</code> · 归档 SHA-256 <code>${esc(sha)}</code></p></div>`);
    target.querySelectorAll('input').forEach(box => { box.onchange = () => {
      if (box.checked) checked.add(box.value); else checked.delete(box.value);
      draw(); target.querySelector(`input[value="${box.value}"]`).focus({preventScroll:true});
    }; });
    bindInteractiveChart();
  }

  async function loadCandidate(id) {
    const rev = ++revision;
    selected = id;
    page.querySelectorAll('[data-pick]').forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.pick === id)));
    const target = page.querySelector('#blind-chart');
    target.innerHTML = loading('正在核对归档账表与基准…');
    try {
      const result = await api(`${root}/${encodeURIComponent(batch.id)}/candidates/${encodeURIComponent(id)}/curves`);
      if (!active() || rev !== revision) return;
      if (result.locked) { await loadBatch(batch.id); return; }
      curves = result;
      windowId = (curves.windows.find(w => w.vault === 'V1' && w.series) || curves.windows.find(w => w.series || w.error))?.id;
      draw();
    } catch (e) { if (active() && rev === revision) renderError(target, e.message); }
  }

  async function loadBatch(id) {
    const rev = ++revision;
    page.innerHTML = loading('正在读取批次与全量迭代实验记录…');
    try {
      const result = await api(`${root}/${encodeURIComponent(id)}`);
      if (!active() || rev !== revision) return;
      batch = result;
      checked = new Set(defaults);
      showDetail();
      if (batch.shortlisted.length) await loadCandidate(batch.shortlisted[0].id);
    } catch (e) { if (active() && rev === revision) renderError(page, e.message); }
  }

  page.setAttribute('aria-busy','true');
  page.innerHTML = loading('正在读取研究批次…');
  try {
    batches = (await api(root)).batches;
    if (!active()) return;
    if (batches.length) await loadBatch(batches.find(b => b.id === preferredBatch)?.id || batches[0].id);
    else page.innerHTML = '<h1>盲测研究</h1><p>尚无登记的研究批次。</p>';
  } catch (e) { if (active()) renderError(page, e.message); }
  finally { if (active()) page.setAttribute('aria-busy','false'); }
}
