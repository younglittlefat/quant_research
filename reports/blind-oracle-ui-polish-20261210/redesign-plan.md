# 盲测研究页 UI/UX 重构方案（`#blind-research/lane/*`）

基线：`main@d72822b69`。范围仅限 Observatory 前端静态层与浏览器验收脚本；不改后端 API、不改脱敏逻辑、不触碰 `rust/`、`src/quant_research_signal_runtime/`、`src/quant_research_blind_oracle/` 与 8788 实例。

## 1. 问题与根因

| # | 用户反馈 | 根因（代码定位） |
|---|---|---|
| 1 | 右侧「近段留出 (V3-Recent)」被截断 | `shortTable()` 把多行原始 `signal_code` 放进 `<code>`，`td:has(code)` 固定 15–23rem；四个窗口列每格是一行不换行的 `累计 … 年化 … 回撤 … p …`（全局 `table { white-space: nowrap }`），7 列合计远超 1440px 内容宽度，`.table-container` 横向滚动/右缘裁切。 |
| 2 | 信息乱糟糟 | 原始代码、参数、累计/年化/回撤/V2/p 值在同一视觉层级；无主次数字、无正负色、行高被代码块撑到 ~250px。 |
| 3 | 点了看不到对比图 | `loadCandidate()` 只替换 `#blind-chart` 内容；该区位于 6 行高表格下方约两屏，无滚动、无焦点迁移、无“当前选中”提示。 |

## 2. 交互模型选择

**选定：紧凑可扫读总榜 + 紧随其后的「收益与风险对比」工作区，点击即平滑滚动并迁移焦点。**

未选抽屉/模态（`#strategy-dialog` 式）的理由：
- 页面首次进入即自动载入第 1 名的对比，抽屉模型下首屏会看不到；工作区模型首屏和点击后都一致。
- 对比工作区内有 12 个基准开关、窗口选择、表格、年度柱与仓位图，放进 60rem 抽屉会二次拥挤；移动端抽屉与页面双滚动体验差。
- 保留 `#blind-chart` 原位与 DOM 合同，锁定态脱敏路径完全不变。

### 2.1 版面层级（自上而下）

1. 页头 + 研究方向切换 + 4 张 KPI 卡（不变）。
2. **跨批次入围策略总榜**（紧凑、单屏可扫读，零横向溢出）。
3. **收益与风险对比**工作区（`<section id="blind-compare">`，`scroll-margin-top` 预留粘性顶栏高度）：
   - 选中策略头卡：`#排名 · 定义短码`、所属批次与批内排名、构建参数 chips、经济假设一行、`<details>` 展开完整信号公式（`<code class="blind-code">` 块级，非 `<pre>`）、「↑ 返回总榜」按钮。
   - 观察窗口选择 + 两类基准 pill 切换（色点与 SVG 线同色）。
   - 净值曲线（复用 `navChart` / `bindInteractiveChart`）。
   - 收益/风险/超额并列表。
   - 分年度超额柱 + 实际仓位图、Rust run ID 与账表来源（不变）。
4. 批次下钻（不变，但实验表的公式改为因子 chips + 折叠代码）。

### 2.2 点击/键盘行为

- 行内任意位置点击或聚焦按钮按 Enter/Space → `loadCandidate(batch, id, { reveal: true })`。
- `reveal` 时：立刻更新选中态（`aria-pressed` + 行高亮 + 工作区头卡），然后 `section.scrollIntoView({ block: 'start', behavior })`，`behavior` 在 `prefers-reduced-motion: reduce` 时为 `auto`，否则 `smooth`；随后 `heading.focus({ preventScroll: true })`（`tabindex="-1"`），读屏器读出“收益与风险对比 · #1 bd392057”。
- 首次自动载入第 1 名时**不**滚动、不抢焦点。
- 「↑ 返回总榜」把视口滚回总榜，并把焦点还给当前选中行的按钮，形成闭环。
- 加载中工作区先显示头卡 + 加载占位，滚动目标顶端不随内容高度变化而跳动。

## 3. 总榜列预算（1440×1000、A++ 字号下零截断、零横向滚动）

1440 视口扣除侧栏与主区内边距后表格可用宽约 1080–1130px；A++ 根字号 19px。表格整体改为 `table-layout: fixed` + 允许换行（覆盖全局 `nowrap`），每格内容按“短行堆叠”设计，任何单行不超过所在列宽。

| 列 | 宽度 | 内容 |
|---|---|---|
| 策略 | 20% | 粗体 `#1` + 定义短码按钮（mono）；下行批次 chip（`overflow-wrap:anywhere`）+ `批内 #2` |
| 信号与构建 | 22% | 因子 chips（从 `X["…"]` 解析出的特征名，去重，可换行，最多两行）+ 构建参数 chips：`5 日调仓` `入选 2` `波动 95%` `上限 50%`；完整代码只在对比工作区展开 |
| 探索期 V1 | 14.5% | 主数字：**年化**（粗体、正负色）；次行：`回撤 −33.84%`；`累计 +157.76%`；`仓位 94.35%` |
| 交叉验证 V2 | 14.5% | `通过/未通过` 徽章 + 年化主数字 + 回撤/累计 |
| 早段留出 V3-Early | 14.5% | 同上；`p 0.1127`；原验真失败显示徽章 + `Holm p 1.0`；补充诊断以小标签分块 |
| 近段留出 V3-Recent | 14.5% | 同上 |

- 表头两行：中文名 + 小号 mono 窗口代号（`探索期` / `V1`），表头 `white-space: normal`。
- 数字统一 `tabular-nums`；正值 `--teal-dark`，负值 `--neg`（石板蓝，遵守“深红仅用于前视不可用”的既有视觉规则）。
- 行高目标 ≤ 4 行文字（约 110px），6 行总榜约一屏。
- 选中行：左侧 3px teal 竖条 + `--teal-soft` 底色；`aria-pressed=true`。
- ≤720px：表格转卡片（`thead` 视觉隐藏，`td` 前置 `data-label`），390px 移动端无横向滚动。
- 4K：列为百分比，随宽度自然伸展；不设最大宽度裁切。

## 4. 两类基准选择器与对比表

- 两个分组卡片：`第一类 · 市场股债 ETF 基准`（teal 左边条）与 `第二类 · 当前实盘策略基准`（琥珀左边条），并排两列（≥1100px），窄屏堆叠。
- 每个基准是 pill：`<label class="blind-pill" style="--dot:<SVG 线色>">`，内部保留原生 `<input type="checkbox">`，用 `appearance:none` 绘制成色点（未选=描边空心，选中=实心），pill 选中态加色边与浅底；禁用态灰显并注明“无同窗数据”。原生 checkbox 语义、Tab/Space 键盘操作、`value` 与 `data-group` 合同保持，现有浏览器断言不变。
- 收益/风险对比表：7 列 `账户或基准 | 累计收益 | 年化收益 | 相对超额年化 | 年化波动 | 最大回撤 | Sharpe`；首列为色点 + 名称 + 小字“类别 · 统计区间（A 至 B）”，入围策略行加粗置顶；同区间配对行缩进显示；数字列右对齐、正负色；容器在窄屏内滚动（文档不溢出）。

## 5. 文件级改动

### `src/quant_research_observatory/static/blind-research.js`
- 新增 `factors(spec)`（解析特征名）、`paramChips(spec)`、`num(v, kind)`（正负色 span）、`windowBlock(w)`（堆叠单元）。
- 重写 `shortTable()`：新列结构、`data-label`、`<colgroup>`、表头两行。
- `showLane()`：工作区改为 `<section id="blind-compare">`，含 `#blind-compare-title`（`tabindex=-1`）、`#blind-selected` 头卡与 `#blind-chart`；行点击与按钮键盘统一走 `pick()`；「返回总榜」绑定。
- `loadCandidate(batchId, id, { reveal })`：先渲染头卡与选中态，`reveal` 时滚动 + 焦点迁移。
- `draw()`：pill 选择器、色点、7 列对比表、区间“至”。
- `trialsTable()`：公式改为因子 chips + `<details>` 内块级 `<code>`。
- 锁定态：`lane.leaderboard` 为空时不渲染头卡、不出现任何 `svg/input/select`。

### `src/quant_research_observatory/static/styles.css`
- 仅改 `.blind-*` 作用域：总榜固定布局与列宽、chips、数字色、选中行、卡片化移动端、工作区头卡、pill 色点、对比表、`scroll-margin-top`。

### `tests/engineering/observatory_browser.py`（`verify_blind_research`）
- 1440×1000（含 A++）下断言总榜 `.table-container` `scrollWidth <= clientWidth`，且每个 `td` 的 `scrollWidth <= clientWidth`（无单元格内裁切）。
- 点击排名第 2 的策略后，等待 `#blind-compare` 顶端进入视口（`0 <= top < innerHeight`），且焦点位于 `#blind-compare-title`。
- 「返回总榜」把焦点还给选中行按钮。
- 390px 断言文档无横向溢出（既有）。

### 不改
- `app.js`（`navChart`/`bindInteractiveChart` 已满足复用；无需改动）、全部后端 Python、脱敏路径。

## 6. 验收

1. `pytest tests/test_observatory_blind_research.py -q` 全过（含机构术语检查）。
2. `tests/engineering/observatory_browser.py --blind` 对临时端口实例全过（不使用 8788）。
3. 1440×1000 截图人工复核：总榜右缘完整、对比工作区点击后在视口顶端。
