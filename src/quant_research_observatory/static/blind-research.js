const stages = { open: '探索中', sealed: '已锁定', unsealed: '已验真' };
const titles = { 'V3-Early': '早段留出 (V3-Early)', V1: '探索期 (V1)', V2: '交叉验证 (V2)', 'V3-Recent': '近段留出 (V3-Recent)' };
const colors = { strategy: '#0f766e', liquidity_base: '#64748b', aer255_live_base: '#d97706',
  pool_equal_weight: '#0891b2', csi300_etf: '#2563eb', sp500_etf: '#be5796', nasdaq100_etf: '#7c3aed', treasury_etf: '#876c36', live_aer_top1: '#386046',
  live_aer228_gold_bond: '#ac4136', live_t43_opening: '#375ba2', live_fire_i9a3: '#85476b', live_bank_income: '#3a7787' };
const exposureLabels = { contaminated_retest: '已暴露样本复测', clean_lockbox: '未暴露留出样本', exploration: '探索样本' };
const pValue = n => Number.isFinite(n) ? (n === 1 ? '1.0' : n.toFixed(4)) : '—';
const runStates = { failed: '失败', done: '已完成', pending: '等待结果' };
const table = (head, rows) => `<div class="table-container"><table><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
const heading = title => `<div class="section-heading"><h2>${title}</h2></div>`;
const formula = spec => (spec?.signal_code || '').replace(/^def f\(X\):\s*/, '').trim();

export async function showBlindResearch({ page, api, esc, pct, signedPct, decimal, navChart, bindInteractiveChart,
  loading, renderError, active, preferredBatch, laneId }) {
  const root = '/api/blind-research/batches';
  let batch, curves, selected, selectedBatch, windowId, lane, checked;
  let revision = 0, batchRevision = 0;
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
    if (!lane.leaderboard.length) return '<p>暂无已验真的入围策略。</p>';
    const windows = ['V1', 'V2', 'V3-Early', 'V3-Recent'];
    const outcome = w => {
      if (w.status === 'failed') return badge(`原验真失败 (p=${pValue(w.p_holm)})`, false);
      const label = w.diagnostic ? '补充诊断' : w.view && w.view !== 'original' ? w.view : '';
      const value = w.error || signedPct(w.metrics?.total_return);
      return `<div>${w.vault === 'V2' ? v2Badge(w) : ''} ${esc(label)} ${w.metrics ? '累计 ' : ''}${esc(value)}</div>
        <small>${w.metrics ? '年化 ' + signedPct(w.metrics.annual_return) + ' · 回撤 ' + pct(w.metrics.max_drawdown) : esc(runStates[w.status])}${w.p_value != null ? ' · p ' + pValue(w.p_value) : ''}</small>`;
    };
    return table(['排名 / 所属批次 / 定义', '信号公式与构建参数', 'V1 仓位 / 现金', ...windows.map(v => titles[v])],
      lane.leaderboard.map((r, i) => {
        const v1 = r.windows.find(w => w.vault === 'V1');
        return `<tr data-candidate="${esc(r.id)}" data-batch="${esc(r.batch_id)}"><td><button class="button button-quiet" type="button" data-pick="${esc(r.id)}"
          aria-label="查看第 ${i + 1} 名策略" title="${esc(r.definition)}">#${i+1} · ${esc(r.definition.slice(0,8))}</button><small>${badge(r.batch_id, false)} · 批内 #${r.rank_in_batch}</small></td>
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
    page.innerHTML = `<div class="blind-view"><header class="page-heading"><div>
      <nav aria-label="盲测导航"><a href="#blind-research">盲测研究</a> / ${esc(lane.name)}</nav><h1>${esc(lane.name)}</h1></div></header>
      <nav class="blind-tabs" aria-label="切换研究方向">${lanes.map(l => `<a href="${laneHref(l.id)}" ${l.id === lane.id ? 'aria-current="page"' : ''}>${esc(l.pool_label)}</a>`).join('')}</nav>
      <div class="summary-strip blind-kpis">${card('批次进度', `${lane.unsealed_count} / ${lane.batch_count} 已验真`, progress(lane))}
      ${card('入围策略', lane.shortlisted_count, '来自已验真批次')}
      ${card('已验真最优 V1 年化', signedPct(best?.v1.annual_return), bestHint(best))}
      ${card('越界披露', `${lane.contamination_count} 次`, statuses)}</div>
      <section>${heading('跨批次入围策略总榜')}${shortTable()}</section>
      <section>${heading('净值曲线与两类基准对比')}<div id="blind-chart" aria-live="polite">${lane.leaderboard.length ? '' : locked}</div></section>
      <section>${heading('批次下钻')}<label>研究批次 <select id="blind-batch">${lane.batches.map(b =>
        `<option value="${esc(b.id)}">${esc(b.id)} · ${esc(stages[b.phase] || '状态待核')}</option>`).join('')}</select></label>
      <div id="blind-records" aria-live="polite"></div></section></div>`;
    page.querySelector('#blind-batch').onchange = e => loadBatch(e.target.value);
    page.querySelectorAll('[data-candidate]').forEach(tr => {
      tr.onclick = () => loadCandidate(tr.dataset.batch, tr.dataset.candidate);
    });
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
    target.innerHTML = `<div class="blind-controls">${selector}<strong>${esc(selectedBatch)} · 策略 ${esc(selected.slice(0,12))}</strong></div>`;
    target.querySelector('select').onchange = e => { windowId = e.target.value; draw(); target.querySelector('select').focus(); };
    if (!w.series) { target.insertAdjacentHTML('beforeend', `<p>${esc(w.error)}</p>`); return; }
    const lines = w.series, s = lines.strategy;
    const ids = ['strategy', ...Object.keys(curves.benchmarks).filter(k => checked.has(k) && lines[k])];
    const points = new Map(s.dates.map((date,i) => [date, { date, strategy: s.nav[i] }]));
    for (const id of ids.slice(1)) lines[id].dates.forEach((d,i) => { points.get(d)[id] = lines[id].nav[i]; });
    const statsRow = (kind, label, line, m, excess) => row([esc(kind), esc(label),
      `${esc(line.dates[0])} — ${esc(line.dates.at(-1))}`, signedPct(m.total_return), signedPct(m.annual_return),
      signedPct(excess), pct(m.annual_volatility), pct(m.max_drawdown), decimal(m.sharpe)]);
    const stats = ids.map(k => {
      const line = lines[k], paired = line.candidate_metrics || s.metrics;
      const group = k === 'strategy' ? '入围策略' : curves.benchmark_groups.live.includes(k) ? '实盘基准' : '市场基准';
      const excess = k === 'strategy' ? null : paired.annual_return - line.metrics.annual_return;
      const overlap = line.candidate_metrics && (line.dates.length !== s.dates.length || group === '实盘基准');
      return statsRow(group, labels[k], line, line.metrics, excess)
        + (overlap ? statsRow('入围策略', `同区间 · ${labels[k]}`, line, paired, null) : '');
    }).join('');
    const checks = Object.entries(curves.benchmark_groups).map(([group, keys]) =>
      `<fieldset class="blind-checks" data-group="${group}"><legend>${group === 'market' ? '第一类 · 市场股债 ETF 基准' : '第二类 · 当前实盘策略基准'}</legend>
      ${keys.map(k => `<label><input type="checkbox" value="${esc(k)}" ${ids.includes(k)?'checked':''} ${lines[k]?'':'disabled'}>${esc(labels[k])}${lines[k]?'':' · 无同窗数据'}</label>`).join('')}</fieldset>`).join('');
    const specs = ids.map(k => [k, labels[k], colors[k], k === 'liquidity_base' ? '6 4' : '', k === 'strategy' ? 2.6 : 1.7]);
    const [run, sha] = w.receipt.split('/');
    target.insertAdjacentHTML('beforeend', `<div class="panel-card">${checks}
      ${w.diagnostic ? '<p class="comparison-note">补充诊断 · 正式 Holm p 以跨期表现表为准。</p>' : ''}
      ${navChart([...points.values()], { seriesSpecs: specs })}
      ${ids.filter(k => lines[k].note).map(k => `<p class="comparison-note">${esc(labels[k])} · ${esc(lines[k].note)} ${esc(lines[k].coverage_note || '')}</p>`).join('')}
      <p class="comparison-note">相对超额年化按候选减去基准计算，两者使用同一统计区间。</p>
      ${table(['类别', '账户或基准', '统计区间', '累计收益', '年化收益', '相对超额年化', '年化波动', '最大回撤', 'Sharpe'], stats)}
      <div class="blind-figures">${annualChart(w)}${exposureChart(s)}</div>
      <p class="blind-source">Rust run ID <code>${esc(run)}</code> · 归档 SHA-256 <code>${esc(sha)}</code></p>
      ${ids.some(k => lines[k].provenance) ? `<details class="blind-ledger-source"><summary>实盘基准账表来源</summary>${ids.filter(k => lines[k].provenance).map(k => {
        const p = lines[k].provenance;
        return `<p>${esc(labels[k])} · ${esc(p.source)} ${esc(p.run_id || p.computation_id)}<br>净值表 SHA-256 <code>${esc(p.daily_equity_sha256)}</code> · ${p.bytes} 字节</p>`;
      }).join('')}</details>` : ''}</div>`);
    target.querySelectorAll('input').forEach(box => { box.onchange = () => {
      if (box.checked) checked.add(box.value); else checked.delete(box.value);
      draw(); target.querySelector(`input[value="${box.value}"]`).focus({preventScroll:true});
    }; });
    bindInteractiveChart();
  }

  async function loadCandidate(batchId, id) {
    const rev = ++revision;
    selected = id;
    selectedBatch = batchId;
    page.querySelectorAll('[data-pick]').forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.pick === id && btn.closest('tr').dataset.batch === batchId)));
    const target = page.querySelector('#blind-chart');
    target.innerHTML = loading('正在核对归档账表与基准…');
    try {
      const result = await api(`${root}/${encodeURIComponent(batchId)}/candidates/${encodeURIComponent(id)}/curves`);
      if (!active() || rev !== revision) return;
      if (result.locked) { location.reload(); return; }
      curves = result;
      windowId = (curves.windows.find(w => w.vault === 'V1' && w.series) || curves.windows.find(w => w.series || w.error))?.id;
      draw();
    } catch (e) { if (active() && rev === revision) renderError(target, e.message); }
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
