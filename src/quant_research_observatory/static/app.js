const $ = (selector, scope = document) => scope.querySelector(selector);
const page = $('#page-content');
const dialog = $('#strategy-dialog');
const state = { scope: new URLSearchParams(location.search).get('scope') || 'quant_research', overview: null, lane: null, laneId: null, cohort: 'continuous', benchmark: 'csi300', tablePage: 0, comparisonGroup: 'all', query: '', filter: 'all', sort: 'annual_return', direction: -1, commits: null, routeVersion: 0, detailVersion: 0, detailId: null, refreshed: false };
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
const isNumber = value => typeof value === 'number' && Number.isFinite(value);
const number = value => isNumber(value) ? value.toLocaleString('zh-CN') : '—';
const pct = value => isNumber(value) ? `${(value * 100).toFixed(2)}%` : '—';
const decimal = value => isNumber(value) ? value.toFixed(2) : '—';
const list = value => Array.isArray(value) ? value : [];
const date = value => { if (!value) return '日期未提供'; const parsed = new Date(value); return Number.isNaN(parsed.valueOf()) ? String(value) : new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(parsed).replaceAll('/', '.'); };
const dateTime = value => { if (!value) return '更新时间未提供'; const parsed = new Date(value); return Number.isNaN(parsed.valueOf()) ? String(value) : new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).format(parsed); };
const infoIcon = '<svg width="14" height="14" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.3" aria-hidden="true"><circle cx="10" cy="10" r="7.5"/><path d="M10 9v5m0-8v1"/></svg>';
const closeIcon = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6"/></svg>';
const searchIcon = '<svg width="13" height="13" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5"/><path d="m13 13 4 4"/></svg>';
const loading = text => `<div class="loading-state" role="status"><span class="loader" aria-hidden="true"></span><p>${esc(text)}</p></div>`;
const empty = (title, text) => `<div class="empty-state"><h3>${esc(title)}</h3><p>${esc(text)}</p></div>`;
const field = (object, ...keys) => { for (const key of keys) if (object?.[key] !== undefined && object[key] !== null) return object[key]; return null; };
const laneId = lane => String(field(lane, 'id', 'lane', 'key') ?? '');
const laneName = lane => field(lane, 'name', 'label', 'title') || laneId(lane);
const strategyId = row => String(field(row, 'id', 'candidate_id', 'cid', 'item_id') ?? '');
const strategyName = row => field(row, 'name', 'display_name', 'item_id') || strategyId(row);
const statsOf = item => item?.stats || item?.counts || {};
const stat = (item, name) => { const aliases = { strategies: ['strategies', 'independent_strategies', 'strategy_count', 'total'], with_results: ['with_results', 'strategies_with_results', 'result_count', 'completed'], full_periods: ['full_periods', 'full_coverage', 'complete_cycles', 'full_cycle_count'], qualified: ['qualified', 'qualified_count'] }; return field(statsOf(item), ...(aliases[name] || [name])); };
const overviewLanes = () => list(state.overview?.lanes);
const currentLane = () => state.lane?.lane?.id === state.laneId ? state.lane.lane : overviewLanes().find(item => laneId(item) === state.laneId) || {};
const cohortKind = value => value === 'continuous' ? 'continuous' : /^cash_start_\d{4}$/.test(String(value)) ? 'annual' : 'custom';
const cohortLabel = value => {
  if (value === 'continuous') return '连续窗口';
  if (cohortKind(value) === 'annual') return `${String(value).slice(-4)} 年度`;
  const custom = String(value).match(/^custom_(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})$/);
  return custom ? `${custom[1]} — ${custom[2]}` : value === 'unknown' ? '日期未确认窗口' : String(value);
};
const benchmarkNames = { treasury: '国债参考', csi300: '沪深300', nasdaq100: '纳斯达克100' };
let pollTimer, pollInFlight = false, pollAgain = false;

const scopeNames = { quant_research: '本工程研究', historical_reference: '历史参考', unverified: '归属待核' };
if (!scopeNames[state.scope]) state.scope = 'quant_research';
function scopeControls() {
  const counts = state.overview?.scope_counts || {};
  return `<section class="research-scope" aria-label="研究归属"><div class="segmented" role="group" aria-label="研究归属筛选">${Object.entries(scopeNames).map(([value, label]) => `<button type="button" data-scope="${value}" aria-pressed="${state.scope === value}">${label} <span>${number(counts[value])}</span></button>`).join('')}</div><p>${state.scope === 'quant_research' ? '全局范围：有本工程正式研究登记证据的候选，含历史研究和已迁入旧策略。' : state.scope === 'historical_reference' ? '仅供查阅的历史定义，不计入本工程策略数、排名或研究待办。' : '归属证据不足，单列待核；不推断为本工程研究。'}</p></section>`;
}
async function changeScope(value) {
  if (!scopeNames[value] || value === state.scope) return;
  const version = ++state.routeVersion;
  state.scope = value; state.lane = null; state.query = ''; state.filter = 'all'; state.tablePage = 0; state.comparisonGroup = 'all'; state.cohort = 'continuous';
  clearTimeout(pollTimer); if (dialog.open) dialog.close();
  const url = new URL(location.href); url.searchParams.set('scope', value); history.replaceState(null, '', url);
  page.innerHTML = loading('正在切换研究归属…');
  try { const overview = await api('/api/overview'); if (version !== state.routeVersion) return; state.overview = overview; sourceStatus(); await route(); }
  catch (error) { if (version === state.routeVersion) renderError(page, error.message); }
}
async function api(path, options = {}) {
  if (/^\/api\/(overview|lanes\/|strategies\/)/.test(path)) path += `${path.includes('?') ? '&' : '?'}scope=${encodeURIComponent(state.scope)}`;
  const response = await fetch(path, { headers: { Accept: 'application/json' }, ...options });
  if (!response.ok) { let message = ''; try { const body = await response.json(); message = typeof body.detail === 'string' ? body.detail : body.error || ''; } catch { /* HTTP status remains useful. */ } throw new Error(message || `数据请求未完成（HTTP ${response.status}）`); }
  return response.json();
}
function notify(message) { const node = $('#notice'); node.textContent = message; node.hidden = false; clearTimeout(notify.timer); notify.timer = setTimeout(() => { node.hidden = true; }, 5000); }
function renderError(target, message, retry = 'reload') { target.innerHTML = `<div class="error-state" role="alert"><p class="eyebrow">SOURCE UNAVAILABLE</p><h3>暂时无法读取研究数据</h3><p>${esc(message)}</p><button class="button" type="button" data-action="${retry}">重新读取</button></div>`; }
function sourceStatus() {
  const data = state.overview || {}, source = data.source || {}, node = $('#source-status');
  const stale = data.stale || source.stale, error = data.error || source.error;
  node.className = `source-status ${error ? 'error' : stale ? 'warning' : 'ready'}`;
  node.textContent = error ? '数据源存在异常' : data.refreshing ? '正在更新研究证据' : stale ? '来源快照 · 待更新' : `数据更新于 ${dateTime(data.generated_at || source.updated_at)}`;
  node.title = typeof error === 'string' ? error : (source.label || source.name || '研究数据快照');
}
function renderNavigation() {
  $('#navigation').innerHTML = `<a href="#overview" class="nav-link ${!state.laneId ? 'active' : ''}" ${!state.laneId ? 'aria-current="page"' : ''}><span class="nav-icon" aria-hidden="true">◫</span><span>研究总览</span></a><div class="nav-divider"></div><p class="nav-section-label">RESEARCH LANES</p>${overviewLanes().map((lane, index) => `<a href="#lane/${encodeURIComponent(laneId(lane))}" class="nav-link ${laneId(lane) === state.laneId ? 'active' : ''}" ${laneId(lane) === state.laneId ? 'aria-current="page"' : ''}><span class="nav-icon" aria-hidden="true">${['◈', '⌁', '↗', '⊞', '⌘'][index % 5]}</span><span>${esc(laneName(lane))}</span><span class="nav-number">${String(index + 1).padStart(2, '0')}</span></a>`).join('')}`;
  $('#breadcrumb-current').textContent = state.laneId ? laneName(currentLane()) : '总览';
}
function summaryItem(label, value, hint, text = false) { return `<div class="summary-item"><p class="summary-label">${esc(label)}</p><div class="summary-number ${text ? 'text-number' : ''}">${text ? esc(value ?? '—') : number(value)}</div><p class="summary-hint">${esc(hint)}</p></div>`; }
function summaryStrip(item) { return `<section class="summary-strip" aria-label="研究统计">${summaryItem('去重策略', stat(item, 'strategies'), '按经济定义去重 · 非机制数')}${summaryItem('已有结果', stat(item, 'with_results'), '至少一个真实研究窗口')}${summaryItem('完整周期覆盖', stat(item, 'full_periods'), '以研究合同规定窗口为准')}${summaryItem('原合同资格', stat(item, 'qualified'), '原科学合同的评价结果')}</section>`; }
function qualification(item) { const count = stat(item, 'qualified'); if (isNumber(count)) return `<span class="badge ${count > 0 ? 'badge-teal' : 'badge-neutral'}">${count} 项通过</span>`; if (item?.qualified === true || item?.qualification_status === 'qualified') return '<span class="badge badge-teal">原合同通过</span>'; if (item?.qualified === false || item?.qualification_status === 'not_qualified') return '<span class="badge badge-neutral">原合同未通过</span>'; return '<span class="badge badge-neutral">待核验</span>'; }
const liveStatuses = { live_evidence: '启用 · 有实盘账本证据', configured: '已启用 · 成交未证实', shadow: '研究影子信号', research_shadow: '研究影子信号', historical_live: '历史实盘 · 当前停用', disabled: '未启用', unknown: '实盘状态未知', unavailable: '实盘证据不可读', partial: '实盘证据不完整', available: '信号与实盘证据可读' };
const modeLabels = { production_signal: '正式信号', live_signal: '正式信号', research_shadow_signal: '研究影子信号', research_shadow: '研究影子信号', shadow: '影子信号', live: '实盘', paper: '模拟运行', unknown: '模式未确认' };
function liveLabel(item) { const live = item?.live; const confirmed = live?.status === 'live_evidence' && (live?.confirmed_trade_history === true || !!live?.evidence); return { label: live?.label || liveStatuses[live?.status] || '未确认实盘', confirmed }; }
function liveBadge(item) { const live = liveLabel(item); return `<span class="badge ${live.confirmed ? 'badge-teal' : 'badge-neutral'}">${esc(live.label)}</span>`; }
function evidenceNote() { return `<aside class="evidence-note">${infoIcon}<p><strong>研究 Base</strong> 是冻结的同周期对照；<strong>股债参考</strong> 是市场表现参照；<strong>实盘</strong> 需独立运行证据。窗口日期、资金与费用口径不同的结果不宜直接排名；点名使用同实盘连续账户的累计净收益和最大回撤。</p></aside>`; }
function liveEvidence(data) {
  const live = data?.live || {}, strategies = list(live.strategies);
  const evidence = typeof live.evidence === 'string' ? live.evidence : live.evidence ? JSON.stringify(live.evidence) : '';
  return `<details class="live-evidence"><summary><span>实盘证据 <span class="live-summary-label">${esc(live.label || liveStatuses[live.status] || '未确认实盘')}</span></span><span aria-hidden="true">↗</span></summary><p>${esc(live.note || '正式实盘、影子运行、配置启用与实际成交需要分别核验；配置中的研究策略不自动认定为实盘。')}</p>${evidence ? `<p class="live-evidence-source">运行系统：现有每日信号服务，独立于研究归属筛选。${esc(evidence)}</p>` : '<p class="live-evidence-source">当前来源未提供独立实盘证据。</p>'}${strategies.length ? `<div class="table-container"><table><thead><tr><th>策略</th><th>运行模式</th><th>状态</th><th>账户资产（元）</th><th>最近信号</th><th>最近执行</th></tr></thead><tbody>${strategies.map(item => `<tr><td>${esc(item.name || item.strategy_id)}</td><td>${esc(modeLabels[item.mode] || '模式未确认')}</td><td>${esc(item.label || liveStatuses[item.status] || '状态未确认')}</td><td title="${esc(item.portfolio_date || '')}">${number(item.equity)}</td><td>${item.last_signal_date ? esc(date(item.last_signal_date)) : '—'}</td><td>${item.last_execution_date ? esc(date(item.last_execution_date)) : '—'}</td></tr>`).join('')}</tbody></table></div>` : ''}</details>`;
}
function benchmarkControl() { return `<label class="select-wrap benchmark-control"><span>市场参考</span><select id="benchmark-select">${Object.entries(benchmarkNames).map(([key, label]) => `<option value="${key}" ${key === state.benchmark ? 'selected' : ''}>${label}</option>`).join('')}</select></label>`; }
function sourceDetails(data) {
  const source = data?.source || state.overview?.source || {};
  const rows = [['数据来源', typeof source === 'string' ? source : field(source, 'label', 'name', 'kind')], ['来源更新', field(source, 'updated_at', 'observed_at')], ['读取时间', data?.generated_at || state.overview?.generated_at], ['来源版本', data?.source_revision || state.overview?.source_revision], ['来源说明', source.note || source.description]];
  return `<details class="source-details"><summary>数据来源与统计口径</summary>${rows.filter(([, value]) => value).map(([label, value]) => `<p>${label}：<code>${esc(value)}</code></p>`).join('')}<p>默认范围为有本工程任务流程与冻结比较登记证据的策略；旧ID绑定或导入报告本身不构成迁入。历史参考与归属待核单列，不计默认总数。策略按经济定义去重；比较、交付、任务与旧库 run 登记使用不同计数单位，不相加。</p><p>不同 lane 的资金、窗口与研究合同可能不同；本页不生成跨 lane 收益排名。统计缺失显示「—」，不填零。</p>${state.scope === 'historical_reference' ? `<p>旧库运行登记（run，非策略数）：${overviewLanes().map(lane => `${esc(laneName(lane))} ${number(lane.legacy?.registered_runs)}`).join('；')}。未映射为定义的记录不计入任何策略总数。</p>` : ''}</details>`;
}
const taskStatuses = { completed: '已完成', retired: '已退役', active: '进行中', running: '进行中', pending: '待处理', paused: '已暂停', blocked: '受阻', failed: '失败', closed: '已结案', cancelled: '已取消', unknown: '状态未确认' };
function taskBadge(task) { const status = task?.status; return `<span class="badge ${status === 'completed' || status === 'closed' ? 'badge-teal' : status === 'blocked' || status === 'failed' ? 'badge-warning' : 'badge-neutral'}">${esc(taskStatuses[status] || status || '状态未确认')}</span>`; }
function recentTasksHTML(lanes) {
  if (!lanes.length) return '<p class="text-empty">来源暂未提供最近研究任务。</p>';
  return `<ol class="recent-task-list">${lanes.map(lane => { const task = lane.latest_task; return `<li><div class="recent-task-heading"><a href="#lane/${encodeURIComponent(laneId(lane))}">${esc(laneName(lane))}<span aria-hidden="true"> ↗</span></a>${taskBadge(task)}</div>${task ? `<p class="recent-task-goal" title="${esc(task.goal || '')}">${esc(task.goal || '来源未提供任务目标。')}</p><div class="recent-task-meta"><span>${number(task.comparison_count)} 条比较记录</span><span>${number(task.delivery_count)} 条交付记录</span><time>启动 ${esc(dateTime(task.started_at))}</time></div><p class="recent-task-id">${esc(task.run_id || '任务 ID 未提供')}</p>` : '<p class="text-empty">该方向尚未提供最近任务记录。</p>'}</li>`; }).join('')}</ol><p class="task-count-note">比较与交付按记录计数，均不等于已完成策略数。</p>`;
}
function latestTaskPanel(lane) {
  const task = lane.latest_task, stats = statsOf(lane);
  if (!task) return `<section class="latest-task"><div class="section-heading"><h2>最近一轮 <span>LATEST RESEARCH RUN</span></h2></div><p class="text-empty">来源尚未提供该方向的最近研究任务。</p></section>`;
  const exceptions = [['missing_period_cells', '未覆盖或未复盘窗口'], ['failed_comparisons', '失败比较'], ['blocked_comparisons', '受阻比较'], ['source_blocked_comparisons', '来源受阻比较']];
  return `<section class="latest-task" aria-labelledby="latest-task-heading"><div class="section-heading"><h2 id="latest-task-heading">最近一轮 <span>LATEST RESEARCH RUN</span></h2><div class="latest-task-state">${taskBadge(task)}<time>启动 ${esc(dateTime(task.started_at))}</time></div></div><div class="latest-task-body"><div><p class="latest-task-goal">${esc(task.goal || '来源未提供任务目标。')}</p><p class="latest-task-id">${esc(task.run_id || '任务 ID 未提供')}</p></div><dl class="latest-task-counts"><div><dt>比较记录</dt><dd>${number(task.comparison_count)}</dd></div><div><dt>交付记录</dt><dd>${number(task.delivery_count)}</dd></div></dl></div><div class="latest-task-footer"><p>记录数量不等于完成策略数；下列为所选范围的历史覆盖与异常记录，不是当前研究待办。</p><div class="task-exception-counts">${exceptions.map(([key, label]) => `<span>${label} <strong>${number(stats[key])}</strong></span>`).join('')}</div></div></section>`;
}
function activityTitle(item) { const value = field(item, 'title', 'message', 'name', 'task_id', 'event', 'kind') || '研究记录'; return ({ revise: '修订研究记录', update: '更新研究状态', create: '建立研究记录', register: '登记研究候选', complete: '完成研究记录', deliver: '交付研究证据' })[value] || value; }
function activityHTML(items, limit = 6) {
  if (!list(items).length) return '<p class="text-empty">来源暂未提供研究活动记录。</p>';
  return `<ol class="activity-list">${items.slice(0, limit).map(item => `<li class="activity-item"><span class="activity-dot" aria-hidden="true"></span><div><h3>${esc(activityTitle(item))}</h3>${item.description || item.detail ? `<p>${esc(item.description || item.detail)}</p>` : ''}<div class="activity-meta">${item.lane ? `<span>${esc(laneName(overviewLanes().find(lane => laneId(lane) === item.lane) || { id: item.lane }))}</span>` : ''}<time>${esc(dateTime(field(item, 'timestamp', 'at', 'updated_at', 'created_at', 'date')))}</time>${item.status ? `<span>${esc(item.status)}</span>` : ''}</div></div></li>`).join('')}</ol>`;
}
function commitsHTML() {
  if (state.commits === null) return '<p class="text-empty">正在读取版本记录…</p>';
  if (state.commits?.error) return `<p class="text-empty">版本记录暂不可用：${esc(state.commits.error)}</p>`;
  const commits = Array.isArray(state.commits) ? state.commits : list(state.commits?.commits || state.commits?.items);
  if (!commits.length) return '<p class="text-empty">没有可读取的 Git 提交记录。</p>';
  return `<ol class="commit-list">${commits.slice(0, 5).map(commit => `<li><span class="commit-sha">${esc(String(field(commit, 'sha', 'hash', 'commit') || '—').slice(0, 7))}</span><div><p class="commit-message">${esc(field(commit, 'subject', 'message', 'title') || '无提交说明')}</p><p class="commit-date">${esc(dateTime(field(commit, 'timestamp', 'date', 'committed_at')))}${commit.author ? ` · ${esc(typeof commit.author === 'object' ? commit.author.name : commit.author)}` : ''}</p></div></li>`).join('')}</ol>`;
}
function renderOverview() {
  const data = state.overview, lanes = overviewLanes();
  page.innerHTML = `${scopeControls()}<div class="page-heading"><div><p class="eyebrow">RESEARCH OVERVIEW</p><h1>研究全景</h1><p class="page-description">从研究假设到结果证据，持续观察每一条策略路径。</p></div><div class="edition"><strong>${esc(date(data.generated_at))}</strong><span>研究快照 · ${lanes.length} 个方向</span></div></div>${data.error || data.stale || data.refreshing ? `<aside class="evidence-note warning">${infoIcon}<p>${esc(data.error || (data.refreshing ? '正在从真实来源构建研究快照；已读取部分可浏览，其余数据将自动更新。' : '当前展示来源快照，部分信息可能尚未更新。'))}</p></aside>` : ''}${summaryStrip(data)}<section aria-labelledby="lane-heading"><div class="section-heading"><h2 id="lane-heading">研究方向 <span>THE RESEARCH LANDSCAPE</span></h2><p>独立统计 · 同周期比较</p></div>${lanes.length ? `<div class="lane-ledger"><div class="lane-ledger-head" aria-hidden="true"><span>策略方向</span><span>去重策略</span><span>已有结果</span><span>完整周期</span><span>原合同资格</span><span>真实实盘</span><span></span></div>${lanes.map((lane, index) => `<a class="lane-ledger-row" href="#lane/${encodeURIComponent(laneId(lane))}" aria-label="查看${esc(laneName(lane))}研究"><div class="lane-title"><span class="lane-index">${String(index + 1).padStart(2, '0')}</span><div><h3>${esc(laneName(lane))}</h3><p>${esc(field(lane, 'subtitle', 'english_name') || laneId(lane))}</p></div></div><span class="ledger-number" aria-label="去重策略 ${number(stat(lane, 'strategies'))}">${number(stat(lane, 'strategies'))}</span><span class="ledger-number" aria-label="已有结果 ${number(stat(lane, 'with_results'))}">${number(stat(lane, 'with_results'))}</span><span class="ledger-number">${number(stat(lane, 'full_periods'))}</span><span>${qualification(lane)}</span><span>${liveBadge(lane)}</span><span class="ledger-arrow" aria-hidden="true">↗</span></a>`).join('')}</div>` : empty('尚无研究目录', '当前数据源未返回可展示的研究方向。')}</section>${evidenceNote()}${liveEvidence(data)}<div class="lower-grid"><section><div class="section-heading"><h2>最近研究活动 <span>RESEARCH LOG</span></h2><p>各方向最近登记任务</p></div>${recentTasksHTML(lanes)}<details class="event-details"><summary>查看原始研究事件</summary>${activityHTML(data.activity, 12)}</details></section><section><div class="section-heading"><h2>版本动态 <span>CHANGELOG</span></h2><p>Git · 最新提交</p></div><div id="commits-content">${commitsHTML()}</div></section></div>${sourceDetails(data)}`;
}
function periodValues(data) {
  const values = new Set();
  const collect = items => list(items).forEach(item => { const value = typeof item === 'string' || typeof item === 'number' ? String(item) : String(field(item, 'cohort', 'id', 'period', 'year') || ''); if (value && value !== 'continuous') values.add(value); });
  collect(data?.periods); collect(data?.cohorts); collect(data?.strategy?.periods);
  list(data?.strategies).forEach(row => { collect(row.periods); collect(row.comparisons); });
  collect(data?.comparisons);
  return [...values].sort((a, b) => b.localeCompare(a));
}
function periodWindows(data, cohort) {
  const records = [...list(data?.periods), ...list(data?.strategy?.periods), ...list(data?.comparisons), ...list(data?.strategies).flatMap(row => list(row.periods))];
  const windows = records.filter(item => typeof item === 'object' && String(field(item, 'cohort', 'id', 'period', 'year')) === cohort).flatMap(item => list(item.windows).length ? item.windows : item.start && item.end ? [[item.start, item.end]] : []);
  const custom = String(cohort).match(/^custom_(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})$/);
  if (custom) windows.push([custom[1], custom[2]]);
  return [...new Set(windows.map(window => Array.isArray(window) ? window.filter(Boolean).join(' — ') : window.start && window.end ? `${window.start} — ${window.end}` : '').filter(Boolean))].sort();
}
function periodControls(data, detail = false) {
  const periods = periodValues(data), kind = cohortKind(state.cohort);
  const annual = periods.filter(value => cohortKind(value) === 'annual'), custom = periods.filter(value => cohortKind(value) === 'custom');
  const choices = kind === 'annual' ? annual : kind === 'custom' ? custom : [];
  const windows = periodWindows(data, state.cohort);
  return `<div class="toolbar-group period-controls"><div class="segmented" role="group" aria-label="${detail ? '详情' : '策略表'}研究窗口"><button type="button" data-action="cohort-continuous" data-detail="${detail}" aria-pressed="${kind === 'continuous'}">连续窗口</button><button type="button" data-action="cohort-annual" data-detail="${detail}" aria-pressed="${kind === 'annual'}" ${!annual.length ? 'disabled title="来源未提供年度窗口"' : ''}>年度窗口</button>${custom.length ? `<button type="button" data-action="cohort-custom" data-detail="${detail}" aria-pressed="${kind === 'custom'}">其他窗口</button>` : ''}</div>${choices.length ? `<label class="select-wrap"><span class="sr-only">选择${kind === 'annual' ? '年度' : '日期窗口'}</span><select data-control="cohort" data-detail="${detail}" class="${kind === 'custom' ? 'custom-period-select' : ''}">${choices.map(value => `<option value="${esc(value)}" ${value === state.cohort ? 'selected' : ''}>${esc(cohortLabel(value))}</option>`).join('')}</select></label>` : ''}${windows.length ? `<span class="period-dates" title="${esc(windows.join('；'))}">${windows.length === 1 ? esc(windows[0]) : `${windows.length} 个实际日期区间 · 详见各比较组`}</span>` : ''}</div>`;
}
function comparisonFor(row) { const comparisons = list(row.comparisons); const match = comparisons.find(item => String(field(item, 'cohort', 'period', 'year')) === state.cohort); if (match) return match; const period = list(row.periods).find(item => typeof item === 'object' && String(field(item, 'cohort', 'id', 'period', 'year')) === state.cohort); if (period?.metrics) return period; if (row.metrics && (row.cohort === state.cohort || (!row.cohort && (state.lane?.cohort === state.cohort || state.cohort === 'continuous')))) return row; return null; }
function metricsFor(row) { return comparisonFor(row)?.metrics || {}; }
function numericFor(row, key) { const comparison = comparisonFor(row), metrics = metricsFor(row); if (key === 'excess_base') return field(row, 'excess_base') ?? field(comparison, 'excess_base') ?? field(metrics, 'excess_base', 'excess_return_base'); if (key === 'excess_market') return field(row, 'excess_market') ?? field(comparison, 'excess_market') ?? field(metrics, 'excess_market', 'excess_return_market'); if (key === 'max_drawdown') return isNumber(metrics[key]) ? Math.abs(metrics[key]) : null; return metrics[key]; }
function coverage(row) {
  const obj = row.coverage || {}, total = Array.isArray(obj.required) ? obj.required.length : obj.required, done = Array.isArray(obj.completed_reviewed) ? obj.completed_reviewed.length : obj.completed_reviewed;
  if (!isNumber(total)) return '<span class="metric-missing">—</span>';
  const bars = total > 0 && total <= 12 ? `<span class="coverage-cells" aria-hidden="true">${Array.from({ length: total }, (_, index) => `<i class="${isNumber(done) && index < done ? 'filled' : ''}"></i>`).join('')}</span>` : '';
  return `<span class="coverage-count">${number(done)} / ${number(total)}${row.full_period_coverage === true ? '<span class="coverage-confirmed" aria-label="完整周期已核验"> ✓</span>' : ''}</span>${bars}`;
}
function coverageTitle(row) {
  const obj = row.coverage || {};
  if (obj.required == null) return '来源未提供冻结周期要求，不能推断八格覆盖。';
  const missing = list(obj.missing).map(value => cohortLabel(typeof value === 'object' ? value.cohort : value));
  return `${row.full_period_coverage === true ? '同合同、同资金完整周期已核验。' : '完整周期尚未确认；单格完成不等于同资金全周期通过。'}${missing.length ? `历史未覆盖或未复盘：${missing.join('；')}` : '已登记要求中的窗口均有完成及复盘记录。'}`;
}
function comparisonGroup(row) { return row.comparison_group || comparisonFor(row)?.comparison_group || row.selected?.comparison_group || null; }
function groupsForLane() {
  const rankingGroups = list(state.lane?.rankings || state.lane?.lane?.rankings).filter(item => item.cohort ? item.cohort === state.cohort : state.cohort === 'continuous').map(item => item.comparison_group);
  return [...new Set([...list(state.lane?.strategies).map(comparisonGroup), ...rankingGroups].filter(Boolean))].sort();
}
function groupLabel(id) { return id ? `G${String(groupsForLane().indexOf(id) + 1).padStart(2, '0')}` : '比较组未确认'; }
function comparisonContext(row) {
  const id = comparisonGroup(row), ranking = list(state.lane?.rankings || state.lane?.lane?.rankings).find(item => item.comparison_group === id);
  const selected = row.selected || comparisonFor(row) || {}, context = { ...ranking, ...selected, ...row };
  const windows = context.start && context.end ? [`${context.start} — ${context.end}`] : periodWindows(row, state.cohort);
  const capital = isNumber(context.initial_cash) ? `本金 ${number(context.initial_cash)}` : '本金未提供';
  const scenario = { normal: '标准情景', stress: '压力情景', fee_stress: '费用压力情景' }[context.scenario] || (context.scenario ? `情景 ${context.scenario}` : '情景未提供');
  return { id, windows, capital, scenario };
}
function contextCell(row) {
  const context = comparisonContext(row);
  return `<span class="comparison-group-badge">${esc(groupLabel(context.id))}</span><span class="comparison-window">${context.windows.length ? esc(context.windows.join(' / ')) : '实际日期未提供'}</span><span class="comparison-capital">${esc(context.capital)} · ${esc(context.scenario)}</span>`;
}
function groupControls() {
  const groups = groupsForLane().filter(id => list(state.lane?.strategies).some(row => comparisonGroup(row) === id));
  return `<div class="comparison-context"><label class="select-wrap"><span>比较组</span><select id="comparison-group"><option value="all">全部 · 分组排序</option>${groups.map(id => `<option value="${esc(id)}" ${state.comparisonGroup === id ? 'selected' : ''}>${esc(groupLabel(id))} · ${esc(id.slice(0, 8))}</option>`).join('')}<option value="unknown" ${state.comparisonGroup === 'unknown' ? 'selected' : ''}>比较组未确认</option></select></label><p>按实际日期、资金、Base 与情景分组；数值仅在各组内排序。</p></div>`;
}
function rankingsHTML(data) {
  const rankings = list(data.rankings || data.lane?.rankings).filter(item => item.cohort ? item.cohort === state.cohort : state.cohort === 'continuous');
  if (!rankings.length) return '';
  return `<details class="ranking-evidence"><summary>同周期比较结果 <span>${rankings.length} 个独立比较组</span></summary><p>以下仅为各组在固定日期、资金、研究 Base 与情景下的历史年化结果；不代表原合同资格或可部署。</p><div class="table-container"><table><thead><tr><th>比较组 / 实际窗口</th><th>起始资金</th><th>情景</th><th>组内候选</th><th>历史年化领先候选</th><th>年化收益</th></tr></thead><tbody>${rankings.map(item => `<tr><td>${esc(groupLabel(item.comparison_group))}<span class="comparison-window">${esc(item.start || '—')} — ${esc(item.end || '—')}</span></td><td>${number(item.initial_cash)}</td><td>${esc(item.scenario === 'normal' ? '标准情景' : item.scenario || '—')}</td><td>${number(item.candidate_count)}</td><td>${item.candidate_count > 1 && item.best?.candidate_id ? `<span title="比较记录 ${esc(item.best.comparison_id || '未提供')}">${esc(item.best.item_id || item.best.candidate_id)}</span>` : '候选不足以比较'}</td><td>${item.candidate_count > 1 ? pct(item.best?.metrics?.annual_return) : '—'}</td></tr>`).join('')}</tbody></table></div></details>`;
}
function renderLane() {
  const data = state.lane, lane = { ...currentLane(), ...data.lane, live: data.live || currentLane().live }, name = laneName(lane);
  page.innerHTML = `${scopeControls()}<div class="page-heading"><div><p class="eyebrow">LANE / ${esc(state.laneId).toUpperCase()}</p><h1>${esc(name)}</h1><p class="page-description">${esc(lane.description || '核对去重候选的窗口覆盖、同周期表现与研究证据。')}</p><div class="lane-meta">${liveBadge(lane)}<span class="live-note">${esc(lane.live?.note || '研究 Base 与真实实盘分别核验。')}</span></div></div></div>${summaryStrip(lane)}${latestTaskPanel(lane)}${data.refreshing || data.loading ? `<aside class="evidence-note lane-loading-note">${infoIcon}<p>正在读取所选窗口的真实证据。结果就绪后将自动更新；缺失指标不参与排序。</p></aside>` : ''}<section aria-labelledby="strategies-heading"><div class="section-heading"><h2 id="strategies-heading">策略研究 <span>STRATEGY EXPLORER</span></h2><p>点击策略查看证据</p></div><div class="toolbar">${periodControls(data)}${benchmarkControl()}<div class="toolbar-group toolbar-search"><label class="search-box"><span class="sr-only">搜索策略名称或 ID</span>${searchIcon}<input id="strategy-search" type="search" placeholder="搜索策略名称 / ID" value="${esc(state.query)}" autocomplete="off"></label><label class="select-wrap"><span class="sr-only">筛选策略</span><select id="strategy-filter"><option value="all" ${state.filter === 'all' ? 'selected' : ''}>全部策略</option><option value="results" ${state.filter === 'results' ? 'selected' : ''}>当前窗口有结果</option><option value="qualified" ${state.filter === 'qualified' ? 'selected' : ''}>原合同通过</option></select></label></div></div>${groupControls()}${rankingsHTML(data)}<p class="scroll-hint">左右滑动查看全部指标 →</p><div id="strategy-table"></div></section>${evidenceNote()}${liveEvidence(data)}<details class="lane-detail-summary"><summary>最近研究活动与版本动态</summary><div class="lower-grid"><section>${activityHTML(data.activity, 10)}</section><section id="commits-content">${commitsHTML()}</section></div></details>${sourceDetails(data)}`;
  renderTable();
}
function renderTable() {
  const target = $('#strategy-table'); if (!target || !state.lane) return;
  const rows = list(state.lane.strategies).filter(row => {
    if (state.comparisonGroup !== 'all' && (state.comparisonGroup === 'unknown' ? comparisonGroup(row) !== null : comparisonGroup(row) !== state.comparisonGroup)) return false;
    if (state.query && !`${strategyName(row)} ${strategyId(row)} ${row.item_id || ''}`.toLocaleLowerCase().includes(state.query.toLocaleLowerCase())) return false;
    const comparison = comparisonFor(row);
    if (state.filter === 'results' && !Object.values(metricsFor(row)).some(isNumber)) return false;
    if (state.filter === 'qualified' && row.qualified !== true && comparison?.qualified !== true && row.qualification_status !== 'qualified') return false;
    return true;
  }).sort((a, b) => { if (state.sort !== 'name') { const ag = comparisonGroup(a), bg = comparisonGroup(b); if (ag !== bg) return ag ? bg ? ag.localeCompare(bg) : -1 : 1; if (!ag) return strategyName(a).localeCompare(strategyName(b), 'zh-CN'); } if (state.sort === 'name') return strategyName(a).localeCompare(strategyName(b), 'zh-CN') * state.direction; const av = numericFor(a, state.sort), bv = numericFor(b, state.sort); if (!isNumber(av)) return isNumber(bv) ? 1 : strategyId(a).localeCompare(strategyId(b)); if (!isNumber(bv)) return -1; return (av - bv) * state.direction; });
  const pages = Math.max(1, Math.ceil(rows.length / 50));
  state.tablePage = Math.min(state.tablePage, pages - 1);
  const displayed = rows.slice(state.tablePage * 50, (state.tablePage + 1) * 50);
  const columns = [['name', '策略 / 候选'], ['context', '比较组 / 实际口径'], ['coverage', '窗口覆盖'], ['annual_return', '年化收益'], ['annual_volatility', '年化波动'], ['max_drawdown', '最大回撤'], ['sharpe', 'Sharpe'], ['excess_base', '超额 · Base'], ['excess_market', `年化差 · ${benchmarkNames[state.benchmark]}`]];
  target.innerHTML = `${rows.length ? `<div class="table-container" tabindex="0" role="region" aria-label="策略指标表，可横向滚动"><table><thead><tr>${columns.map(([key, label]) => `<th scope="col" ${state.sort === key ? `aria-sort="${state.sort !== 'name' && (state.comparisonGroup === 'unknown' || state.comparisonGroup === 'all' && groupsForLane().length !== 1) ? 'other' : state.direction === 1 ? 'ascending' : 'descending'}"` : ''}>${['coverage', 'context'].includes(key) ? label : `<button type="button" data-sort="${key}" title="按${label}排序">${label}<span aria-hidden="true">${state.sort === key ? (state.direction === 1 ? '↑' : '↓') : '↕'}</span></button>`}</th>`).join('')}</tr></thead><tbody>${displayed.map(row => `<tr><td><button type="button" class="strategy-name" data-strategy="${esc(strategyId(row))}" title="查看${esc(strategyName(row))}详情">${esc(strategyName(row))}</button><span class="strategy-code" title="${esc(row.item_id || strategyId(row))}">${esc(row.item_id || strategyId(row))}</span><span class="ownership-label">${esc(row.ownership_label || scopeNames[state.scope])}</span></td><td class="comparison-context-cell">${contextCell(row)}</td><td class="coverage-cell" title="${esc(coverageTitle(row))}">${coverage(row)}</td>${columns.slice(3).map(([key]) => { const value = numericFor(row, key); return `<td class="${!isNumber(value) ? 'metric-missing' : key.includes('return') || key.includes('excess') ? (value > 0 ? 'metric-positive' : value < 0 ? 'metric-negative' : '') : ''}">${key === 'sharpe' ? decimal(value) : pct(key === 'max_drawdown' && isNumber(value) ? Math.abs(value) : value)}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>` : empty(state.query || state.filter !== 'all' || state.comparisonGroup !== 'all' ? '没有匹配的策略' : '暂无可展示的策略', state.query || state.filter !== 'all' || state.comparisonGroup !== 'all' ? '试试其他关键词，或切换筛选条件。' : '当前归属范围没有可展示的候选。')}<div class="table-footnote"><span class="table-result-status" role="status">${number(rows.length)} 项策略 · ${esc(cohortLabel(state.cohort))}</span>${pages > 1 ? `<div class="pagination"><button class="button button-quiet" data-action="previous-page" aria-label="上一页策略" ${state.tablePage === 0 ? 'disabled' : ''}>←</button><span>${state.tablePage + 1} / ${pages}</span><button class="button button-quiet" data-action="next-page" aria-label="下一页策略" ${state.tablePage >= pages - 1 ? 'disabled' : ''}>→</button></div>` : ''}<span>覆盖 = 已完成且复盘 / 冻结要求 · ✓ 表示完整周期已核验 · 数值仅组内排序</span></div>`;
}
function navChart(nav) {
  let points = Array.isArray(nav) ? nav : list(nav?.points || nav?.data);
  if (!points.length) return '<div class="chart-empty">当前窗口暂无可读取的账户净值序列。<br>汇总指标不会被反推为净值曲线。</div>';
  const specs = [['strategy', '策略', '#277c66'], ['base', '研究 Base', '#849b82'], ['treasury', '国债参考', '#c49b61'], ['csi300', '沪深300', '#7e98b6'], ['nasdaq100', '纳斯达克100', '#b49ab6']];
  const series = specs.filter(([key]) => points.some(point => isNumber(point[key])));
  if (!series.length) return '<div class="chart-empty">来源未提供可比较的净值序列。</div>';
  const values = points.flatMap(point => series.map(([key]) => point[key]).filter(isNumber));
  const min = Math.min(...values), max = Math.max(...values), range = max - min || Math.abs(max) * .1 || .1;
  const lower = min - range * .1, upper = max + range * .12, width = 640, height = 255, left = 53, right = 13, top = 10, bottom = 34;
  const x = index => left + index / Math.max(1, points.length - 1) * (width - left - right), y = value => height - bottom - (value - lower) / (upper - lower) * (height - top - bottom);
  const tick = value => Math.abs(value) >= 10000 ? `${(value / 10000).toFixed(1)}万` : Math.abs(value) >= 10 ? value.toFixed(0) : value.toFixed(2);
  const grid = Array.from({ length: 5 }, (_, index) => { const value = lower + index / 4 * (upper - lower); return `<line x1="${left}" y1="${y(value)}" x2="${width - right}" y2="${y(value)}" stroke="#eaf0e5" stroke-dasharray="3 4"/><text x="${left - 10}" y="${y(value) + 3}" text-anchor="end" class="chart-axis">${esc(tick(value))}</text>`; }).join('');
  // Keep every daily point: stride sampling can hide a one-day drawdown.
  const paths = series.map(([key, , color]) => { let path = '', connected = false; points.forEach((point, index) => { if (!isNumber(point[key])) { connected = false; return; } path += `${connected ? 'L' : 'M'}${x(index).toFixed(2)},${y(point[key]).toFixed(2)} `; connected = true; }); return `<path d="${path}" fill="none" stroke="${color}" stroke-width="${key === 'strategy' ? 2.3 : 1.5}" ${key === 'base' ? 'stroke-dasharray="5 4"' : ''} stroke-linejoin="round"/>`; }).join('');
  const ticks = [...new Set([0, Math.floor((points.length - 1) / 2), points.length - 1])].map(index => `<text x="${x(index)}" y="${height - 8}" text-anchor="${index === 0 ? 'start' : index === points.length - 1 ? 'end' : 'middle'}" class="chart-axis">${esc(String(points[index].date || points[index].timestamp || '').slice(0, 10))}</text>`).join('');
  return `<div class="chart-legend">${series.map(([, label, color]) => `<span><i style="background:${color}"></i>${label}</span>`).join('')}</div><svg class="nav-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(series.map(([, label]) => label).join('、'))}在当前研究窗口的净值曲线"><title>同周期账户净值</title>${grid}${paths}${ticks}</svg><p class="scroll-hint">左右滑动查看完整净值 →</p>${nav?.note ? `<p class="comparison-note">${esc(nav.note)}</p>` : ''}`;
}
function comparisonRows(data) {
  const rows = [];
  const base = data.base_metrics || data.comparison?.base_metrics;
  const baseExcess = data.excess_base ?? (data.comparability === 'same_cohort_base' && isNumber(data.metrics?.annual_return) && isNumber(base?.annual_return) ? data.metrics.annual_return - base.annual_return : null);
  rows.push({ name: '研究 Base', metrics: base || {}, excess: baseExcess, note: data.base_note || '原研究合同冻结的同周期 Base；缺少可比证据时不推算超额。' });
  const benchmarks = data.benchmarks || data.market_references || {};
  for (const [key, name] of [['treasury', '国债参考'], ['csi300', '沪深300'], ['nasdaq100', '纳斯达克100']]) { const value = Array.isArray(benchmarks) ? benchmarks.find(item => item.id === key || item.key === key) : benchmarks[key]; rows.push({ name: value?.name || name, code: value?.code, gap: isNumber(value?.missing_sessions) && value.missing_sessions > 0 ? `缺 ${number(value.missing_sessions)} 个交易日` : value?.status === 'unavailable' ? '同周期数据缺失' : '', metrics: value?.metrics || value || {}, excess: value?.excess_annual_return, note: value?.note || value?.reason || list(value?.gaps).join('；') || '来源未提供当前窗口的同日历参考数据。' }); }
  return rows;
}
function renderDetail(data) {
  data = { ...data.strategy, ...data };
  state.detail = data;
  const comparison = data.selected || comparisonFor(data) || data.comparison || data;
  const metrics = comparison.metrics || {}, merged = { ...data, ...comparison }, limitations = list(data.limitations || comparison.limitations);
  const refs = data.refs || comparison.refs || { ...(comparison.result_ref ? { '结果引用': comparison.result_ref } : {}), ...(comparison.economic_review_ref ? { '经济复盘': comparison.economic_review_ref } : {}), ...(comparison.service_result ? { '工程复测签发': comparison.service_result } : {}), ...(data.source_revision ? { '来源版本': data.source_revision } : {}) };
  const referenceRows = Array.isArray(refs) ? refs.map(item => [item.label || item.kind || '来源', item.path || item.sha || item.value || item.uri]) : Object.entries(refs);
  $('#detail-content').innerHTML = `<header class="detail-header"><div class="detail-title-row"><div><p class="eyebrow">STRATEGY / RESEARCH EVIDENCE</p><h2 id="detail-title">${esc(strategyName(data))}</h2><p class="detail-code">${esc(data.item_id || strategyId(data))}</p></div><button type="button" class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button></div><div class="lane-meta">${qualification(merged)}<span class="badge badge-neutral">${esc(data.strategy?.ownership_label || scopeNames[state.scope])}</span><span class="badge badge-neutral">本候选实盘待核验</span><span class="period-tag">${esc(cohortLabel(state.cohort))}</span></div></header><div class="detail-body">${periodControls(data, true)}<div class="detail-metrics">${[['annual_return', '年化收益'], ['annual_volatility', '年化波动'], ['max_drawdown', '最大回撤'], ['sharpe', 'Sharpe']].map(([key, label]) => `<div><p class="detail-metric-label">${label}</p><p class="detail-metric-value ${key === 'annual_return' && isNumber(metrics[key]) ? metrics[key] >= 0 ? 'metric-positive' : 'metric-negative' : ''}">${key === 'sharpe' ? decimal(metrics[key]) : pct(key === 'max_drawdown' && isNumber(metrics[key]) ? Math.abs(metrics[key]) : metrics[key])}</p></div>`).join('')}</div><section><div class="section-heading"><h3>同周期净值</h3><p>${esc(comparison.start_date || comparison.start || data.start_date || data.selected?.start || '')}${comparison.end_date || comparison.end || data.end_date || data.selected?.end ? ` — ${esc(comparison.end_date || comparison.end || data.end_date || data.selected?.end)}` : ''}</p></div><div class="chart-panel"><div class="chart-title">账户路径<span>相对起账资金 · 同期日历</span></div>${navChart(comparison.nav || data.nav)}</div></section><section class="detail-section"><h3>同周期参照</h3><div class="table-container"><table class="comparison-table"><thead><tr><th scope="col">参照对象</th><th scope="col">年化收益</th><th scope="col">波动</th><th scope="col">最大回撤</th><th scope="col">Sharpe</th><th scope="col">策略年化差</th></tr></thead><tbody>${comparisonRows(merged).map(row => `<tr title="${esc(row.note)}"><td>${esc(row.name)}${row.gap ? `<span class="reference-gap">${esc(row.gap)}</span>` : ''}</td><td>${pct(row.metrics.annual_return)}</td><td>${pct(row.metrics.annual_volatility)}</td><td>${pct(isNumber(row.metrics.max_drawdown) ? Math.abs(row.metrics.max_drawdown) : null)}</td><td>${decimal(row.metrics.sharpe)}</td><td>${pct(row.excess)}</td></tr>`).join('')}</tbody></table></div><details class="benchmark-notes"><summary>参考口径与缺失原因</summary>${comparisonRows(merged).map(row => `<p><strong>${esc(row.name)}${row.code ? ` · ${esc(row.code)}` : ''}</strong>${esc(row.note)}</p>`).join('')}</details><p class="comparison-note">${esc(data.comparability_note || comparison.comparability_note || '市场参考的年化差 = 策略净账户年化 − 复权价格年化；两者成本口径不同。缺少同日历证据时显示「—」。')}</p></section><section class="detail-section"><h3>结果边界</h3><ul class="limitation-list">${(limitations.length ? limitations : ['历史表现属于研究证据；点名时比较与现行策略同窗的净收益和最大回撤。方向级实盘证据不自动对应当前候选。']).map(item => `<li>${esc(typeof item === 'object' ? item.message || item.reason || JSON.stringify(item) : item)}</li>`).join('')}</ul><p class="history-warning">方向级实盘证据不自动对应本候选；当前候选与实盘策略的严格映射尚待核验。</p></section><section class="detail-section"><h3>来源与追溯</h3><dl class="reference-list"><dt>来源日期</dt><dd>${esc(dateTime(data.updated_at || data.source?.updated_at || data.generated_at))}</dd><dt>研究窗口</dt><dd>${esc(cohortLabel(state.cohort))}</dd>${referenceRows.map(([label, value]) => `<dt>${esc(label)}</dt><dd><code>${esc(typeof value === 'object' ? JSON.stringify(value) : value)}</code></dd>`).join('')}</dl>${!referenceRows.length ? '<p class="comparison-note">来源未提供可展开的证据引用。</p>' : ''}</section></div>`;
}
async function openStrategy(id, preserveFocus = false) {
  const version = ++state.detailVersion; state.detailId = id;
  if (!dialog.open) dialog.showModal();
  $('#detail-content').innerHTML = `<header class="detail-header"><div class="detail-title-row"><h2 id="detail-title">策略研究证据</h2><button class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button></div></header>${loading('正在读取同周期结果与净值…')}`;
  try { const data = await api(`/api/strategies/${encodeURIComponent(state.laneId)}/${encodeURIComponent(id)}?cohort=${encodeURIComponent(state.cohort)}&benchmark=${encodeURIComponent(state.benchmark)}`); if (version !== state.detailVersion || !dialog.open) return; renderDetail(data); if (!preserveFocus) $('[data-action="close-detail"]', dialog)?.focus(); }
  catch (error) { if (version !== state.detailVersion || !dialog.open) return; $('#detail-content').innerHTML = `<header class="detail-header"><div class="detail-title-row"><h2 id="detail-title">策略研究证据</h2><button class="button button-icon" data-action="close-detail" aria-label="关闭策略详情">${closeIcon}</button></div></header><div id="detail-error"></div>`; renderError($('#detail-error'), error.message, 'retry-detail'); }
}
async function route() {
  const version = ++state.routeVersion;
  clearTimeout(pollTimer);
  const match = location.hash.match(/^#lane\/(.+)$/); let nextLane = null;
  if (match) { try { nextLane = decodeURIComponent(match[1]); } catch { nextLane = null; } }
  if (nextLane !== state.laneId) { state.query = ''; state.filter = 'all'; state.tablePage = 0; state.comparisonGroup = 'all'; state.cohort = 'continuous'; }
  state.laneId = nextLane;
  if (dialog.open) dialog.close();
  renderNavigation();
  if (!state.laneId) { page.setAttribute('aria-busy', 'false'); renderOverview(); schedulePoll(); return; }
  page.setAttribute('aria-busy', 'true'); page.innerHTML = loading('正在读取策略目录与窗口结果…');
  try { const data = await api(`/api/lanes/${encodeURIComponent(state.laneId)}?cohort=${encodeURIComponent(state.cohort)}&benchmark=${encodeURIComponent(state.benchmark)}`); if (version !== state.routeVersion) return; state.lane = { ...data, cohort: state.cohort }; renderLane(); renderNavigation(); schedulePoll(); }
  catch (error) { if (version === state.routeVersion) renderError(page, error.message); }
  finally { if (version === state.routeVersion) page.setAttribute('aria-busy', 'false'); }
}
function schedulePoll(immediate = false) {
  clearTimeout(pollTimer);
  if (document.hidden) return;
  if (pollInFlight) { pollAgain ||= immediate; return; }
  const busy = state.overview?.refreshing || state.lane?.loading;
  pollTimer = setTimeout(async () => {
    if (document.hidden || pollInFlight) return;
    pollInFlight = true;
    const version = state.routeVersion, cohort = state.cohort, lane = state.laneId;
    try {
      const status = await api('/api/status');
      if (version !== state.routeVersion || document.hidden) return;
      if (status.view_revision === state.overview?.view_revision &&
          status.refreshing === !!state.overview?.refreshing && !state.lane?.loading) {
        sourceStatus();
        return;
      }
      const overview = await api('/api/overview');
      if (version !== state.routeVersion) return;
      const scroll = [window.scrollX, window.scrollY];
      const tableScroll = $('.table-container')?.scrollLeft || 0;
      const focused = document.activeElement, focusId = focused?.id;
      const selection = focused?.id === 'strategy-search' ? [focused.selectionStart, focused.selectionEnd] : null;
      const openSections = [...page.querySelectorAll('details[open]')].map(item => item.className);
      if (lane) {
        const data = await api(`/api/lanes/${encodeURIComponent(lane)}?cohort=${encodeURIComponent(cohort)}&benchmark=${encodeURIComponent(state.benchmark)}`);
        if (version !== state.routeVersion || cohort !== state.cohort) return;
        state.overview = overview;
        state.lane = { ...data, cohort }; renderLane();
      } else { state.overview = overview; renderOverview(); }
      sourceStatus();
      for (const name of openSections) { const section = [...page.querySelectorAll('details')].find(item => item.className === name); if (section) section.open = true; }
      if (focusId) { const input = document.getElementById(focusId); input?.focus({ preventScroll: true }); if (selection && input) input.setSelectionRange(...selection); }
      const table = $('.table-container'); if (table) table.scrollLeft = tableScroll;
      window.scrollTo(...scroll);
      renderNavigation();
      if (dialog.open && state.detailId) {
        const detailScroll = dialog.scrollTop;
        const details = [...dialog.querySelectorAll('details[open]')].map(item => item.className);
        await openStrategy(state.detailId, true);
        for (const name of details) { const section = [...dialog.querySelectorAll('details')].find(item => item.className === name); if (section) section.open = true; }
        dialog.scrollTop = detailScroll;
      }
      await loadCommits();
    } catch (error) { $('#source-status').className = 'source-status error'; $('#source-status').textContent = '自动更新失败 · 可手动刷新'; }
    finally { pollInFlight = false; const immediate = pollAgain; pollAgain = false; schedulePoll(immediate); }
  }, immediate ? 0 : busy ? 5000 : 30000);
}
async function boot() {
  page.setAttribute('aria-busy', 'true');
  try { state.overview = await api('/api/overview'); sourceStatus(); await route(); return true; }
  catch (error) { $('#source-status').className = 'source-status error'; $('#source-status').textContent = '数据源连接失败'; renderError(page, error.message); page.setAttribute('aria-busy', 'false'); schedulePoll(); return false; }
}
async function loadCommits() { try { state.commits = await api('/api/commits'); } catch (error) { state.commits = { error: error.message }; } const target = $('#commits-content'); if (target) target.innerHTML = commitsHTML(); }
async function refresh() {
  const button = $('#refresh-button'); if (button.disabled) return; button.disabled = true; $('span', button).textContent = '正在刷新';
  try { await api('/api/refresh', { method: 'POST' }); const loaded = await boot(); await loadCommits(); notify(loaded ? (state.overview?.refreshing ? '已请求刷新，证据读取完成后将自动更新' : '研究数据已重新读取') : '数据重新读取失败，请查看来源错误'); }
  catch (error) { notify(`刷新未完成：${error.message}`); }
  finally { button.disabled = false; $('span', button).textContent = '刷新数据'; }
}
async function changeCohort(value, detail = false) {
  const selectedId = state.detailId, version = ++state.routeVersion;
  state.cohort = value; state.tablePage = 0; state.comparisonGroup = 'all'; clearTimeout(pollTimer);
  if (state.lane) { renderLane(); $('#strategy-table').innerHTML = loading('正在读取所选窗口的真实结果…'); }
  if (detail && selectedId) openStrategy(selectedId, true);
  try {
    const data = await api(`/api/lanes/${encodeURIComponent(state.laneId)}?cohort=${encodeURIComponent(value)}&benchmark=${encodeURIComponent(state.benchmark)}`);
    if (version !== state.routeVersion) return;
    state.lane = { ...data, cohort: value }; renderLane(); schedulePoll();
  } catch (error) { if (version === state.routeVersion) renderError($('#strategy-table'), error.message); }
}
document.addEventListener('click', event => {
  const button = event.target.closest('button'); if (!button) return;
  if (button.dataset.strategy) { openStrategy(button.dataset.strategy); return; }
  if (button.dataset.sort) { const sort = button.dataset.sort; state.direction = state.sort === sort ? -state.direction : sort === 'name' ? 1 : -1; state.sort = sort; state.tablePage = 0; renderTable(); $(`[data-sort="${sort}"]`)?.focus(); return; }
  if (button.dataset.scope) { changeScope(button.dataset.scope); return; }
  const action = button.dataset.action, detail = button.dataset.detail === 'true';
  if (action === 'previous-page') { state.tablePage = Math.max(0, state.tablePage - 1); renderTable(); $('.table-container', page)?.focus({ preventScroll: true }); }
  if (action === 'next-page') { state.tablePage += 1; renderTable(); $('.table-container', page)?.focus({ preventScroll: true }); }
  if (action === 'close-detail') dialog.close();
  if (action === 'reload') boot();
  if (action === 'retry-detail') openStrategy(state.detailId);
  if (action === 'cohort-continuous') changeCohort('continuous', detail);
  if (action === 'cohort-custom') { const periods = periodValues(detail ? state.detail : state.lane).filter(value => cohortKind(value) === 'custom'); if (periods.length) changeCohort(periods[0], detail); }
  if (action === 'cohort-annual') { const periods = periodValues(detail ? state.detail : state.lane).filter(value => cohortKind(value) === 'annual'); if (periods.length) changeCohort(periods[0], detail); }
});
document.addEventListener('input', event => { if (event.target.id === 'strategy-search') { state.query = event.target.value; state.tablePage = 0; renderTable(); } });
document.addEventListener('change', event => { if (event.target.id === 'comparison-group') { state.comparisonGroup = event.target.value; state.tablePage = 0; renderTable(); } if (event.target.id === 'strategy-filter') { state.filter = event.target.value; state.tablePage = 0; renderTable(); } if (event.target.dataset.control === 'cohort') changeCohort(event.target.value, event.target.dataset.detail === 'true'); if (event.target.id === 'benchmark-select') { state.benchmark = event.target.value; changeCohort(state.cohort); } });
dialog.addEventListener('click', event => { if (event.target === dialog) { const rect = dialog.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close(); } });
dialog.addEventListener('close', () => { state.detailVersion += 1; state.detailId = null; });
$('#refresh-button').addEventListener('click', refresh);
document.addEventListener('visibilitychange', () => schedulePoll(true));
window.addEventListener('hashchange', () => { if (state.overview) route(); });
boot();
loadCommits();
