import { showBlindResearch } from './blind-research.js?v=20261211-unique-strategies';

const $ = (selector, scope = document) => scope.querySelector(selector);
const page = $('#page-content');
const dialog = $('#strategy-dialog');

const state = {
  scope: new URLSearchParams(location.search).get('scope') || 'quant_research',
  overview: null,
  lane: null,
  liveDaily: null,
  view: 'overview',
  laneId: null,
  cohort: 'continuous',
  benchmark: 'csi300',
  tablePage: 0,
  comparisonGroup: 'all',
  windowFilter: 'all',
  sortMode: 'flat',
  query: '',
  usabilityFilter: 'all',
  selectionFilter: 'all',
  filter: 'all',
  sort: 'annual_return',
  direction: -1,
  commits: null,
  commitsHeadSha: null,
  routeVersion: 0,
  detailVersion: 0,
  detailId: null,
  pendingUsability: null,
  pendingQuery: null,
};

const apiCache = new Map();
const MAX_CACHE = 48;
const zhCollator = new Intl.Collator('zh-CN');

const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[char]));
const isNumber = value => typeof value === 'number' && Number.isFinite(value);
const number = value => isNumber(value) ? value.toLocaleString('zh-CN') : '—';
const pct = value => isNumber(value) ? `${(value * 100).toFixed(2)}%` : '—';
const signedPct = value => isNumber(value) ? `${value > 0 ? '+' : ''}${(value * 100).toFixed(2)}%` : '—';
const decimal = value => isNumber(value) ? value.toFixed(2) : '—';
const list = value => Array.isArray(value) ? value : [];

const date = value => {
  if (!value) return '日期未提供';
  const parsed = new Date(value);
  return Number.isNaN(parsed.valueOf())
    ? String(value)
    : new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(parsed).replaceAll('/', '.');
};
const dateTime = value => {
  if (!value) return '更新时间未提供';
  const parsed = new Date(value);
  return Number.isNaN(parsed.valueOf())
    ? String(value)
    : new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).format(parsed);
};

const infoIcon = '<svg width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="10" cy="10" r="7.5"/><path d="M10 9v5m0-8v1"/></svg>';
const alertIcon = '<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M10 2.8 18 16.5H2L10 2.8Z"/><path d="M10 8v4m0 2.5v.5"/></svg>';
const checkIcon = '<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="10" cy="10" r="7.5"/><path d="m6.8 10.2 2.2 2.2 4.3-4.6"/></svg>';
const closeIcon = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6"/></svg>';
const searchIcon = '<svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5"/><path d="m13 13 4 4"/></svg>';

const loading = text => `<div class="loading-state" role="status"><span class="loader" aria-hidden="true"></span><p>${esc(text)}</p></div>`;
const empty = (title, text) => `<div class="empty-state"><h3>${esc(title)}</h3><p>${esc(text)}</p></div>`;
const field = (object, ...keys) => {
  for (const key of keys) if (object?.[key] !== undefined && object[key] !== null) return object[key];
  return null;
};

const laneId = lane => String(field(lane, 'id', 'lane', 'key') ?? '');
const laneName = lane => field(lane, 'name', 'label', 'title') || laneId(lane);
const strategyId = row => String(field(row, 'id', 'candidate_id', 'cid', 'item_id') ?? '');
const strategyName = row => field(row, 'name', 'display_name', 'item_id') || strategyId(row);
const statsOf = item => item?.stats || item?.counts || {};
const stat = (item, name) => {
  const aliases = {
    strategies: ['strategies', 'independent_strategies', 'strategy_count', 'total'],
    with_results: ['with_results', 'strategies_with_results', 'result_count', 'completed'],
    full_periods: ['full_periods', 'full_coverage', 'complete_cycles', 'full_cycle_count'],
    qualified: ['qualified', 'qualified_count'],
    unusable_lookahead: ['unusable_lookahead'],
    verified_debiased: ['verified_debiased'],
  };
  return field(statsOf(item), ...(aliases[name] || [name]));
};

const overviewLanes = () => list(state.overview?.lanes);
const currentLane = () => state.lane?.lane?.id === state.laneId
  ? state.lane.lane
  : overviewLanes().find(item => laneId(item) === state.laneId) || {};

const cohortKind = value => value === 'continuous'
  ? 'continuous'
  : /^cash_start_\d{4}$/.test(String(value)) ? 'annual' : 'custom';

const cohortLabel = value => {
  if (value === 'continuous') return '连续窗口';
  if (cohortKind(value) === 'annual') return `${String(value).slice(-4)} 年度`;
  const custom = String(value).match(/^custom_(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})$/);
  if (custom) {
    return custom[1] === '2015-01-05' && custom[2] === '2019-12-31'
      ? `${custom[1]} — ${custom[2]} (早段验证)`
      : `${custom[1]} — ${custom[2]}`;
  }
  return value === 'unknown' ? '日期未确认窗口' : String(value);
};

const benchmarkNames = { treasury: '国债参考', csi300: '沪深300', nasdaq100: '纳斯达克100' };
const scopeNames = { quant_research: '本工程研究', historical_reference: '历史参考', unverified: '归属待核' };
if (!scopeNames[state.scope]) state.scope = 'quant_research';

let pollTimer, pollInFlight = false, pollAgain = false;

/* 4K Font Scale Preference */
function applyFontScale(scale) {
  const valid = ['standard', 'large', 'xlarge'].includes(scale) ? scale : 'large';
  document.documentElement.dataset.fontScale = valid;
  try { localStorage.setItem('qr_obs_font_scale', valid); } catch { /* ignore storage restrictions */ }
  document.querySelectorAll('[data-font-scale]').forEach(btn => {
    btn.setAttribute('aria-pressed', String(btn.dataset.fontScale === valid));
  });
}
try {
  applyFontScale(localStorage.getItem('qr_obs_font_scale') || 'large');
} catch {
  applyFontScale('large');
}

function isUnusable(row) {
  return row?.lookahead?.usable === false;
}
function comparisonUnusable(audit, comparison) {
  if (audit?.usable !== false) return false;
  if (!Array.isArray(audit.affected_comparisons)) return true;
  return audit.affected_comparisons.includes(comparison?.comparison_id);
}
function isVerifiedDebiased(row) {
  return row?.lookahead?.status === 'verified_debiased';
}
function lookaheadBadgeHTML(lookahead, compact = false) {
  if (!lookahead || !lookahead.badge) return '';
  if (lookahead.usable === false) {
    const cls = lookahead.severity === 'critical' ? 'badge-danger-solid' : 'badge-danger';
    return `<span class="badge ${cls}" title="${esc(lookahead.short_reason || '')}">${compact && lookahead.status === 'unusable_hard_lookahead' ? '不可用 · 硬前视' : esc(lookahead.badge)}</span>`;
  }
  if (lookahead.status === 'verified_debiased') {
    return `<span class="badge badge-emerald" title="${esc(lookahead.short_reason || '')}">${compact ? '无前视认证' : esc(lookahead.badge)}</span>`;
  }
  if (lookahead.usable === null) {
    return `<span class="badge badge-warning" title="${esc(lookahead.short_reason || '')}">${esc(lookahead.badge)}</span>`;
  }
  return '';
}

function scopeControls() {
  const counts = state.overview?.scope_counts || {};
  return `<section class="research-scope" aria-label="研究归属">
    <div class="segmented" role="group" aria-label="研究归属筛选">
      ${Object.entries(scopeNames).map(([value, label]) =>
        `<button type="button" data-scope="${value}" aria-pressed="${state.scope === value}">${label} <span>${number(counts[value])}</span></button>`
      ).join('')}
    </div>
    <p>${state.scope === 'quant_research'
      ? '本工程正式研究范围：覆盖全部 6 条研究线、近期动态 ETF 螺旋（R89–R93）及已审计历史螺旋。'
      : state.scope === 'historical_reference'
        ? '仅供查阅的历史定义，不计入本工程策略数、排名或研究待办。'
        : '归属证据不足，单列待核；不推断为本工程研究。'}</p>
  </section>`;
}

async function changeScope(value) {
  if (!scopeNames[value] || value === state.scope) return;
  const version = ++state.routeVersion;
  state.scope = value;
  state.lane = null;
  state.query = '';
  state.usabilityFilter = 'all';
  state.selectionFilter = 'all';
  state.filter = 'all';
  state.tablePage = 0;
  state.comparisonGroup = 'all';
  state.windowFilter = 'all';
  state.cohort = 'continuous';
  clearTimeout(pollTimer);
  if (dialog.open) dialog.close();
  const url = new URL(location.href);
  url.searchParams.set('scope', value);
  history.replaceState(null, '', url);
  page.innerHTML = loading('正在切换研究归属…');
  try {
    const overview = await api('/api/overview', { bypassCache: true });
    if (version !== state.routeVersion) return;
    state.overview = overview;
    sourceStatus();
    await route();
  } catch (error) {
    if (version === state.routeVersion) renderError(page, error.message);
  }
}

async function api(path, options = {}) {
  const { bypassCache = false, ...fetchOpts } = options;
  let url = path;
  if (/^\/api\/(overview|lanes\/|strategies\/)/.test(url)) {
    url += `${url.includes('?') ? '&' : '?'}scope=${encodeURIComponent(state.scope)}`;
  }
  const canCache = !bypassCache && (!fetchOpts.method || fetchOpts.method === 'GET')
    && /^\/api\/(lanes\/|strategies\/)/.test(url)
    && state.overview?.view_revision
    && !state.overview?.refreshing;
  const cacheKey = canCache ? `${state.overview.view_revision}|${url}` : null;
  if (cacheKey && apiCache.has(cacheKey)) {
    const cached = apiCache.get(cacheKey);
    if (!cached.loading) {
      apiCache.delete(cacheKey);
      apiCache.set(cacheKey, cached);
      return cached;
    }
  }
  const response = await fetch(url, { headers: { Accept: 'application/json' }, ...fetchOpts });
  if (!response.ok) {
    let message = '';
    try {
      const body = await response.json();
      message = typeof body.detail === 'string' ? body.detail : body.error || '';
    } catch { /* HTTP status remains useful. */ }
    throw new Error(message || `数据请求未完成（HTTP ${response.status}）`);
  }
  const payload = await response.json();
  if (cacheKey && !payload.loading) {
    apiCache.set(cacheKey, payload);
    if (apiCache.size > MAX_CACHE) {
      const oldest = apiCache.keys().next().value;
      apiCache.delete(oldest);
    }
  }
  return payload;
}

function notify(message) {
  const node = $('#notice');
  node.textContent = message;
  node.hidden = false;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => { node.hidden = true; }, 5000);
}

function renderError(target, message, retry = 'reload') {
  target.innerHTML = `<div class="error-state" role="alert"><p class="eyebrow">SOURCE UNAVAILABLE</p><h3>暂时无法读取研究数据</h3><p>${esc(message)}</p><button class="button button-primary" type="button" data-action="${retry}">重新读取</button></div>`;
}

function sourceStatus() {
  const data = state.overview || {}, source = data.source || {}, node = $('#source-status');
  const stale = data.stale || source.stale, error = data.error || source.error;
  node.className = `source-status ${error ? 'error' : stale ? 'warning' : 'ready'}`;
  node.textContent = error
    ? '数据源存在异常'
    : data.refreshing
      ? '正在更新研究证据…'
      : stale
        ? '来源快照 · 待更新'
        : `更新于 ${dateTime(data.generated_at || source.updated_at)}`;
  node.title = typeof error === 'string' ? error : (source.label || source.name || '研究数据快照');
}

function renderNavigation() {
  const icons = ['◈', '⌁', '↗', '⊞', '⌘', '✦'];
  const liveActiveCount = state.liveDaily?.summary?.active_count
    ?? list(state.overview?.live?.strategies).filter(s => s.enabled && s.mode !== 'research_shadow_signal' && s.status !== 'shadow').length;
  $('#navigation').innerHTML = `
    <a href="#overview" class="nav-link ${state.view === 'overview' ? 'active' : ''}" ${state.view === 'overview' ? 'aria-current="page"' : ''}>
      <span class="nav-icon" aria-hidden="true">◫</span>
      <span class="nav-text">研究总览</span>
    </a>
    <a href="#live-daily" class="nav-link nav-link-live ${state.view === 'live_daily' ? 'active' : ''}" ${state.view === 'live_daily' ? 'aria-current="page"' : ''}>
      <span class="nav-live-dot" aria-hidden="true"></span>
      <span class="nav-text">每日实盘交易</span>
      ${liveActiveCount ? `<span class="nav-number">${number(liveActiveCount)}</span>` : ''}
    </a>
    <div class="nav-divider"></div>
    <a href="#blind-research" class="nav-link ${state.view === 'blind' ? 'active' : ''}" ${state.view === 'blind' ? 'aria-current="page"' : ''}>
      <span class="nav-icon" aria-hidden="true">◎</span><span class="nav-text">盲测研究</span>
    </a>
    <div class="nav-divider"></div>
    <p class="nav-section-label">RESEARCH LANES</p>
    ${overviewLanes().map((lane, index) => {
      const id = laneId(lane);
      const unusable = stat(lane, 'unusable_lookahead') || 0;
      const isCurrent = state.view === 'lane' && id === state.laneId;
      return `<a href="#lane/${encodeURIComponent(id)}" class="nav-link ${isCurrent ? 'active' : ''}" ${isCurrent ? 'aria-current="page"' : ''}>
        <span class="nav-icon" aria-hidden="true">${icons[index % icons.length]}</span>
        <span class="nav-text">${esc(laneName(lane))}</span>
        ${unusable > 0 ? `<span class="nav-warn-dot" title="含 ${unusable} 项历史比较不可用的策略" aria-hidden="true"></span>` : ''}
        <span class="nav-number">${number(stat(lane, 'strategies'))}</span>
      </a>`;
    }).join('')}`;
  $('#breadcrumb-current').textContent = state.view === 'live_daily'
    ? '每日实盘交易'
    : state.view === 'blind' ? '盲测研究' : state.laneId ? laneName(currentLane()) : '总览';
  const topBtn = $('#live-daily-btn');
  if (topBtn) {
    topBtn.classList.toggle('active', state.view === 'live_daily');
    if (state.view === 'live_daily') topBtn.setAttribute('aria-current', 'page');
    else topBtn.removeAttribute('aria-current');
  }
}

function summaryItem(label, value, hint, tone = '') {
  return `<div class="summary-item ${tone}">
    <p class="summary-label">${esc(label)}</p>
    <div class="summary-number">${number(value)}</div>
    <p class="summary-hint">${esc(hint)}</p>
  </div>`;
}

function summaryStrip(item) {
  const unusable = stat(item, 'unusable_lookahead');
  const debiased = stat(item, 'verified_debiased');
  return `<section class="summary-strip" aria-label="研究统计">
    ${summaryItem('去重策略', stat(item, 'strategies'), '按真实经济定义去重', 'tone-teal')}
    ${summaryItem('已有结果', stat(item, 'with_results'), '至少一个已核验研究窗口')}
    ${summaryItem('完整周期覆盖', stat(item, 'full_periods'), '同合同同资金全窗口复盘')}
    ${summaryItem('历史比较不可用', unusable, '含确认前视及既有选池或研究设计限制', unusable > 0 ? 'tone-danger' : '')}
    ${summaryItem('无前视认证', debiased, '认证覆盖范围见逐策略证据', debiased > 0 ? 'tone-emerald' : '')}
  </section>`;
}

function qualification(item) {
  const count = stat(item, 'qualified');
  if (isNumber(count)) return `<span class="badge ${count > 0 ? 'badge-teal' : 'badge-neutral'}">${count} 项通过</span>`;
  if (item?.qualified === true || item?.qualification_status === 'qualified') return '<span class="badge badge-teal">原合同通过</span>';
  if (item?.qualified === false || item?.qualification_status === 'not_qualified') return '<span class="badge badge-neutral">原合同未通过</span>';
  return '<span class="badge badge-neutral">待核验</span>';
}

const liveStatuses = {
  live_evidence: '启用 · 有实盘账本证据',
  configured: '已启用 · 成交未证实',
  shadow: '研究影子信号',
  research_shadow: '研究影子信号',
  historical_live: '历史实盘 · 当前停用',
  disabled: '未启用',
  unknown: '实盘状态未知',
  unavailable: '实盘证据不可读',
  partial: '实盘证据不完整',
  available: '信号与实盘证据可读',
};
const modeLabels = {
  production_signal: '正式信号',
  live_signal: '正式信号',
  research_shadow_signal: '研究影子信号',
  research_shadow: '研究影子信号',
  shadow: '影子信号',
  live: '实盘',
  paper: '模拟运行',
  unknown: '模式未确认',
};

function liveLabel(item) {
  const live = item?.live;
  const confirmed = live?.status === 'live_evidence' && (live?.confirmed_trade_history === true || !!live?.evidence);
  return { label: live?.label || liveStatuses[live?.status] || '未确认实盘', confirmed };
}
function liveBadge(item) {
  const live = liveLabel(item);
  return `<span class="badge ${live.confirmed ? 'badge-teal' : 'badge-neutral'}">${esc(live.label)}</span>`;
}
function liveAuditBadge(audit) {
  if (!audit) return '<span class="badge badge-neutral">未列审计</span>';
  const cls = audit.severity === 'critical' ? 'badge-danger' : audit.severity === 'warning' ? 'badge-warning' : 'badge-teal';
  return `<span class="badge ${cls}">${esc(audit.label)}</span><span class="live-audit-note">${esc(audit.note)}</span>`;
}

function evidenceNote() {
  return `<aside class="evidence-note">${infoIcon}<p><strong>防前视审计原则</strong>：已确认的前视反例、历史股票池覆盖和事后选型证据均可在策略详情中核对。<strong>研究 Base</strong> 是冻结同周期对照；<strong>股债参考</strong> 是市场参照；<strong>实盘</strong> 需独立账本证据。</p></aside>`;
}

function liveEvidence(data) {
  const live = data?.live || {}, strategies = list(live.strategies);
  const evidence = typeof live.evidence === 'string' ? live.evidence : live.evidence ? JSON.stringify(live.evidence) : '';
  return `<details class="live-evidence">
    <summary><span>实盘证据与 2026-12-08 防前视体检 <span class="live-summary-label">${esc(live.label || liveStatuses[live.status] || '未确认实盘')}</span></span><span aria-hidden="true">↗</span></summary>
    <p>${esc(live.note || '正式实盘、影子运行、配置启用与实际成交分别核验；下表同步披露 2026-12-08 实盘防前视审计结论。')}</p>
    ${evidence ? `<p class="live-evidence-source">运行系统：现有每日信号服务，独立于研究归属筛选。${esc(evidence)}</p>` : '<p class="live-evidence-source">当前来源未提供独立实盘证据。</p>'}
    ${strategies.length ? `<div class="table-container"><table><thead><tr><th>策略</th><th>运行模式</th><th>状态</th><th>账户资产（元）</th><th>最近信号</th><th>最近执行</th><th>2026-12-08 防前视审计</th></tr></thead><tbody>${strategies.map(item => `<tr><td>${esc(item.name || item.strategy_id)}</td><td>${esc(modeLabels[item.mode] || '模式未确认')}</td><td>${esc(item.label || liveStatuses[item.status] || '状态未确认')}</td><td title="${esc(item.portfolio_date || '')}">${number(item.equity)}</td><td>${item.last_signal_date ? esc(date(item.last_signal_date)) : '—'}</td><td>${item.last_execution_date ? esc(date(item.last_execution_date)) : '—'}</td><td class="live-audit-cell">${liveAuditBadge(item.audit)}</td></tr>`).join('')}</tbody></table></div>` : ''}
  </details>`;
}

function benchmarkControl() {
  return `<label class="select-wrap benchmark-control"><span>市场参考</span><select id="benchmark-select">${Object.entries(benchmarkNames).map(([key, label]) => `<option value="${key}" ${key === state.benchmark ? 'selected' : ''}>${label}</option>`).join('')}</select></label>`;
}

function sourceDetails(data) {
  const source = data?.source || state.overview?.source || {};
  const rows = [
    ['数据来源', typeof source === 'string' ? source : field(source, 'label', 'name', 'kind')],
    ['来源更新', field(source, 'updated_at', 'observed_at')],
    ['读取时间', data?.generated_at || state.overview?.generated_at],
    ['来源版本', data?.source_revision || state.overview?.source_revision],
    ['来源说明', source.note || source.description],
    ['AER 逐策略审计', data?.lane?.id === 'adaptive_etf_rotation' ? 'reports/aer-bias-audit-20261209/certificates.json' : null],
    ['FIRE 逐策略审计', data?.lane?.id === 'bank_fire_cashflow' ? 'reports/fire-bias-audit-20261210/certificates.json' : null],
    ['逐策略偏差核验', ['trend_following', 'a_share_dividend_income', 'equity_market_neutral', 'financial_sector_tactical_allocation'].includes(data?.lane?.id)
      ? `reports/remaining-bias-audit-20261210/${data.lane.id}/certificates.json` : null],
  ];
  return `<details class="source-details"><summary>数据来源、统计口径与前视审计出处</summary>${rows.filter(([, value]) => value).map(([label, value]) => `<p>${label}：<code>${esc(value)}</code></p>`).join('')}<p>前视偏差判定严格基于仓库官方审计报告与勘误清单（<code>reports/spiral-full-reaudit-20261208/errata.json</code>、<code>reports/live-deployed-strategies-audit-20261208/errata.json</code>、<code>reports/lookahead-audit-20261207/README.md</code>）及签名回执限制字段，不修改任何历史账户或研究账本。</p><p>默认范围为有本工程任务流程与冻结比较登记证据的策略；不同 lane 的资金、窗口与研究合同可能不同，不生成跨 lane 收益排名。统计缺失显示「—」，不填零。</p>${state.scope === 'historical_reference' ? `<p>旧库运行登记（run，非策略数）：${overviewLanes().map(lane => `${esc(laneName(lane))} ${number(lane.legacy?.registered_runs)}`).join('；')}。</p>` : ''}</details>`;
}

const taskStatuses = {
  completed: '已完成', retired: '已退役', active: '进行中', running: '进行中',
  pending: '待处理', paused: '已暂停', blocked: '受阻', failed: '失败',
  closed: '已结案', cancelled: '已取消', unknown: '状态未确认',
};
function taskBadge(task) {
  const status = task?.status;
  return `<span class="badge ${status === 'completed' || status === 'closed' ? 'badge-teal' : status === 'blocked' || status === 'failed' ? 'badge-warning' : 'badge-neutral'}">${esc(taskStatuses[status] || status || '状态未确认')}</span>`;
}

function recentTasksHTML(lanes) {
  if (!lanes.length) return '<p class="text-empty">来源暂未提供最近研究任务。</p>';
  return `<ol class="recent-task-list">${lanes.map(lane => {
    const task = lane.latest_task;
    return `<li><div class="recent-task-heading"><a href="#lane/${encodeURIComponent(laneId(lane))}">${esc(laneName(lane))}<span aria-hidden="true"> ↗</span></a>${taskBadge(task)}</div>${task ? `<p class="recent-task-goal" title="${esc(task.goal || '')}">${esc(task.goal || '来源未提供任务目标。')}</p><div class="recent-task-meta"><span>${number(task.comparison_count)} 条比较</span><span>${number(task.delivery_count)} 条交付</span><time>启动 ${esc(dateTime(task.started_at))}</time></div><p class="recent-task-id">${esc(task.run_id || '任务 ID 未提供')}</p>` : '<p class="text-empty">该方向尚未提供最近任务记录。</p>'}</li>`;
  }).join('')}</ol><p class="task-count-note">比较与交付按记录计数，均不等于已完成策略数。</p>`;
}

function latestTaskPanel(lane) {
  const task = lane.latest_task, stats = statsOf(lane);
  if (!task) return `<section class="latest-task"><div class="section-heading"><h2>最近一轮 <span>LATEST RESEARCH RUN</span></h2></div><p class="text-empty">来源尚未提供该方向的最近研究任务。</p></section>`;
  const exceptions = [
    ['missing_period_cells', '未覆盖或未复盘窗口'],
    ['failed_comparisons', '失败比较'],
    ['blocked_comparisons', '受阻比较'],
    ['source_blocked_comparisons', '来源受阻比较'],
  ];
  return `<section class="latest-task" aria-labelledby="latest-task-heading">
    <div class="section-heading">
      <h2 id="latest-task-heading">最近一轮 <span>LATEST RESEARCH RUN</span></h2>
      <div class="latest-task-state">${taskBadge(task)}<time>启动 ${esc(dateTime(task.started_at))}</time></div>
    </div>
    <div class="latest-task-body">
      <div>
        <p class="latest-task-goal">${esc(task.goal || '来源未提供任务目标。')}</p>
        <p class="latest-task-id">${esc(task.run_id || '任务 ID 未提供')}</p>
      </div>
      <dl class="latest-task-counts">
        <div><dt>比较记录</dt><dd>${number(task.comparison_count)}</dd></div>
        <div><dt>交付记录</dt><dd>${number(task.delivery_count)}</dd></div>
      </dl>
    </div>
    <div class="latest-task-footer">
      <p>记录数量不等于完成策略数；下列为所选范围的历史覆盖与异常记录，不是当前研究待办。</p>
      <div class="task-exception-counts">${exceptions.map(([key, label]) => `<span>${label}<strong>${number(stats[key])}</strong></span>`).join('')}</div>
    </div>
  </section>`;
}

function activityTitle(item) {
  const value = field(item, 'title', 'message', 'name', 'task_id', 'event', 'kind') || '研究记录';
  return ({ revise: '修订研究记录', update: '更新研究状态', create: '建立研究记录', register: '登记研究候选', complete: '完成研究记录', deliver: '交付研究证据' })[value] || value;
}

function activityHTML(items, limit = 6) {
  if (!list(items).length) return '<p class="text-empty">来源暂未提供研究活动记录。</p>';
  return `<ol class="activity-list">${items.slice(0, limit).map(item => `<li class="activity-item"><span class="activity-dot" aria-hidden="true"></span><div><h3>${esc(activityTitle(item))}</h3>${item.description || item.detail ? `<p>${esc(item.description || item.detail)}</p>` : ''}<div class="activity-meta">${item.lane ? `<span>${esc(laneName(overviewLanes().find(lane => laneId(lane) === item.lane) || { id: item.lane }))}</span>` : ''}<time>${esc(dateTime(field(item, 'timestamp', 'at', 'updated_at', 'created_at', 'date')))}</time>${item.status ? `<span>${esc(item.status)}</span>` : ''}</div></div></li>`).join('')}</ol>`;
}

function commitsHTML() {
  if (state.commits === null) return '<p class="text-empty">正在读取版本记录…</p>';
  if (state.commits?.error) return `<p class="text-empty">版本记录暂不可用：${esc(state.commits.error)}</p>`;
  const commits = Array.isArray(state.commits) ? state.commits : list(state.commits?.commits || state.commits?.items);
  if (!commits.length) return '<p class="text-empty">没有可读取的 Git 提交记录。</p>';
  return `<ol class="commit-list">${commits.slice(0, 6).map(commit => `<li><span class="commit-sha">${esc(String(field(commit, 'sha', 'hash', 'commit') || '—').slice(0, 7))}</span><div><p class="commit-message">${esc(field(commit, 'subject', 'message', 'title') || '无提交说明')}</p><p class="commit-date">${esc(dateTime(field(commit, 'timestamp', 'date', 'committed_at')))}${commit.author ? ` · ${esc(typeof commit.author === 'object' ? commit.author.name : commit.author)}` : ''}</p></div></li>`).join('')}</ol>`;
}

function spiralCardHTML(item) {
  const voided = item.usable === false;
  const annTone = voided
    ? 'is-voided'
    : isNumber(item.best_annual_return) ? (item.best_annual_return >= 0 ? 'metric-positive' : 'metric-negative') : '';
  return `<button type="button" class="spiral-card ${item.usable ? 'spiral-clean' : voided ? 'spiral-unusable' : ''}"
          data-jump-lane="${esc(item.lane)}" data-jump-query="${esc(item.query || '')}" data-jump-usability="${item.usable ? 'debiased' : voided ? 'unusable' : 'all'}">
    <div class="spiral-card-head">
      <span class="badge ${item.usable ? 'badge-emerald' : voided ? 'badge-danger-solid' : 'badge-warning'}">${esc(item.badge)}</span>
      <span class="spiral-card-title">${esc(item.label)}</span>
      ${item.window ? `<span class="spiral-card-window">${esc(item.window)} · ${esc(item.metric_basis || '252会话年化')}</span>` : ''}
    </div>
    <div class="spiral-card-metrics">
      <div>
        <span class="spiral-metric-label">已登记</span>
        <span class="spiral-metric-val">${number(item.count)} 项</span>
      </div>
      <div>
        <span class="spiral-metric-label">最高年化</span>
        <span class="spiral-metric-val ${annTone}">${pct(item.best_annual_return)}</span>
        ${item.best_item ? `<span class="spiral-metric-sub" title="最高年化候选 ${esc(item.best_item)}">${esc(item.best_item)}</span>` : ''}
      </div>
      <div>
        <span class="spiral-metric-label">最大回撤</span>
        <span class="spiral-metric-val ${voided ? 'metric-missing' : ''}">${pct(isNumber(item.best_max_drawdown) ? Math.abs(item.best_max_drawdown) : null)}</span>
      </div>
    </div>
    <p class="spiral-card-note">${esc(item.note)}</p>
    <div class="spiral-card-foot">
      <span>${esc(item.lane_name)} · 查看逐项核验依据</span>
      <span aria-hidden="true">→</span>
    </div>
  </button>`;
}

function recentSpiralsHTML(data) {
  const spirals = list(data?.recent_spirals);
  if (!spirals.length) return '';
  const cleanSpirals = spirals.filter(item => item.usable);
  const unusableSpirals = spirals.filter(item => item.usable === false);
  const mixedSpirals = spirals.filter(item => item.usable == null);
  return `<section class="spiral-section" aria-labelledby="spiral-heading">
    <div class="section-heading">
      <h2 id="spiral-heading">最近螺旋提升与防前视状态 <span>SPIRAL PROGRESS & AUDIT</span></h2>
      <p>统一口径：连续普通账户 252 会话年化（报告正文同步披露 365.25 日历 CAGR）</p>
    </div>
    ${cleanSpirals.length ? `<p class="spiral-group-label">逐策略通过无前视认证的轮次</p>
      <div class="spiral-grid">${cleanSpirals.map(spiralCardHTML).join('')}</div>` : ''}
    ${unusableSpirals.length ? `<p class="spiral-group-label is-unusable">历史比较不可用于实盘点名的轮次</p>
      <div class="spiral-grid spiral-grid-unusable">${unusableSpirals.map(spiralCardHTML).join('')}</div>` : ''}
    ${mixedSpirals.length ? `<div class="spiral-grid">${mixedSpirals.map(spiralCardHTML).join('')}</div>` : ''}
  </section>`;
}

function renderOverview() {
  const data = state.overview, lanes = overviewLanes();
  const unusableTotal = stat(data, 'unusable_lookahead') || 0;
  page.innerHTML = `
    ${scopeControls()}
    <div class="page-heading">
      <div>
        <p class="eyebrow">RESEARCH OVERVIEW</p>
        <h1>研究全景</h1>
        <p class="page-description">集中展示全部 6 条研究线、近期无前视螺旋提升（R89–R93）及已审计作废策略的收益与风险证据。</p>
      </div>
      <div class="edition">
        <strong>${esc(date(data.generated_at))}</strong>
        <span>研究快照 · ${lanes.length} 个方向</span>
      </div>
    </div>
    ${data.error || data.stale || data.refreshing ? `<aside class="evidence-note warning">${infoIcon}<p>${esc(data.error || (data.refreshing ? '正在从真实来源构建并补齐研究快照；已读取部分可立即浏览，其余指标将在就绪后自动更新。' : '当前展示来源快照，部分信息可能尚未更新。'))}</p></aside>` : ''}
    ${unusableTotal > 0 ? `<aside class="evidence-note danger">${alertIcon}<p><strong>防前视审计警示：</strong>当前范围共有 <strong class="danger-emph">${number(unusableTotal)} 项策略</strong> 的历史比较不可用于实盘点名。策略详情列明已复现的前视反例或适用的历史限制。</p></aside>` : ''}
    ${summaryStrip(data)}
    ${recentSpiralsHTML(data)}
    <section aria-labelledby="lane-heading">
      <div class="section-heading">
        <h2 id="lane-heading">研究方向总账 <span>THE RESEARCH LANDSCAPE</span></h2>
        <p>独立统计 · 同周期比较 · 前视偏差显式单列</p>
      </div>
      ${lanes.length ? `<div class="lane-ledger">
        <div class="lane-ledger-head" aria-hidden="true">
          <span>策略方向</span><span>去重策略</span><span>已有结果</span><span>完整周期</span><span>前视不可用</span><span>原合同资格</span><span>真实实盘</span><span></span>
        </div>
        ${lanes.map((lane, index) => {
          const lu = stat(lane, 'unusable_lookahead') || 0;
          return `<a class="lane-ledger-row" href="#lane/${encodeURIComponent(laneId(lane))}" aria-label="查看${esc(laneName(lane))}研究">
            <div class="lane-title">
              <span class="lane-index">${String(index + 1).padStart(2, '0')}</span>
              <div><h3>${esc(laneName(lane))}</h3><p>${esc(field(lane, 'subtitle', 'english_name') || laneId(lane))}</p></div>
            </div>
            <span class="ledger-number" aria-label="去重策略 ${number(stat(lane, 'strategies'))}">${number(stat(lane, 'strategies'))}</span>
            <span class="ledger-number" aria-label="已有结果 ${number(stat(lane, 'with_results'))}">${number(stat(lane, 'with_results'))}</span>
            <span class="ledger-number">${number(stat(lane, 'full_periods'))}</span>
            <span>${lu > 0 ? `<span class="badge badge-danger">${number(lu)} 项不可用</span>` : '<span class="badge badge-neutral">0 项不可用</span>'}</span>
            <span>${qualification(lane)}</span>
            <span>${liveBadge(lane)}</span>
            <span class="ledger-arrow" aria-hidden="true">↗</span>
          </a>`;
        }).join('')}
      </div>` : empty('尚无研究目录', '当前数据源未返回可展示的研究方向。')}
    </section>
    ${evidenceNote()}
    ${liveEvidence(data)}
    <div class="lower-grid">
      <section class="panel-card">
        <div class="section-heading"><h2>最近研究活动 <span>RESEARCH LOG</span></h2><p>各方向最近登记任务</p></div>
        ${recentTasksHTML(lanes)}
        <details class="event-details"><summary>查看原始研究事件</summary>${activityHTML(data.activity, 12)}</details>
      </section>
      <section class="panel-card">
        <div class="section-heading"><h2>版本动态 <span>CHANGELOG</span></h2><p>Git · 最新提交</p></div>
        <div id="commits-content">${commitsHTML()}</div>
      </section>
    </div>
    ${sourceDetails(data)}
  `;
}

function periodValues(data) {
  const values = new Set();
  const collect = items => list(items).forEach(item => {
    const value = typeof item === 'string' || typeof item === 'number'
      ? String(item)
      : String(field(item, 'cohort', 'id', 'period', 'year') || '');
    if (value && value !== 'continuous') values.add(value);
  });
  collect(data?.periods); collect(data?.cohorts); collect(data?.strategy?.periods);
  list(data?.strategies).forEach(row => { collect(row.periods); collect(row.comparisons); });
  collect(data?.comparisons);
  return [...values].sort((a, b) => b.localeCompare(a));
}

function periodWindows(data, cohort) {
  const records = [...list(data?.periods), ...list(data?.strategy?.periods), ...list(data?.comparisons), ...list(data?.strategies).flatMap(row => list(row.periods))];
  const windows = records
    .filter(item => typeof item === 'object' && String(field(item, 'cohort', 'id', 'period', 'year')) === cohort)
    .flatMap(item => list(item.windows).length ? item.windows : item.start && item.end ? [[item.start, item.end]] : []);
  const custom = String(cohort).match(/^custom_(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})$/);
  if (custom) windows.push([custom[1], custom[2]]);
  return [...new Set(windows.map(window => Array.isArray(window) ? window.filter(Boolean).join(' — ') : window.start && window.end ? `${window.start} — ${window.end}` : '').filter(Boolean))].sort();
}

function periodControls(data, detail = false) {
  const periods = periodValues(data), kind = cohortKind(state.cohort);
  const annual = periods.filter(value => cohortKind(value) === 'annual');
  const custom = periods.filter(value => cohortKind(value) === 'custom');
  const choices = kind === 'annual' ? annual : kind === 'custom' ? custom : [];
  const windows = periodWindows(data, state.cohort);
  return `<div class="toolbar-group period-controls">
    <div class="segmented" role="group" aria-label="${detail ? '详情' : '策略表'}研究窗口">
      <button type="button" data-action="cohort-continuous" data-detail="${detail}" aria-pressed="${kind === 'continuous'}">连续窗口</button>
      <button type="button" data-action="cohort-annual" data-detail="${detail}" aria-pressed="${kind === 'annual'}" ${!annual.length ? 'disabled title="来源未提供年度窗口"' : ''}>年度窗口</button>
      ${custom.length ? `<button type="button" data-action="cohort-custom" data-detail="${detail}" aria-pressed="${kind === 'custom'}">其他/早段窗口</button>` : ''}
    </div>
    ${choices.length ? `<label class="select-wrap"><span class="sr-only">选择${kind === 'annual' ? '年度' : '日期窗口'}</span><select data-control="cohort" data-detail="${detail}" class="${kind === 'custom' ? 'custom-period-select' : ''}">${choices.map(value => `<option value="${esc(value)}" ${value === state.cohort ? 'selected' : ''}>${esc(cohortLabel(value))}</option>`).join('')}</select></label>` : ''}
    ${windows.length ? `<span class="period-dates" title="${esc(windows.join('；'))}">${windows.length === 1 ? esc(windows[0]) : `${windows.length} 个实际日期区间 · 详见各比较组`}</span>` : ''}
  </div>`;
}

function comparisonFor(row) {
  const comparisons = list(row.comparisons);
  const match = comparisons.find(item => String(field(item, 'cohort', 'period', 'year')) === state.cohort);
  if (match) return match;
  const period = list(row.periods).find(item => typeof item === 'object' && String(field(item, 'cohort', 'id', 'period', 'year')) === state.cohort);
  if (period?.metrics) return period;
  if (row.metrics && (row.cohort === state.cohort || (!row.cohort && (state.lane?.cohort === state.cohort || state.cohort === 'continuous')))) return row;
  return null;
}

function metricsFor(row) { return comparisonFor(row)?.metrics || {}; }
function numericFor(row, key) {
  const comparison = comparisonFor(row), metrics = metricsFor(row);
  if (key === 'excess_base') return field(row, 'excess_base') ?? field(comparison, 'excess_base') ?? field(metrics, 'excess_base', 'excess_return_base');
  if (key === 'excess_market') return field(row, 'excess_market') ?? field(comparison, 'excess_market') ?? field(metrics, 'excess_market', 'excess_return_market');
  if (key === 'max_drawdown') return isNumber(metrics[key]) ? Math.abs(metrics[key]) : null;
  return metrics[key];
}

function coverage(row) {
  const obj = row.coverage || {};
  const total = Array.isArray(obj.required) ? obj.required.length : obj.required;
  const done = Array.isArray(obj.completed_reviewed) ? obj.completed_reviewed.length : obj.completed_reviewed;
  if (!isNumber(total)) return '<span class="metric-missing">—</span>';
  const bars = total > 0 && total <= 12
    ? `<span class="coverage-cells" aria-hidden="true">${Array.from({ length: total }, (_, index) => `<i class="${isNumber(done) && index < done ? 'filled' : ''}"></i>`).join('')}</span>`
    : '';
  return `<span class="coverage-count">${number(done)} / ${number(total)}${row.full_period_coverage === true ? '<span class="coverage-confirmed" aria-label="完整周期已核验"> ✓</span>' : ''}</span>${bars}`;
}

function coverageTitle(row) {
  const obj = row.coverage || {};
  if (obj.required == null) return '来源未提供冻结周期要求，不能推断完整周期覆盖。';
  const missing = list(obj.missing).map(value => cohortLabel(typeof value === 'object' ? value.cohort : value));
  return `${row.full_period_coverage === true ? '同合同、同资金完整周期已核验。' : '完整周期尚未确认；单格完成不等于同资金全周期通过。'}${missing.length ? `历史未覆盖或未复盘：${missing.join('；')}` : '已登记要求中的窗口均有完成及复盘记录。'}`;
}

function comparisonGroup(row) { return row.comparison_group || comparisonFor(row)?.comparison_group || row.selected?.comparison_group || null; }
function groupsForLane() {
  const rankingGroups = list(state.lane?.rankings || state.lane?.lane?.rankings)
    .filter(item => item.cohort ? item.cohort === state.cohort : state.cohort === 'continuous')
    .map(item => item.comparison_group);
  return [...new Set([...list(state.lane?.strategies).map(comparisonGroup), ...rankingGroups].filter(Boolean))].sort();
}
function groupLabel(id) { return id ? `G${String(groupsForLane().indexOf(id) + 1).padStart(2, '0')}` : '比较组未确认'; }

function comparisonContext(row) {
  const id = comparisonGroup(row);
  const ranking = list(state.lane?.rankings || state.lane?.lane?.rankings).find(item => item.comparison_group === id);
  const selected = row.selected || comparisonFor(row) || {}, context = { ...ranking, ...selected, ...row };
  const windows = context.start && context.end ? [`${context.start} — ${context.end}`] : periodWindows(row, state.cohort);
  const capital = isNumber(context.initial_cash) ? `本金 ${number(context.initial_cash)}` : '本金未提供';
  const scenario = { normal: '标准情景', stress: '压力情景', fee_stress: '费用压力情景' }[context.scenario] || (context.scenario ? `情景 ${context.scenario}` : '情景未提供');
  return { id, windows, capital, scenario };
}

function formatWindowLines(windows) {
  if (!windows.length) return '<span>实际日期未提供</span>';
  return windows.map(w => {
    const parts = String(w).split(/\s*—\s*/);
    return parts.length === 2
      ? `<span>${esc(parts[0])} →</span><span>${esc(parts[1])}</span>`
      : `<span>${esc(w)}</span>`;
  }).join('');
}

function contextCell(row) {
  const context = comparisonContext(row);
  return `<span class="comparison-group-badge">${esc(groupLabel(context.id))}</span><span class="comparison-window">${formatWindowLines(context.windows)}</span><span class="comparison-capital">${esc(context.capital)} · ${esc(context.scenario)}</span>`;
}

function rowWindowKey(row) {
  const ctx = comparisonContext(row);
  return ctx.windows && ctx.windows.length ? ctx.windows[0] : null;
}

function windowsForLane() {
  const counts = new Map();
  for (const row of list(state.lane?.strategies)) {
    const win = rowWindowKey(row);
    if (win) counts.set(win, (counts.get(win) || 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || b[0].localeCompare(a[0]));
}

function groupControls() {
  const groups = groupsForLane().filter(id => list(state.lane?.strategies).some(row => comparisonGroup(row) === id));
  const windows = windowsForLane();
  return `<div class="comparison-context">
    <label class="select-wrap"><span>比较组</span><select id="comparison-group"><option value="all">全部 · ${state.sortMode === 'grouped' ? '分组排序' : '全局排序'}</option>${groups.map(id => `<option value="${esc(id)}" ${state.comparisonGroup === id ? 'selected' : ''}>${esc(groupLabel(id))} · ${esc(id.slice(0, 8))}</option>`).join('')}<option value="unknown" ${state.comparisonGroup === 'unknown' ? 'selected' : ''}>比较组未确认</option></select></label>
    ${windows.length > 1 ? `<label class="select-wrap"><span>时间窗口</span><select id="window-filter"><option value="all">全部窗口 (${windows.length})</option>${windows.map(([win, cnt]) => `<option value="${esc(win)}" ${state.windowFilter === win ? 'selected' : ''}>${esc(win)} (${cnt})</option>`).join('')}</select></label>` : ''}
    <div class="segmented" role="group" aria-label="排序模式">
      <button type="button" data-sort-mode="flat" aria-pressed="${state.sortMode === 'flat'}" title="按所选列数值全局排序，直观对比各候选">全局数值排序</button>
      <button type="button" data-sort-mode="grouped" aria-pressed="${state.sortMode === 'grouped'}" title="仅在相同日期、资金和 Base 的比较组内分别排序">按比较组分段</button>
    </div>
    <p>${state.sortMode === 'grouped' ? '按实际日期、资金、Base 与情景分段；数值仅在各组内排序。' : '按所选列数值全局排序（跨比较组仅供浏览对比，注意核对每行实际窗口与资金）。'}</p>
  </div>`;
}

function rankingsHTML(data) {
  const rankings = list(data.rankings || data.lane?.rankings).filter(item => item.cohort ? item.cohort === state.cohort : state.cohort === 'continuous');
  if (!rankings.length) return '';
  return `<details class="ranking-evidence"><summary>同周期比较结果 <span id="ranking-group-count" data-total-groups="${rankings.length}">${rankings.length} 个独立比较组</span></summary><p>以下仅为各组在固定日期、资金、研究 Base 与情景下的历史年化结果；不代表原合同资格或无前视可用性。</p><div class="table-container"><table><thead><tr><th>比较组 / 实际窗口</th><th>起始资金</th><th>情景</th><th>组内候选</th><th>历史年化领先候选</th><th>年化收益</th></tr></thead><tbody>${rankings.map(item => `<tr><td>${esc(groupLabel(item.comparison_group))}<span class="comparison-window">${esc(item.start || '—')} — ${esc(item.end || '—')}</span></td><td>${number(item.initial_cash)}</td><td>${esc(item.scenario === 'normal' ? '标准情景' : item.scenario || '—')}</td><td>${number(item.candidate_count)}</td><td>${item.candidate_count > 1 && item.best?.candidate_id ? `<span title="比较记录 ${esc(item.best.comparison_id || '未提供')}">${esc(item.best.item_id || item.best.candidate_id)}</span>` : '候选不足以比较'}</td><td>${item.candidate_count > 1 ? pct(item.best?.metrics?.annual_return) : '—'}</td></tr>`).join('')}</tbody></table></div></details>`;
}

const selectionHistory = {
    historical_rank_reuse: '按历史排名入选或复用',
    documented_retrospective_selection: '有历史择优或增列记录',
    documented_retrospective_input_choice: '已有历史观察影响输入选择',
    documented_retrospective_design: '已知前轮结果影响本轮设计',
    historical_ranking_observed: '仅查到历史排名',
    documented_window_reuse: '历史窗口复用',
    documented_parent_result_reuse: '父策略结果复用',
    documented_historical_parent_reuse: '父策略结果复用',
    no_direct_evidence: '未查到直接选型证据',
  };

const selectionLabels = {
  recorded: '历史择优或增列', design: '已知结果影响设计', exposure: '排名、父策略或窗口记录',
  no_direct: '未查到直接选型证据', limited: '证据受限', pending: '已登记待前瞻',
  failed: '已确认选择偏差', passed: '核验通过', unchecked: '尚未核验',
};
function selectionGroup(audit) {
  const finding = list(audit?.findings).find(f => f.label === '选择偏差');
  if (!finding) return 'unchecked';
  if (finding.status === 'prospective_pending') return 'pending';
  if (finding.status === 'fail') return 'failed';
  if (finding.status === 'pass') return 'passed';
  switch (audit.selection_finding) {
    case 'historical_rank_reuse':
    case 'documented_retrospective_selection': return 'recorded';
    case 'documented_retrospective_design':
    case 'documented_retrospective_input_choice': return 'design';
    case 'historical_ranking_observed':
    case 'documented_window_reuse':
    case 'documented_parent_result_reuse':
    case 'documented_historical_parent_reuse': return 'exposure';
    case 'no_direct_evidence': return 'no_direct';
    default: return 'limited';
  }
}
function matchesTiming(row, key) {
  const audit = row.lookahead || {};
  switch (key) {
    case 'all': return true;
    case 'hard': return audit.status === 'unusable_hard_lookahead';
    case 'history': return ['unusable_survivor_exposed', 'unusable_hindsight_patching'].includes(audit.status);
    case 'limited': return audit.status === 'audit_limited';
    case 'unchecked': return !audit.status || ['audit_pending', 'unchecked'].includes(audit.status);
    case 'unusable': return isUnusable(row);
    case 'usable': return audit.usable === true;
    case 'debiased': return isVerifiedDebiased(row);
    default: return false;
  }
}
function auditFiltersHTML(allRows, candidates) {
  const matchesSelection = (row, key) => key === 'all' || selectionGroup(row.lookahead) === key;
  const allTiming = candidates.filter(row => matchesSelection(row, state.selectionFilter));
  const allSelection = candidates.filter(row => matchesTiming(row, state.usabilityFilter));
  function group(label, attribute, options, value, rows, matches) {
    const buttons = Object.entries(options).filter(([key]) =>
      key === 'all' || key === value || allRows.some(row => matches(row, key))
    ).map(([key, name]) => {
      const count = rows.filter(row => matches(row, key)).length;
      const color = ['hard', 'failed'].includes(key) ? 'pill-danger' : key === 'debiased' ? 'pill-emerald' : '';
      return `<button type="button" class="pill-button ${color}" ${attribute}="${key}" aria-pressed="${key === value}" ${!count && key !== value && key !== 'all' ? 'disabled' : ''}>${esc(name)} <span>${number(count)}</span></button>`;
    });
    return `<div class="usability-pills" role="group" aria-label="${label}"><strong class="audit-filter-label">${label}</strong>${buttons.join('')}</div>`;
  }
  const timing = { all: '全部', hard: '确认硬前视', history: '历史规则或选池限制', limited: '证据受限',
                   debiased: '无前视认证', unchecked: '尚未核验' };
  if (state.usabilityFilter === 'unusable') timing.unusable = '历史比较不可用';
  if (allRows.some(row => row.lookahead?.usable)) timing.usable = '仅看可用';
  return group('前视偏差', 'data-filter-pill', timing, state.usabilityFilter, allTiming, matchesTiming)
    + group('选择偏差', 'data-selection-pill', {all: '全部', ...selectionLabels}, state.selectionFilter, allSelection, matchesSelection);
}

function renderLane() {
  const data = state.lane;
  const lane = { ...currentLane(), ...data.lane, live: data.live || currentLane().live };
  const name = laneName(lane);
  const allRows = list(data.strategies);
  const unusableCount = allRows.filter(isUnusable).length;

  page.innerHTML = `
    ${scopeControls()}
    <div class="page-heading">
      <div>
        <p class="eyebrow">LANE / ${esc(state.laneId).toUpperCase()}</p>
        <h1>${esc(name)}</h1>
        <p class="page-description">${esc(lane.description || '核对去重候选的窗口覆盖、同周期表现、防前视审计状态与完整证据。')}</p>
        <div class="lane-meta">${liveBadge(lane)}<span class="live-note">${esc(lane.live?.note || '研究 Base 与真实实盘分别核验。')}</span></div>
      </div>
    </div>
    ${unusableCount > 0 ? `<aside class="evidence-note danger">${alertIcon}<p>已有 <strong class="danger-emph">${number(unusableCount)} 个策略</strong>的历史比较不可用于实盘点名。点开策略可查看具体原因及受影响的比较。</p></aside>` : ''}
    ${summaryStrip(lane)}
    ${latestTaskPanel(lane)}
    ${data.refreshing || data.loading ? `<aside class="evidence-note warning">${infoIcon}<p>正在读取所选窗口的真实证据。结果就绪后将自动更新；缺失指标不参与排序。</p></aside>` : ''}
    <section aria-labelledby="strategies-heading">
      <div class="section-heading">
        <h2 id="strategies-heading">策略研究明细 <span>STRATEGY EXPLORER</span></h2>
        <p>点击任意策略行查看净值曲线与防前视审计证据</p>
      </div>
      <div id="bias-filters" class="bias-filters"></div>
      <div class="toolbar">
        ${periodControls(data)}
        ${benchmarkControl()}
        <div class="toolbar-group toolbar-search">
          <label class="search-box">
            <span class="sr-only">搜索策略名称或 ID</span>
            ${searchIcon}
            <input id="strategy-search" type="search" placeholder="搜索策略 / 轮次 (如 TS92, DSZ04)" value="${esc(state.query)}" autocomplete="off">
          </label>
          <label class="select-wrap">
            <span class="sr-only">按结果状态筛选</span>
            <select id="strategy-filter" title="按结果状态筛选">
              <option value="all" ${state.filter === 'all' ? 'selected' : ''}>全部结果状态</option>
              <option value="results" ${state.filter === 'results' ? 'selected' : ''}>当前窗口有结果</option>
              <option value="qualified" ${state.filter === 'qualified' ? 'selected' : ''}>原合同通过</option>
            </select>
          </label>
        </div>
      </div>
      ${groupControls()}
      ${rankingsHTML(data)}
      <p class="scroll-hint">左右滑动查看全部指标 →</p>
      <div id="strategy-table"></div>
    </section>
    ${evidenceNote()}
    ${liveEvidence(data)}
    <details class="lane-detail-summary">
      <summary>最近研究活动与版本动态</summary>
      <div class="lower-grid">
        <section class="panel-card">${activityHTML(data.activity, 10)}</section>
        <section class="panel-card" id="commits-content">${commitsHTML()}</section>
      </div>
    </details>
    ${sourceDetails(data)}
  `;
  renderTable();
}

function renderTable() {
  const target = $('#strategy-table');
  if (!target || !state.lane) return;
  const queryLower = state.query.trim().toLocaleLowerCase();
  const allRows = list(state.lane.strategies);
  const candidates = allRows.filter(row => {
    if (state.comparisonGroup !== 'all' && (state.comparisonGroup === 'unknown' ? comparisonGroup(row) !== null : comparisonGroup(row) !== state.comparisonGroup)) return false;
    if (state.windowFilter !== 'all' && rowWindowKey(row) !== state.windowFilter) return false;
    if (queryLower) {
      const hay = `${strategyName(row)} ${strategyId(row)} ${row.item_id || ''} ${row.round_label || ''} ${row.lookahead?.badge || ''} ${row.lookahead?.short_reason || ''}`.toLocaleLowerCase();
      if (!hay.includes(queryLower)) return false;
    }
    const comparison = comparisonFor(row);
    if (state.filter === 'results' && !Object.values(metricsFor(row)).some(isNumber)) return false;
    if (state.filter === 'qualified' && row.qualified !== true && comparison?.qualified !== true && row.qualification_status !== 'qualified') return false;
    return true;
  });
  const filterBox = $('#bias-filters');
  const focused = document.activeElement?.closest('#bias-filters button');
  const focusKey = focused?.dataset.filterPill ?? focused?.dataset.selectionPill;
  const focusAttr = focused?.hasAttribute('data-selection-pill') ? 'data-selection-pill' : 'data-filter-pill';
  filterBox.innerHTML = auditFiltersHTML(allRows, candidates);
  if (focusKey) filterBox.querySelector(`[${focusAttr}="${focusKey}"]`)?.focus({preventScroll: true});
  const rows = candidates.filter(row => matchesTiming(row, state.usabilityFilter)
    && (state.selectionFilter === 'all' || selectionGroup(row.lookahead) === state.selectionFilter)).sort((a, b) => {
    if (state.sort !== 'name' && state.sortMode === 'grouped') {
      const ag = comparisonGroup(a), bg = comparisonGroup(b);
      if (ag !== bg) return ag ? bg ? ag.localeCompare(bg) : -1 : 1;
      if (!ag) return zhCollator.compare(strategyName(a), strategyName(b));
    }
    if (state.sort === 'name') return zhCollator.compare(strategyName(a), strategyName(b)) * state.direction;
    const av = numericFor(a, state.sort), bv = numericFor(b, state.sort);
    if (!isNumber(av)) return isNumber(bv) ? 1 : strategyId(a).localeCompare(strategyId(b));
    if (!isNumber(bv)) return -1;
    return (av - bv) * state.direction;
  });

  const pageSize = 50;
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  state.tablePage = Math.min(state.tablePage, pages - 1);
  const displayed = rows.slice(state.tablePage * pageSize, (state.tablePage + 1) * pageSize);

  const columns = [
    ['name', '策略 / 候选与偏差核验'],
    ['context', '比较组 / 实际口径'],
    ['coverage', '窗口覆盖'],
    ['annual_return', '年化收益'],
    ['total_return', '累计收益'],
    ['annual_volatility', '年化波动'],
    ['max_drawdown', '最大回撤'],
    ['sharpe', 'Sharpe'],
    ['excess_base', '超额 · Base'],
    ['excess_market', `年化差 · ${benchmarkNames[state.benchmark]}`],
  ];

  document.querySelectorAll('[data-sort-mode]').forEach(btn => {
    btn.setAttribute('aria-pressed', String(btn.dataset.sortMode === state.sortMode));
  });
  const filterSelect = $('#strategy-filter');
  if (filterSelect && filterSelect.value !== state.filter) filterSelect.value = state.filter;
  const groupCountEl = $('#ranking-group-count');
  if (groupCountEl) {
    const totalGroups = Number(groupCountEl.dataset.totalGroups || 0);
    const visibleGroups = new Set(rows.map(comparisonGroup).filter(Boolean)).size;
    const isFiltered = state.query.trim() || state.usabilityFilter !== 'all' || state.selectionFilter !== 'all' || state.filter !== 'all' || state.comparisonGroup !== 'all' || state.windowFilter !== 'all';
    groupCountEl.textContent = isFiltered && totalGroups > 0
      ? `当前筛选涉及 ${visibleGroups} / ${totalGroups} 个独立比较组`
      : `${totalGroups} 个独立比较组`;
  }
  const hasMarketDiff = displayed.some(row => isNumber(numericFor(row, 'excess_market')));

  target.innerHTML = `${rows.length ? `<div class="table-container" tabindex="0" role="region" aria-label="策略指标表，可横向滚动">
    <table>
      <thead>
        <tr>
          ${columns.map(([key, label]) => {
            const sortTitle = key === 'excess_market' && !hasMarketDiff
              ? `按${label}排序（当前同日历对照未附带该市场差值，点击策略行可查四基准净值对比）`
              : `按${label}排序`;
            return `<th scope="col" ${state.sort === key ? `aria-sort="${state.sort !== 'name' && state.sortMode === 'grouped' && (state.comparisonGroup === 'unknown' || state.comparisonGroup === 'all' && groupsForLane().length !== 1) ? 'other' : state.direction === 1 ? 'ascending' : 'descending'}"` : ''}>${['coverage', 'context'].includes(key) ? label : `<button type="button" data-sort="${key}" title="${esc(sortTitle)}">${label}<span aria-hidden="true">${state.sort === key ? (state.direction === 1 ? '↑' : '↓') : '↕'}</span></button>`}</th>`;
          }).join('')}
        </tr>
      </thead>
      <tbody>
        ${displayed.map(row => {
          const sid = strategyId(row);
          const unusable = isUnusable(row);
          const clean = isVerifiedDebiased(row);
          const la = row.lookahead || {};
          const voided = comparisonUnusable(la, row);
          const rowCls = unusable ? 'strategy-row row-unusable' : clean ? 'strategy-row row-clean' : 'strategy-row';
          const pillCls = unusable ? 'round-unusable' : clean ? 'round-clean' : '';
          const rowTitle = unusable ? `历史比较不可用：${la.short_reason || ''}` : '';
          return `<tr class="${rowCls}" data-open-strategy="${esc(sid)}" ${rowTitle ? `title="${esc(rowTitle)}"` : ''}>
            <td class="strategy-cell">
              <div class="strategy-cell-top">
                ${row.round_label ? `<span class="round-pill ${pillCls}">${esc(row.round_label)}</span>` : ''}
                <button type="button" class="strategy-name" data-strategy="${esc(sid)}" title="${esc(strategyName(row))}">${esc(strategyName(row))}</button>
              </div>
              <div class="strategy-code-line">
                <span class="strategy-code" title="${esc(row.item_id || sid)}">${esc(row.item_id || sid)}</span>
                <span class="ownership-label">${esc(row.ownership_label || scopeNames[state.scope])}</span>
              </div>
              ${la.badge ? `<div class="strategy-audit-line"><span class="audit-axis">前视</span>${lookaheadBadgeHTML(la)}<span class="strategy-audit-reason ${clean ? 'is-clean' : ''}" title="${esc(la.short_reason || '')}">${esc(la.short_reason || '')}</span></div>` : ''}
              <div class="strategy-audit-line"><span class="audit-axis">选择</span><span class="selection-state">${esc(selectionLabels[selectionGroup(la)])}</span></div>
            </td>
            <td class="comparison-context-cell">${contextCell(row)}</td>
            <td class="coverage-cell" title="${esc(coverageTitle(row))}">${coverage(row)}</td>
            ${columns.slice(3).map(([key]) => {
              const value = numericFor(row, key);
              const isReturnLike = key.includes('return') || key.includes('excess');
              const tone = !isNumber(value)
                ? 'metric-missing'
                : voided
                  ? 'metric-cell'
                  : isReturnLike ? (value > 0 ? 'metric-positive' : value < 0 ? 'metric-negative' : '') : '';
              const formatted = key === 'sharpe'
                ? decimal(value)
                : pct(key === 'max_drawdown' && isNumber(value) ? Math.abs(value) : value);
              const voidCls = voided && key === 'annual_return' && isNumber(value) ? 'metric-val-voided' : '';
              return `<td class="${tone}"><span class="${voidCls}">${formatted}</span></td>`;
            }).join('')}
          </tr>`;
        }).join('')}
      </tbody>
    </table>
  </div>` : empty(
    state.query || state.filter !== 'all' || state.usabilityFilter !== 'all' || state.selectionFilter !== 'all' || state.comparisonGroup !== 'all' ? '没有匹配的策略' : '暂无可展示的策略',
    state.query || state.filter !== 'all' || state.usabilityFilter !== 'all' || state.selectionFilter !== 'all' || state.comparisonGroup !== 'all' ? '可调整关键词或将两组偏差筛选分别切回「全部」。' : '当前归属范围没有可展示的候选。',
  )}
  <div class="table-footnote">
    <span class="table-result-status" role="status">共 ${number(rows.length)} 项策略 · ${esc(cohortLabel(state.cohort))}</span>
    ${pages > 1 ? `<div class="pagination"><button class="button button-quiet" data-action="previous-page" aria-label="上一页策略" ${state.tablePage === 0 ? 'disabled' : ''}>← 上一页</button><span>${state.tablePage + 1} / ${pages}</span><button class="button button-quiet" data-action="next-page" aria-label="下一页策略" ${state.tablePage >= pages - 1 ? 'disabled' : ''}>下一页 →</button></div>` : ''}
    <span>红边与年化删除线表示历史比较不可用 · ✓ 表示完整周期已核验 · ${state.sortMode === 'grouped' ? '按比较组内排序' : '按所选列全局排序'}</span>
  </div>`;
}

/* Interactive Daily-Resolution NAV SVG Chart (preserves every daily point) */
let activeChartState = null;

function navChart(nav, { unusable = false, seriesSpecs = null } = {}) {
  const points = Array.isArray(nav) ? nav : list(nav?.points || nav?.data);
  if (!points.length) {
    activeChartState = null;
    return '<div class="chart-empty">当前窗口暂无可读取的账户净值序列。<br>汇总指标不会被反推为净值曲线。</div>';
  }
  const specs = seriesSpecs || [
    ['strategy', unusable ? '策略账户 (作废)' : '策略账户', unusable ? '#94a3b8' : '#0f766e', unusable ? '9 5' : '', 2.6],
    ['base', '研究 Base', unusable ? '#334155' : '#64748b', unusable ? '2 4' : '6 4', 1.8],
    ['treasury', '国债参考', '#d97706', '', 1.7],
    ['csi300', '沪深300', '#2563eb', '', 1.7],
    ['nasdaq100', '纳斯达克100', '#9333ea', '', 1.7],
  ];
  const series = specs.filter(([key]) => points.some(point => isNumber(point[key])));
  if (!series.length) {
    activeChartState = null;
    return '<div class="chart-empty">来源未提供可比较的净值序列。</div>';
  }
  const values = points.flatMap(point => series.map(([key]) => point[key]).filter(isNumber));
  const min = Math.min(...values), max = Math.max(...values);
  const range = max - min || Math.abs(max) * 0.1 || 0.1;
  const lower = min - range * 0.08, upper = max + range * 0.10;
  const width = 860, height = 340, left = 72, right = 18, top = 18, bottom = 44;
  const rootPx = parseFloat(getComputedStyle(document.documentElement).fontSize) || 17;
  const axisFont = Math.round(Math.max(14, Math.min(20, rootPx * 0.86)));
  const x = index => left + index / Math.max(1, points.length - 1) * (width - left - right);
  const y = value => height - bottom - (value - lower) / (upper - lower) * (height - top - bottom);
  const tick = value => Math.abs(value) >= 10000 ? `${(value / 10000).toFixed(1)}万` : Math.abs(value) >= 10 ? value.toFixed(0) : value.toFixed(2);

  // Precompute running peaks for strategy live drawdown readout
  let peak = 1;
  const strategyDrawdowns = points.map(pt => {
    const v = pt.strategy;
    if (!isNumber(v)) return null;
    if (v > peak) peak = v;
    return peak > 0 ? (v / peak) - 1 : 0;
  });

  const grid = Array.from({ length: 5 }, (_, index) => {
    const value = lower + index / 4 * (upper - lower);
    const yy = y(value).toFixed(2);
    return `<line x1="${left}" y1="${yy}" x2="${width - right}" y2="${yy}" stroke="#e2e8f0" stroke-dasharray="3 4"/><text x="${left - 10}" y="${Number(yy) + 5}" text-anchor="end" class="chart-axis" font-size="${axisFont}">${esc(tick(value))}</text>`;
  }).join('');

  // Keep every daily point in each <path>: stride sampling can hide a one-day drawdown.
  const paths = series.map(([key, , color, dash, sw]) => {
    let d = '', connected = false;
    points.forEach((point, index) => {
      if (!isNumber(point[key])) { connected = false; return; }
      d += `${connected ? 'L' : 'M'}${x(index).toFixed(2)},${y(point[key]).toFixed(2)} `;
      connected = true;
    });
    return `<path data-series="${esc(key)}" d="${d}" fill="none" stroke="${color}" stroke-width="${sw}" ${dash ? `stroke-dasharray="${dash}"` : ''} stroke-linejoin="round" stroke-linecap="round"/>`;
  }).join('');

  const tickIndices = [...new Set([0, Math.floor((points.length - 1) * 0.25), Math.floor((points.length - 1) * 0.5), Math.floor((points.length - 1) * 0.75), points.length - 1])];
  const ticks = tickIndices.map(index => {
    const anchor = index === 0 ? 'start' : index === points.length - 1 ? 'end' : 'middle';
    return `<text x="${x(index).toFixed(2)}" y="${height - 12}" text-anchor="${anchor}" class="chart-axis" font-size="${axisFont}">${esc(String(points[index].date || points[index].timestamp || '').slice(0, 10))}</text>`;
  }).join('');

  const watermark = unusable
    ? `<text x="${((left + width - right) / 2).toFixed(1)}" y="${((top + height - bottom) / 2).toFixed(1)}" text-anchor="middle" dominant-baseline="middle" class="chart-watermark" font-size="30">前视偏差 · 历史曲线不可用</text>`
    : '';

  activeChartState = { points, series, strategyDrawdowns, width, height, left, right, top, bottom, lower, upper, aligned: !!seriesSpecs };

  return `<div class="chart-legend">${series.map(([, label, color, dash, sw]) => `<span><svg class="legend-swatch" width="24" height="10" viewBox="0 0 24 10" aria-hidden="true"><line x1="1.5" y1="5" x2="22.5" y2="5" stroke="${color}" stroke-width="${Math.min(2.6, sw)}" ${dash ? `stroke-dasharray="${dash}"` : ''} stroke-linecap="round"/></svg>${label}</span>`).join('')}</div>
    <div class="chart-stage">
      <svg class="nav-chart" id="interactive-nav-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(series.map(([, label]) => label).join('、'))}在当前研究窗口的净值曲线">
        <title>同周期账户净值</title>
        ${grid}
        ${watermark}
        ${paths}
        ${ticks}
        <line id="chart-crosshair" class="chart-crosshair" x1="0" y1="${top}" x2="0" y2="${height - bottom}" hidden/>
      </svg>
      <div id="chart-tooltip" class="chart-tooltip" hidden></div>
    </div>
    <p class="scroll-hint">左右滑动查看完整净值 →</p>
    ${nav?.note ? `<p class="comparison-note">${esc(nav.note)}</p>` : ''}`;
}

function bindInteractiveChart() {
  const svg = $('#interactive-nav-svg');
  const tooltip = $('#chart-tooltip');
  const crosshair = $('#chart-crosshair');
  if (!svg || !tooltip || !crosshair || !activeChartState) return;
  const { points, series, strategyDrawdowns, width, left, right, aligned } = activeChartState;
  const plotW = width - left - right;
  let rafId = 0, lastIdx = -1, pendingClientX = 0;

  const paint = () => {
    rafId = 0;
    const rect = svg.getBoundingClientRect();
    if (!rect.width) return;
    const svgX = ((pendingClientX - rect.left) / rect.width) * width;
    const frac = Math.max(0, Math.min(1, (svgX - left) / plotW));
    const idx = Math.round(frac * (points.length - 1));
    if (idx === lastIdx) return;
    lastIdx = idx;
    const pt = points[idx];
    if (!pt) return;
    const cx = left + (idx / Math.max(1, points.length - 1)) * plotW;
    crosshair.setAttribute('x1', cx.toFixed(2));
    crosshair.setAttribute('x2', cx.toFixed(2));
    crosshair.hidden = false;

    const dd = strategyDrawdowns[idx];
    const rowsHtml = series.map(([key, label, color]) => {
      const val = pt[key];
      if (!isNumber(val)) return '';
      return `<div class="chart-tooltip-row"><span><i style="background:${color}"></i>${esc(label)}</span><strong>${val.toFixed(3)}${aligned ? '' : ` (${signedPct(val - 1)})`}</strong></div>`;
    }).join('') + (isNumber(dd) ? `<div class="chart-tooltip-row"><span>距峰值回撤</span><strong>${pct(Math.abs(dd))}</strong></div>` : '');
    tooltip.innerHTML = `<div class="chart-tooltip-date">${esc(String(pt.date || '').slice(0, 10))}</div>${rowsHtml}`;
    tooltip.hidden = false;
    tooltip.style.left = frac > 0.58 ? '18px' : 'auto';
    tooltip.style.right = frac > 0.58 ? 'auto' : '18px';
  };

  svg.addEventListener('pointermove', event => {
    pendingClientX = event.clientX;
    if (!rafId) rafId = requestAnimationFrame(paint);
  });

  svg.addEventListener('pointerleave', () => {
    if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
    lastIdx = -1;
    crosshair.hidden = true;
    tooltip.hidden = true;
  });
}

function comparisonRows(data) {
  const rows = [];
  const base = data.base_metrics || data.comparison?.base_metrics;
  const baseExcess = data.excess_base ?? (data.comparability === 'same_cohort_base' && isNumber(data.metrics?.annual_return) && isNumber(base?.annual_return) ? data.metrics.annual_return - base.annual_return : null);
  rows.push({ name: '研究 Base', metrics: base || {}, excess: baseExcess, note: data.base_note || '原研究合同冻结的同周期 Base；缺少可比证据时不推算超额。' });
  const benchmarks = data.benchmarks || data.market_references || {};
  for (const [key, name] of [['treasury', '国债参考'], ['csi300', '沪深300'], ['nasdaq100', '纳斯达克100']]) {
    const value = Array.isArray(benchmarks) ? benchmarks.find(item => item.id === key || item.key === key) : benchmarks[key];
    rows.push({
      name: value?.name || name,
      code: value?.code,
      gap: isNumber(value?.missing_sessions) && value.missing_sessions > 0 ? `缺 ${number(value.missing_sessions)} 个交易日` : value?.status === 'unavailable' ? '同周期数据缺失' : '',
      metrics: value?.metrics || value || {},
      excess: value?.excess_annual_return,
      note: value?.note || value?.reason || list(value?.gaps).join('；') || '来源未提供当前窗口的同日历参考数据。',
    });
  }
  return rows;
}

function lookaheadBannerHTML(la) {
  if (!la || !la.badge) return '';
  const findingStatus = { fail: '已确认偏差', limited: '证据受限', pass: '通过', prospective_pending: '已预登记 · 等待前瞻结果' };
  const selection = list(la.findings).find(f => f.label === '选择偏差');
  const selectionHTML = selection ? `<section class="selection-audit"><h3>选择偏差</h3><p><strong>${esc(selectionHistory[la.selection_finding] || selectionLabels[selectionGroup(la)])}</strong></p><p>${esc(selection.reason)}</p></section>` : '';
  const findings = list(la.findings).filter(f => f !== selection).map(f =>
    `<p><strong>${esc(f.label)}</strong>${findingStatus[f.status] ? ' · ' + findingStatus[f.status] : ''} · ${esc(f.reason)}</p>`
  ).join('');
  const example = la.example ? `<details class="source-details"><summary>核验比较与原账引用</summary>
    <p>比较编号 <code>${esc(la.example.comparison_id)}</code></p>
    <p>当前结果 SHA-256 <code>${esc(la.example.result_sha256)}</code></p>
    ${la.example.account_id ? `<p>候选普通账户 <code>${esc(la.example.account_id)}</code></p>` : ''}</details>` : '';
  if (la.usable === false) {
    return `<section class="lookahead-banner" role="alert">
      <div class="lookahead-banner-head">
        <span class="lookahead-banner-title">${alertIcon}前视与历史可用性 · ${esc(la.badge)}</span>
        <span class="badge badge-danger-solid">禁止实盘采纳</span>
      </div>
      <p class="lookahead-banner-body">${esc(la.detail || la.short_reason)}</p>
      ${findings}${example}
      ${list(la.codes).length ? `<div class="lookahead-tags">${la.codes.map(tag => `<span class="lookahead-tag">${esc(tag)}</span>`).join('')}</div>` : ''}
      ${la.evidence_report ? `<p class="lookahead-evidence-ref">审计依据：${esc(la.evidence_report)}</p>` : ''}
    </section>${selectionHTML}`;
  }
  if (la.status === 'verified_debiased') {
    return `<section class="lookahead-banner is-clean">
      <div class="lookahead-banner-head">
        <span class="lookahead-banner-title">${checkIcon}${esc(la.badge)}</span>
        <span class="badge badge-emerald">历史合同核验通过</span>
      </div>
      <p class="lookahead-banner-body">${esc(la.detail || la.short_reason)}</p>
      ${findings}${example}
      ${list(la.codes).length ? `<div class="lookahead-tags">${la.codes.map(tag => `<span class="lookahead-tag">${esc(tag)}</span>`).join('')}</div>` : ''}
      ${la.evidence_report ? `<p class="lookahead-evidence-ref">研究文档：${esc(la.evidence_report)}</p>` : ''}
    </section>${selectionHTML}`;
  }
  if (la.usable === null) {
    return `<section class="evidence-note warning"><div><strong>${esc(la.badge)}</strong>
      <p>${esc(la.detail || la.short_reason)}</p>${findings}${example}
      ${la.evidence_report ? `<p>审计依据：${esc(la.evidence_report)}</p>` : ''}
    </div></section>${selectionHTML}`;
  }
  return '';
}

function renderDetail(data) {
  data = { ...data.strategy, ...data };
  state.detail = data;
  const comparison = data.selected || comparisonFor(data) || data.comparison || data;
  const metrics = comparison.metrics || {};
  const merged = { ...data, ...comparison };
  const limitations = list(data.limitations || comparison.limitations);
  const la = data.lookahead || data.strategy?.lookahead || {};
  const unusable = comparisonUnusable(la, comparison);
  const refs = data.refs || comparison.refs || {
    ...(comparison.result_ref ? { '结果引用': comparison.result_ref } : {}),
    ...(comparison.economic_review_ref ? { '经济复盘': comparison.economic_review_ref } : {}),
    ...(comparison.service_result ? { '工程复测签发': comparison.service_result } : {}),
    ...(data.source_revision ? { '来源版本': data.source_revision } : {}),
  };
  const referenceRows = Array.isArray(refs) ? refs.map(item => [item.label || item.kind || '来源', item.path || item.sha || item.value || item.uri]) : Object.entries(refs);

  $('#detail-content').innerHTML = `
    <header class="detail-header">
      <div class="detail-title-row">
        <div>
          <p class="eyebrow">STRATEGY / RESEARCH EVIDENCE</p>
          <h2 id="detail-title">${esc(strategyName(data))}</h2>
          <p class="detail-code">${esc(data.item_id || strategyId(data))}</p>
        </div>
        <button type="button" class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button>
      </div>
      <div class="lane-meta">
        ${lookaheadBadgeHTML(la)}
        ${data.round_label ? `<span class="round-pill ${unusable ? 'round-unusable' : la.status === 'verified_debiased' ? 'round-clean' : ''}">${esc(data.round_label)}</span>` : ''}
        ${qualification(merged)}
        <span class="badge badge-neutral">${esc(data.strategy?.ownership_label || scopeNames[state.scope])}</span>
        ${unusable ? '<span class="badge badge-danger">实盘：禁止采纳</span>' : '<span class="badge badge-neutral">本候选实盘待核验</span>'}
        <span class="period-tag">${esc(cohortLabel(state.cohort))}</span>
      </div>
    </header>
    <div class="detail-body">
      ${lookaheadBannerHTML(la)}
      ${periodControls(data, true)}
      <div class="detail-metrics">
        ${[
          ['annual_return', '年化收益'],
          ['total_return', '累计收益'],
          ['annual_volatility', '年化波动'],
          ['max_drawdown', '最大回撤'],
          ['sharpe', 'Sharpe'],
        ].map(([key, label]) => {
          const val = metrics[key];
          const isReturnKey = key === 'annual_return' || key === 'total_return';
          const tone = !unusable && isReturnKey && isNumber(val)
            ? (val >= 0 ? 'metric-positive' : 'metric-negative')
            : '';
          const formatted = key === 'sharpe' ? decimal(val) : pct(key === 'max_drawdown' && isNumber(val) ? Math.abs(val) : val);
          return `<div class="detail-metric-card ${unusable ? 'is-voided' : ''}"><p class="detail-metric-label">${label}${unusable && key === 'annual_return' ? '<span class="detail-metric-void-tag">作废数值</span>' : ''}</p><p class="detail-metric-value ${tone} ${unusable && isReturnKey ? 'is-primary-void' : ''}">${formatted}</p></div>`;
        }).join('')}
      </div>
      <section>
        <div class="section-heading">
          <h3>同周期净值</h3>
          <p>${esc(comparison.start_date || comparison.start || data.start_date || data.selected?.start || '')}${comparison.end_date || comparison.end || data.end_date || data.selected?.end ? ` — ${esc(comparison.end_date || comparison.end || data.end_date || data.selected?.end)}` : ''}</p>
        </div>
        <div class="chart-panel">
          <div class="chart-title">账户路径<span>相对起账资金 · 同期日历 · 悬停查看逐日净值与回撤</span></div>
          ${navChart(comparison.nav || data.nav, { unusable })}
        </div>
      </section>
      <section class="detail-section">
        <h3>同周期参照</h3>
        <div class="table-container">
          <table class="comparison-table">
            <thead><tr><th scope="col">参照对象</th><th scope="col">年化收益</th><th scope="col">波动</th><th scope="col">最大回撤</th><th scope="col">Sharpe</th><th scope="col">策略年化差</th></tr></thead>
            <tbody>
              ${comparisonRows(merged).map(row => `<tr title="${esc(row.note)}"><td>${esc(row.name)}${row.gap ? `<span class="reference-gap">${esc(row.gap)}</span>` : ''}</td><td>${pct(row.metrics.annual_return)}</td><td>${pct(row.metrics.annual_volatility)}</td><td>${pct(isNumber(row.metrics.max_drawdown) ? Math.abs(row.metrics.max_drawdown) : null)}</td><td>${decimal(row.metrics.sharpe)}</td><td>${pct(row.excess)}</td></tr>`).join('')}
            </tbody>
          </table>
        </div>
        <details class="benchmark-notes">
          <summary>参考口径与缺失原因</summary>
          ${comparisonRows(merged).map(row => `<p><strong>${esc(row.name)}${row.code ? ` · ${esc(row.code)}` : ''}</strong>${esc(row.note)}</p>`).join('')}
        </details>
        <p class="comparison-note">${esc(data.comparability_note || comparison.comparability_note || '市场参考的年化差 = 策略净账户年化 − 复权价格年化；两者成本口径不同。缺少同日历证据时显示「—」。')}</p>
      </section>
      <section class="detail-section">
        <h3>结果边界</h3>
        <ul class="limitation-list">${(limitations.length ? limitations : ['历史表现属于研究证据；点名时比较与现行策略同窗的净收益和最大回撤。方向级实盘证据不自动对应当前候选。']).map(item => `<li>${esc(typeof item === 'object' ? item.message || item.reason || JSON.stringify(item) : item)}</li>`).join('')}</ul>
        <p class="history-warning">方向级实盘证据不自动对应本候选；当前候选与实盘策略的严格映射尚待核验。</p>
      </section>
      <section class="detail-section">
        <h3>来源与追溯</h3>
        <dl class="reference-list">
          <dt>来源日期</dt><dd>${esc(dateTime(data.updated_at || data.source?.updated_at || data.generated_at))}</dd>
          <dt>研究窗口</dt><dd>${esc(cohortLabel(state.cohort))}</dd>
          ${referenceRows.map(([label, value]) => `<dt>${esc(label)}</dt><dd><code>${esc(typeof value === 'object' ? JSON.stringify(value) : value)}</code></dd>`).join('')}
        </dl>
        ${!referenceRows.length ? '<p class="comparison-note">来源未提供可展开的证据引用。</p>' : ''}
      </section>
    </div>
  `;
  bindInteractiveChart();
}

async function openStrategy(id, preserveFocus = false) {
  const version = ++state.detailVersion;
  state.detailId = id;
  if (!dialog.open) dialog.showModal();
  $('#detail-content').innerHTML = `<header class="detail-header"><div class="detail-title-row"><h2 id="detail-title">策略研究证据</h2><button class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button></div></header><div class="detail-body">${loading('正在读取同周期结果、防前视审计与净值曲线…')}</div>`;
  try {
    const data = await api(`/api/strategies/${encodeURIComponent(state.laneId)}/${encodeURIComponent(id)}?cohort=${encodeURIComponent(state.cohort)}&benchmark=${encodeURIComponent(state.benchmark)}`);
    if (version !== state.detailVersion || !dialog.open) return;
    renderDetail(data);
    if (!preserveFocus) $('[data-action="close-detail"]', dialog)?.focus();
  } catch (error) {
    if (version !== state.detailVersion || !dialog.open) return;
    $('#detail-content').innerHTML = `<header class="detail-header"><div class="detail-title-row"><h2 id="detail-title">策略研究证据</h2><button class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button></div></header><div class="detail-body" id="detail-error"></div>`;
    renderError($('#detail-error'), error.message, 'retry-detail');
  }
}

function rmb(value, signed = false) {
  if (!isNumber(value)) return '—';
  const abs = Math.abs(value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (signed) return `${value > 0 ? '+' : value < 0 ? '−' : ''}¥${abs}`;
  return `${value < 0 ? '−' : ''}¥${abs}`;
}

function rmbCompact(value) {
  if (!isNumber(value)) return '—';
  return `¥${Math.round(value).toLocaleString('zh-CN')}`;
}

function liveDailyAuditBadge(item) {
  const rec = item.recommendation || item.audit?.recommendation;
  if (rec === 'FIX_OR_REPLACE') return '<span class="badge badge-danger">审计建议：修复或替换</span>';
  if (rec === 'KEEP_WITH_MONITORING') return '<span class="badge badge-warning">审计建议：保留并监控</span>';
  return `<span class="badge badge-neutral">${esc(item.audit?.badge || '待核验')}</span>`;
}

function renderLiveDaily() {
  const data = state.liveDaily || {};
  const strategies = list(data.strategies);
  const shadows = list(data.shadow_strategies);
  const sum = data.summary || {};
  const pnlTone = isNumber(sum.total_pnl) ? (sum.total_pnl > 0 ? 'tone-emerald' : sum.total_pnl < 0 ? 'tone-danger' : '') : '';

  page.innerHTML = `
    <div class="page-heading live-daily-heading">
      <div>
        <p class="eyebrow">LIVE DAILY TRADING · 每日实盘专区</p>
        <h1>每日实盘交易策略</h1>
        <p class="page-description">仅展示当前每日自动交易的 ${number(strategies.length)} 个实盘策略：左侧严格采用<strong>去前视修订重测后</strong>的历史回测收益与风险，右侧为实盘以来时间加权（TWR）收益与风险。</p>
      </div>
      <div class="live-heading-actions">
        <a href="#overview" class="button button-quiet">← 返回全部研究全景</a>
      </div>
    </div>
    ${data.status === 'unavailable' ? `<aside class="evidence-note danger">${alertIcon}<p><strong>每日信号服务暂不可读：</strong>${esc(data.error || '无法连接 http://127.0.0.1:8000')}。</p></aside>` : ''}
    <section class="summary-strip" aria-label="每日实盘汇总">
      <div class="summary-item tone-teal">
        <p class="summary-label">每日实盘策略</p>
        <div class="summary-number">${number(sum.active_count)}</div>
        <p class="summary-hint">当前每日生成信号并同步同花顺账本</p>
      </div>
      <div class="summary-item">
        <p class="summary-label">实盘投入本金</p>
        <div class="summary-number summary-number-rmb">${rmbCompact(sum.total_contributed_capital)}</div>
        <p class="summary-hint">含资金流水追加入金口径</p>
      </div>
      <div class="summary-item">
        <p class="summary-label">当前实盘总权益</p>
        <div class="summary-number summary-number-rmb">${rmb(sum.total_equity)}</div>
        <p class="summary-hint">同花顺同步最新收盘估值</p>
      </div>
      <div class="summary-item ${pnlTone}">
        <p class="summary-label">实盘累计盈亏</p>
        <div class="summary-number summary-number-rmb">${rmb(sum.total_pnl, true)}</div>
        <p class="summary-hint">资金加权占比 ${pct(sum.total_pnl_pct)}</p>
      </div>
      <div class="summary-item ${sum.fix_or_replace_count > 0 ? 'tone-danger' : ''}">
        <p class="summary-label">防前视实盘审计</p>
        <div class="summary-number">${number(sum.fix_or_replace_count)} / ${number(sum.active_count)}</div>
        <p class="summary-hint">建议修复或替换 · 其余 ${number(sum.keep_monitoring_count)} 项保留监控</p>
      </div>
    </section>

    <section aria-labelledby="live-daily-table-heading">
      <div class="section-heading">
        <h2 id="live-daily-table-heading">历史回测 vs 实盘以来（收益与风险对照） <span>BACKTEST VS LIVE</span></h2>
        <p>点击任意策略行查看实盘 TWR 逐日净值曲线、当前持仓与审计详情</p>
      </div>
      ${strategies.length ? `<div class="table-container" tabindex="0" role="region" aria-label="每日实盘策略历史与实盘对照表">
        <table class="live-daily-table">
          <thead>
            <tr class="live-group-header-row">
              <th scope="colgroup" colspan="1" class="live-th-strategy">每日交易策略</th>
              <th scope="colgroup" colspan="5" class="live-th-hist">去前视修订回测（收益 · 风险）</th>
              <th scope="colgroup" colspan="6" class="live-th-live">实盘以来（TWR 收益 · 风险）</th>
            </tr>
            <tr>
              <th scope="col">策略名称 / 方向 & 审计</th>
              <th scope="col">回测窗口</th>
              <th scope="col">回测年化</th>
              <th scope="col">回测累计</th>
              <th scope="col">回测回撤</th>
              <th scope="col">回测 Sharpe</th>
              <th scope="col">实盘起止 / 天数</th>
              <th scope="col">投入 → 权益</th>
              <th scope="col">实盘累计 (TWR)</th>
              <th scope="col">实盘年化</th>
              <th scope="col">实盘回撤</th>
              <th scope="col">实盘波动 / Sharpe</th>
            </tr>
          </thead>
          <tbody>
            ${strategies.map(item => {
              const bt = item.backtest || {};
              const lv = item.live || {};
              const btRetTone = isNumber(bt.annual_return) ? (bt.annual_return > 0 ? 'metric-positive' : bt.annual_return < 0 ? 'metric-negative' : '') : 'metric-missing';
              const lvRetTone = isNumber(lv.total_return) ? (lv.total_return > 0 ? 'metric-positive' : lv.total_return < 0 ? 'metric-negative' : '') : 'metric-missing';
              const lvAnnTone = isNumber(lv.annual_return) ? (lv.annual_return > 0 ? 'metric-positive' : lv.annual_return < 0 ? 'metric-negative' : '') : 'metric-missing';
              const flowTotal = list(lv.capital_flows).reduce((acc, f) => acc + (Number(f.amount) || 0), 0);
              return `<tr class="strategy-row live-daily-row" data-open-live-strategy="${esc(item.strategy_id)}">
                <td class="strategy-cell">
                  <div class="strategy-cell-top">
                    <span class="badge badge-teal">${esc(item.lane_name)}</span>
                    <button type="button" class="strategy-name" data-live-strategy="${esc(item.strategy_id)}" title="${esc(item.name)}">${esc(item.name)}</button>
                  </div>
                  <div class="strategy-code-line">
                    <span class="strategy-code">${esc(item.strategy_id)}</span>
                    <span class="ownership-label">信号 ${esc(item.latest_signal?.as_of_date || '—')} · 成交 ${number(lv.ledger_trade_count)} 笔</span>
                  </div>
                  <div class="strategy-audit-line">${liveDailyAuditBadge(item)}</div>
                </td>
                <td class="comparison-context-cell live-col-hist-start">
                  <span class="comparison-window">${formatWindowLines(bt.window ? [bt.window] : [])}</span>
                  <span class="comparison-capital">${bt.sessions ? `${number(bt.sessions)} 交易日` : '去前视修订口径'}</span>
                  ${bt.caveat ? `<span class="live-caveat-tag" title="${esc(bt.basis || '')}">${esc(bt.caveat)}</span>` : ''}
                </td>
                <td class="${btRetTone}">${pct(bt.annual_return)}</td>
                <td class="${btRetTone}">${pct(bt.total_return)}</td>
                <td class="${isNumber(bt.max_drawdown) ? '' : 'metric-missing'}">${pct(isNumber(bt.max_drawdown) ? Math.abs(bt.max_drawdown) : null)}</td>
                <td class="${isNumber(bt.sharpe) ? '' : 'metric-missing'}">${decimal(bt.sharpe)}</td>
                <td class="comparison-context-cell live-col-live-start">
                  <span class="comparison-window">${formatWindowLines(lv.start_date && lv.as_of_date ? [`${lv.start_date} — ${lv.as_of_date}`] : [])}</span>
                  <span class="comparison-capital">${number(lv.trading_days)} 交易日 · 持仓 ${number(lv.holding_count)} 只</span>
                  ${flowTotal > 0 ? `<span class="live-flow-tag" title="已按资金流水做时间加权 TWR 剥离">含入金 +¥${Math.round(flowTotal).toLocaleString('zh-CN')}</span>` : ''}
                </td>
                <td class="live-capital-cell">
                  <span class="live-cap-equity">${rmb(lv.total_value)}</span>
                  <span class="live-cap-sub">本金 ${rmbCompact(lv.contributed_capital)} · 盈亏 ${rmb(lv.pnl, true)}</span>
                </td>
                <td class="${lvRetTone} live-primary-ret">${pct(lv.total_return)}</td>
                <td class="${lvAnnTone}" title="${esc(lv.annualization_note || '')}">${isNumber(lv.annual_return) ? pct(lv.annual_return) : '<span class="live-short-hint">— (<20日)</span>'}</td>
                <td class="${isNumber(lv.max_drawdown) ? '' : 'metric-missing'}">${pct(isNumber(lv.max_drawdown) ? Math.abs(lv.max_drawdown) : null)}</td>
                <td class="${isNumber(lv.annual_volatility) ? '' : 'metric-missing'}" title="${esc(lv.annualization_note || '')}">
                  ${isNumber(lv.annual_volatility) ? `${pct(lv.annual_volatility)} <span class="live-sharpe-inline">/ ${decimal(lv.sharpe)}</span>` : '—'}
                </td>
              </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>` : empty('暂无每日实盘策略', '当前未检测到启用的每日实盘交易策略。')}
      <div class="table-footnote">
        <span>实盘收益采用时间加权（TWR）算法，自动剥离存取款影响；实盘不足 20 交易日不做年化与 Sharpe 外推。</span>
        <span>点击任意行查看实盘逐日净值曲线与当前持仓明细</span>
      </div>
    </section>

    ${shadows.length ? `<details class="lane-detail-summary">
      <summary>研究影子信号（未开启实盘下单 · ${number(shadows.length)} 项）</summary>
      <div class="live-shadow-list">
        ${shadows.map(s => `<div class="live-shadow-item">
          <div>
            <strong>${esc(s.name)}</strong> <code>${esc(s.strategy_id)}</code>
            <span class="badge badge-neutral">研究影子 · 0 资金</span>
          </div>
          <p>${esc(s.audit?.reason || '仅影子运行，订单关闭，不参与实盘资金交易。')}</p>
        </div>`).join('')}
      </div>
    </details>` : ''}

    <details class="source-details">
      <summary>数据来源与口径说明</summary>
      <p>${esc(data.evidence || '')}</p>
      <p>历史回测指标严格仅取自去前视修订重测账本 <code>reports/live-repaired-ledgers-20261208/summary.json</code>（银行两股真实修订账、FIRE PreOpenV2 修订时钟、Top1 与 AER228 清洗标签+修订时钟、T43 96对开盘守卫复核一致），严禁回退至含前视偏差的旧回测。实盘净值按 NAS MySQL <code>daily_signal_portfolio_snapshot</code>（<code>source='ths_portfolio_sync'</code>）逐日收盘权益结合 <code>capital_flows</code> 资金流水计算时间加权净值（TWR）。</p>
    </details>
  `;
}

function openLiveDailyStrategy(sid) {
  const item = list(state.liveDaily?.strategies).find(s => s.strategy_id === sid);
  if (!item) return;
  state.detailId = `live:${sid}`;
  if (!dialog.open) dialog.showModal();
  const bt = item.backtest || {};
  const lv = item.live || {};
  const navPoints = list(lv.nav_series).map(pt => ({ date: pt.date, strategy: pt.nav }));
  const isFix = item.recommendation === 'FIX_OR_REPLACE';

  $('#detail-content').innerHTML = `
    <header class="detail-header">
      <div class="detail-title-row">
        <div>
          <p class="eyebrow">LIVE DAILY STRATEGY · ${esc(item.lane_name)}</p>
          <h2 id="detail-title">${esc(item.name)}</h2>
          <p class="detail-id">${esc(item.strategy_id)}</p>
        </div>
        <button class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button>
      </div>
      <div class="detail-tags">
        <span class="badge badge-emerald">每日实盘交易</span>
        ${liveDailyAuditBadge(item)}
        <span class="badge badge-neutral">最新信号 ${esc(item.latest_signal?.as_of_date || '—')}</span>
        <span class="badge badge-neutral">累计成交 ${number(lv.ledger_trade_count)} 笔</span>
      </div>
    </header>
    <div class="detail-body">
      <div class="lookahead-alert-card ${isFix ? '' : 'is-warning'}">
        <div class="lookahead-alert-head">
          <h4>${isFix ? '⚠ 实盘防前视审计：建议修复或替换' : 'ℹ 实盘防前视审计：保留并持续监控'}</h4>
          <span class="badge ${isFix ? 'badge-danger-solid' : 'badge-warning'}">${esc(item.hard_lookahead_severity || item.recommendation || '已审计')}</span>
        </div>
        <p>${esc(item.audit?.reason || '')}</p>
        ${bt.basis ? `<p class="lookahead-alert-report">回测口径：${esc(bt.basis)} · 审计报告：<code>${esc(item.audit?.report || 'reports/live-deployed-strategies-audit-20261208/README.md')}</code></p>` : ''}
      </div>

      <section class="detail-section">
        <h3>历史回测 vs 实盘以来 · 核心指标对比</h3>
        <div class="live-compare-grid">
          <div class="live-compare-card">
            <p class="live-compare-title">去前视修订回测（${esc(bt.window || '—')}）</p>
            <dl class="live-compare-dl">
              <div><dt>年化收益</dt><dd class="${isNumber(bt.annual_return) && bt.annual_return >= 0 ? 'metric-positive' : ''}">${pct(bt.annual_return)}</dd></div>
              <div><dt>累计收益</dt><dd>${pct(bt.total_return)}</dd></div>
              <div><dt>最大回撤</dt><dd>${pct(isNumber(bt.max_drawdown) ? Math.abs(bt.max_drawdown) : null)}</dd></div>
              <div><dt>Sharpe</dt><dd>${decimal(bt.sharpe)}</dd></div>
            </dl>
          </div>
          <div class="live-compare-card is-live">
            <p class="live-compare-title">实盘以来（${esc(lv.start_date || '—')} — ${esc(lv.as_of_date || '—')} · ${number(lv.trading_days)} 交易日）</p>
            <dl class="live-compare-dl">
              <div><dt>TWR 累计收益</dt><dd class="${isNumber(lv.total_return) ? (lv.total_return >= 0 ? 'metric-positive' : 'metric-negative') : ''}">${pct(lv.total_return)}</dd></div>
              <div><dt>实盘盈亏</dt><dd>${rmb(lv.pnl, true)}</dd></div>
              <div><dt>实盘最大回撤</dt><dd>${pct(isNumber(lv.max_drawdown) ? Math.abs(lv.max_drawdown) : null)}</dd></div>
              <div><dt>年化波动 / Sharpe</dt><dd>${isNumber(lv.annual_volatility) ? `${pct(lv.annual_volatility)} / ${decimal(lv.sharpe)}` : '不足20日不年化'}</dd></div>
            </dl>
          </div>
        </div>
      </section>

      <section class="detail-section">
        <div class="section-heading">
          <h3>实盘逐日净值曲线（TWR，起点 = 1.00）</h3>
          <p>${esc(lv.annualization_note || '')}</p>
        </div>
        <div class="chart-panel">
          <div class="chart-title">同花顺同步实盘路径<span>已按资金流水做时间加权剥离 · 悬停查看逐日净值与回撤</span></div>
          ${navChart(navPoints, { unusable: false })}
        </div>
      </section>

      <section class="detail-section">
        <h3>当前实盘持仓（总权益 ${rmb(lv.total_value)} · 现金 ${rmb(lv.cash)} / ${isNumber(lv.cash_weight_pct) ? `${lv.cash_weight_pct.toFixed(1)}%` : '—'}）</h3>
        ${list(lv.holdings).length ? `<div class="table-container"><table class="comparison-table">
          <thead><tr><th scope="col">代码</th><th scope="col">名称</th><th scope="col">持仓股数</th><th scope="col">成本价</th><th scope="col">当前市值</th><th scope="col">仓位占比</th></tr></thead>
          <tbody>${list(lv.holdings).map(h => `<tr><td><code>${esc(h.symbol)}</code></td><td>${esc(h.name || '—')}</td><td>${number(h.shares)}</td><td>${isNumber(h.cost_basis) ? h.cost_basis.toFixed(3) : '—'}</td><td>${rmb(h.value)}</td><td>${isNumber(h.weight_pct) ? `${h.weight_pct.toFixed(2)}%` : '—'}</td></tr>`).join('')}</tbody>
        </table></div>` : '<p class="comparison-note">当前为空仓状态（100% 现金）。</p>'}
      </section>

      ${list(lv.capital_flows).length ? `<section class="detail-section">
        <h3>实盘资金流水记录（已做 TWR 剥离）</h3>
        <ul class="limitation-list">${list(lv.capital_flows).map(fl => `<li>${esc(fl.effective_date)}：${rmb(fl.amount, true)}（流水号 <code>${esc(fl.flow_id || '—')}</code>）</li>`).join('')}</ul>
      </section>` : ''}
    </div>
  `;
  bindInteractiveChart();
  $('[data-action="close-detail"]', dialog)?.focus();
}

async function route(preferredBatch) {
  const version = ++state.routeVersion;
  clearTimeout(pollTimer);
  const isLiveDaily = location.hash === '#live-daily';
  const match = location.hash.match(/^#lane\/(.+)$/);
  let nextLane = null;
  if (!isLiveDaily && match) {
    try { nextLane = decodeURIComponent(match[1]); } catch { nextLane = null; }
  }
  if (nextLane !== state.laneId) {
    state.query = state.pendingQuery ?? '';
    state.usabilityFilter = state.pendingUsability ?? 'all';
    state.selectionFilter = 'all';
    state.filter = 'all';
    state.pendingQuery = null;
    state.pendingUsability = null;
    state.tablePage = 0;
    state.comparisonGroup = 'all';
    state.windowFilter = 'all';
    state.cohort = 'continuous';
  }
  const blindRoute = location.hash.match(/^#blind-research(?:\/lane\/([^/]+))?$/);
  state.view = blindRoute ? 'blind' : isLiveDaily ? 'live_daily' : nextLane ? 'lane' : 'overview';
  state.laneId = nextLane;
  if (dialog.open) dialog.close();
  renderNavigation();
  if (state.view === 'blind') {
    let blindLane;
    try { blindLane = blindRoute[1] && decodeURIComponent(blindRoute[1]); }
    catch { renderError(page, '研究方向地址无效'); return; }
    await showBlindResearch({ page, api, esc, pct, signedPct, decimal, navChart, bindInteractiveChart,
      loading, renderError, preferredBatch, laneId: blindLane, active: () => version === state.routeVersion });
    return;
  }
  if (state.view === 'overview') {
    page.setAttribute('aria-busy', 'false');
    renderOverview();
    schedulePoll();
    return;
  }
  if (state.view === 'live_daily') {
    page.setAttribute('aria-busy', 'true');
    page.innerHTML = loading('正在读取每日实盘策略的历史回测与同花顺实时净值…');
    try {
      const data = await api('/api/live-daily', { bypassCache: true });
      if (version !== state.routeVersion) return;
      state.liveDaily = data;
      renderLiveDaily();
      renderNavigation();
      schedulePoll();
    } catch (error) {
      if (version === state.routeVersion) renderError(page, error.message);
    } finally {
      if (version === state.routeVersion) page.setAttribute('aria-busy', 'false');
    }
    return;
  }
  page.setAttribute('aria-busy', 'true');
  page.innerHTML = loading('正在读取策略目录、防前视审计与窗口结果…');
  try {
    const data = await api(`/api/lanes/${encodeURIComponent(state.laneId)}?cohort=${encodeURIComponent(state.cohort)}&benchmark=${encodeURIComponent(state.benchmark)}`);
    if (version !== state.routeVersion) return;
    state.lane = { ...data, cohort: state.cohort };
    renderLane();
    renderNavigation();
    schedulePoll();
  } catch (error) {
    if (version === state.routeVersion) renderError(page, error.message);
  } finally {
    if (version === state.routeVersion) page.setAttribute('aria-busy', 'false');
  }
}

function schedulePoll(immediate = false) {
  clearTimeout(pollTimer);
  if (document.hidden || state.view === 'blind') return;
  if (pollInFlight) { pollAgain ||= immediate; return; }
  const busy = state.overview?.refreshing || state.lane?.loading;
  pollTimer = setTimeout(async () => {
    if (document.hidden || pollInFlight) return;
    pollInFlight = true;
    const version = state.routeVersion, cohort = state.cohort, lane = state.laneId;
    try {
      const status = await api('/api/status', { bypassCache: true });
      if (version !== state.routeVersion || document.hidden) return;
      if (status.view_revision === state.overview?.view_revision
          && status.refreshing === !!state.overview?.refreshing
          && !state.lane?.loading) {
        sourceStatus();
        return;
      }
      apiCache.clear();
      const overview = await api('/api/overview', { bypassCache: true });
      if (version !== state.routeVersion) return;
      const scroll = [window.scrollX, window.scrollY];
      const tableScroll = $('.table-container')?.scrollLeft || 0;
      const focused = document.activeElement, focusId = focused?.id;
      const selection = focused?.id === 'strategy-search' ? [focused.selectionStart, focused.selectionEnd] : null;
      const openSections = [...page.querySelectorAll('details[open]')].map(item => item.className);
      if (lane) {
        const data = await api(`/api/lanes/${encodeURIComponent(lane)}?cohort=${encodeURIComponent(cohort)}&benchmark=${encodeURIComponent(state.benchmark)}`, { bypassCache: true });
        if (version !== state.routeVersion || cohort !== state.cohort) return;
        state.overview = overview;
        state.lane = { ...data, cohort };
        renderLane();
      } else {
        state.overview = overview;
        renderOverview();
      }
      sourceStatus();
      for (const name of openSections) {
        const section = [...page.querySelectorAll('details')].find(item => item.className === name);
        if (section) section.open = true;
      }
      if (focusId) {
        const input = document.getElementById(focusId);
        input?.focus({ preventScroll: true });
        if (selection && input) input.setSelectionRange(...selection);
      }
      const table = $('.table-container');
      if (table) table.scrollLeft = tableScroll;
      window.scrollTo(...scroll);
      renderNavigation();
      if (dialog.open && state.detailId) {
        const detailScroll = dialog.scrollTop;
        const details = [...dialog.querySelectorAll('details[open]')].map(item => item.className);
        await openStrategy(state.detailId, true);
        for (const name of details) {
          const section = [...dialog.querySelectorAll('details')].find(item => item.className === name);
          if (section) section.open = true;
        }
        dialog.scrollTop = detailScroll;
      }
      await loadCommits();
    } catch {
      $('#source-status').className = 'source-status error';
      $('#source-status').textContent = '自动更新失败 · 可手动刷新';
    } finally {
      pollInFlight = false;
      const nextImmediate = pollAgain;
      pollAgain = false;
      schedulePoll(nextImmediate);
    }
  }, immediate ? 0 : busy ? 5000 : 30000);
}

async function boot() {
  page.setAttribute('aria-busy', 'true');
  try {
    state.overview = await api('/api/overview', { bypassCache: true });
    sourceStatus();
    await route();
    return true;
  } catch (error) {
    $('#source-status').className = 'source-status error';
    $('#source-status').textContent = '数据源连接失败';
    renderError(page, error.message);
    page.setAttribute('aria-busy', 'false');
    schedulePoll();
    return false;
  }
}

async function loadCommits() {
  let nextCommits;
  try { nextCommits = await api('/api/commits', { bypassCache: true }); }
  catch (error) { nextCommits = { error: error.message }; }
  const firstSha = Array.isArray(nextCommits?.commits) ? nextCommits.commits[0]?.sha : null;
  if (state.commits && firstSha && firstSha === state.commitsHeadSha) return;
  state.commits = nextCommits;
  state.commitsHeadSha = firstSha;
  const target = $('#commits-content');
  if (target) target.innerHTML = commitsHTML();
}

async function refresh() {
  const button = $('#refresh-button');
  if (button.disabled) return;
  button.disabled = true;
  $('span', button).textContent = '正在刷新';
  apiCache.clear();
  try {
    if (state.view === 'blind') {
      await route($('#blind-batch')?.value);
      return;
    }
    await api('/api/refresh', { method: 'POST', bypassCache: true });
    const loaded = await boot();
    await loadCommits();
    notify(loaded ? (state.overview?.refreshing ? '已请求刷新，证据读取完成后将自动更新' : '研究数据已重新读取') : '数据重新读取失败，请查看来源错误');
  } catch (error) {
    notify(`刷新未完成：${error.message}`);
  } finally {
    button.disabled = false;
    $('span', button).textContent = '刷新数据';
  }
}

async function changeCohort(value, detail = false) {
  const selectedId = state.detailId, version = ++state.routeVersion;
  state.cohort = value;
  state.tablePage = 0;
  state.comparisonGroup = 'all';
  state.windowFilter = 'all';
  clearTimeout(pollTimer);
  if (state.lane) {
    renderLane();
    $('#strategy-table').innerHTML = loading('正在读取所选窗口的真实结果…');
  }
  if (detail && selectedId) openStrategy(selectedId, true);
  try {
    const data = await api(`/api/lanes/${encodeURIComponent(state.laneId)}?cohort=${encodeURIComponent(value)}&benchmark=${encodeURIComponent(state.benchmark)}`);
    if (version !== state.routeVersion) return;
    state.lane = { ...data, cohort: value };
    renderLane();
    schedulePoll();
  } catch (error) {
    if (version === state.routeVersion) renderError($('#strategy-table'), error.message);
  }
}

/* Event Delegation */
document.addEventListener('click', event => {
  const fontBtn = event.target.closest('button[data-font-scale]');
  if (fontBtn) { applyFontScale(fontBtn.dataset.fontScale); return; }

  const jumpBtn = event.target.closest('button[data-jump-lane]');
  if (jumpBtn) {
    state.pendingQuery = jumpBtn.dataset.jumpQuery || '';
    state.pendingUsability = jumpBtn.dataset.jumpUsability || 'all';
    location.hash = `#lane/${encodeURIComponent(jumpBtn.dataset.jumpLane)}`;
    return;
  }

  const sortModeBtn = event.target.closest('button[data-sort-mode]');
  if (sortModeBtn) {
    state.sortMode = sortModeBtn.dataset.sortMode;
    state.tablePage = 0;
    renderLane();
    return;
  }

  const pillBtn = event.target.closest('button[data-filter-pill], button[data-selection-pill]');
  if (pillBtn && !pillBtn.disabled) {
    if (pillBtn.hasAttribute('data-selection-pill')) state.selectionFilter = pillBtn.dataset.selectionPill;
    else state.usabilityFilter = pillBtn.dataset.filterPill;
    state.tablePage = 0;
    renderTable();
    return;
  }

  const button = event.target.closest('button');
  if (button) {
    if (button.dataset.liveStrategy) { openLiveDailyStrategy(button.dataset.liveStrategy); return; }
    if (button.dataset.strategy) { openStrategy(button.dataset.strategy); return; }
    if (button.dataset.sort) {
      const sort = button.dataset.sort;
      state.direction = state.sort === sort ? -state.direction : sort === 'name' ? 1 : -1;
      state.sort = sort;
      state.tablePage = 0;
      renderTable();
      $(`[data-sort="${sort}"]`)?.focus();
      return;
    }
    if (button.dataset.scope) { changeScope(button.dataset.scope); return; }
    const action = button.dataset.action, detail = button.dataset.detail === 'true';
    if (action === 'previous-page') { state.tablePage = Math.max(0, state.tablePage - 1); renderTable(); $('.table-container', page)?.focus({ preventScroll: true }); return; }
    if (action === 'next-page') { state.tablePage += 1; renderTable(); $('.table-container', page)?.focus({ preventScroll: true }); return; }
    if (action === 'close-detail') { dialog.close(); return; }
    if (action === 'reload') { boot(); return; }
    if (action === 'retry-detail') { openStrategy(state.detailId); return; }
    if (action === 'cohort-continuous') { changeCohort('continuous', detail); return; }
    if (action === 'cohort-custom') { const periods = periodValues(detail ? state.detail : state.lane).filter(value => cohortKind(value) === 'custom'); if (periods.length) changeCohort(periods[0], detail); return; }
    if (action === 'cohort-annual') { const periods = periodValues(detail ? state.detail : state.lane).filter(value => cohortKind(value) === 'annual'); if (periods.length) changeCohort(periods[0], detail); return; }
    return;
  }

  // Click anywhere on a live-daily row or strategy row to open detail drawer
  const liveRowEl = event.target.closest('tr[data-open-live-strategy]');
  if (liveRowEl && !window.getSelection()?.toString()) {
    openLiveDailyStrategy(liveRowEl.dataset.openLiveStrategy);
    return;
  }
  const rowEl = event.target.closest('tr[data-open-strategy]');
  if (rowEl && !window.getSelection()?.toString()) {
    openStrategy(rowEl.dataset.openStrategy);
  }
});

let searchDebounceTimer;
document.addEventListener('input', event => {
  if (event.target.id === 'strategy-search') {
    state.query = event.target.value;
    state.tablePage = 0;
    clearTimeout(searchDebounceTimer);
    // Immediate render on empty or fast programmatic input; light debounce for continuous typing
    if (!state.query || state.query.length >= 6) {
      renderTable();
    } else {
      searchDebounceTimer = setTimeout(renderTable, 70);
    }
  }
});

document.addEventListener('change', event => {
  if (event.target.id === 'comparison-group') { state.comparisonGroup = event.target.value; state.tablePage = 0; renderTable(); }
  if (event.target.id === 'window-filter') { state.windowFilter = event.target.value; state.tablePage = 0; renderTable(); }
  if (event.target.id === 'strategy-filter') { state.filter = event.target.value; state.tablePage = 0; renderTable(); }
  if (event.target.dataset.control === 'cohort') changeCohort(event.target.value, event.target.dataset.detail === 'true');
  if (event.target.id === 'benchmark-select') { state.benchmark = event.target.value; changeCohort(state.cohort); }
});

dialog.addEventListener('click', event => {
  if (event.target === dialog) {
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) {
      dialog.close();
    }
  }
});

dialog.addEventListener('close', () => {
  state.detailVersion += 1;
  state.detailId = null;
  activeChartState = null;
});

$('#refresh-button').addEventListener('click', refresh);
document.addEventListener('visibilitychange', () => schedulePoll(true));
window.addEventListener('hashchange', () => { if (state.overview) route(); });

boot();
loadCommits();

