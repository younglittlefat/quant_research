"""Record actual process limits and parent source-contract interpretation."""
from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import shutil
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
for src,dst in [('round-06-financial-industry-note.md','parent-financial-industry-note.md'),('receipts/round-06/financial-industry-check.json','receipts/parent-financial-industry-check.json')]:
    path=REPORT/dst;assert not path.exists();shutil.copy2(parent/src,path)
text='''# 实际失败、更正与限制

本轮为FIRE74，第6/10轮；原任务时钟、FIRE73前驱和1872参考继承保留。五个完整机制同cohort比较与五项复盘，不把控制、修订或情景凑数。使用gpt-6.1-sol/xhigh，未嵌套委托、未改生产或公共引擎。

- 收益前父修正HHI控制：H=(1+CV²)/n，n是有效正下降数量而非下降频率；正n和负条件CV²为分量控制，负最长串和原值价格低方差为必要对照。100股=1手文字修正。draft-v1/v2与反馈原件保留。
- 原行验证脚本初次财务合并同名列冲突KeyError n_cashflow_act，改验证脚本将原值列名加raw_后51形成共同财务原行核验成功；原真实失败stdout及provider页保持。该修复在冻结前，失败时脚本没有另存不可变副本，不能称旧失败源码字节已保全；真实错误输出与源字节保留。
- 私有prepare误加control目标差>=12断言，01/02目标已生成、02实际5次后停止，原study/plan/designs和失败stdout保留。父核公式/控制/池/同分/权重相同，关联study_v2及plan-v2，仅移除私有错误前置断言。零原生账户时修复，不伪造原生replacement。公共12次科学门未改，02实际5次照实失败，仍执行合法完整描述性比较。v2.freeze打印beforetargets为旧文字，designs-v2 metadata targets_generated=true正确标明01/02预检后、账户前修复；未为改字重跑冻结。
- 公司行动初版只读PDF工具因pypdf未安装报ModuleNotFoundError，初版代码/真实stdout保留；v2显式引入Codex已捆绑纯Python pypdf路径，仍用指定研究Python与当前PYTHONPATH，不导入另一worktree。四注册NAS原PDF SHA与上轮一致；002013正文2023-02-07而非URL目录2/6，法定权利与本轮实际持有分别核对。未知反对票/申报/换股映射保持未知，不加回现金或删股重算。
- 首项复盘v1/v2相关解释补充均保留并关联：各parent五账户分别829代码会话、679不同会话；新买002013不满足旧有效反对票连续持有现金选择条件，换股映射仍缺。04早期持有在投票日及记录日不能自动证明有效反对/连续持有或实现现金；候选及parent各五账户各679零估值会话仍计正数量槽。
- 03收益后只读发现继承f57_source_nonfinancial及行业名称正则不排除实际“非银金融”总类，02/03/04来源分别20/69/56代码。全面核了每形成共同池及全部各角色情景实际持仓和净贡献，classification-gap.json保留。资产合同无全局非金融排除，冻结池和账户未改；金融公司合并CFO/CE可比性与分类口径限制机制解释。01/05未用financial过滤；不收益后扩大限制。02/03原review与classification-v2关联补充保留。03人读Base双费实付覆盖70.526%误写，关联勘误为原账70.619%，机器原账及普通71.264%不变。
- 04普通提款2025-09-01一次强卖，双费0；两者收盘原生flag/固定8万不足/未满足提款均0。强卖与收盘不足不同，双费实现路径差不作加费改善因果。

未以未命中或截断搜索证明新颖性。精确全lane源字段和相关原文从NAS读取，旧legacy大类别未逐一全部取原文，边界保留；source_versions搜索空亦非来源不存在。FIRE59入口父早先称FIRE64已按原README更正，父反馈旧文字保留。融资发布次日约8:30及深交所周五下周一限制保留，供应商修订数据非首发PIT。税费返还可能持续VAT等，现金范围差非已识别受限资金，合并吸收投资非母公司稀释。原值与残差低风险不同，本轮采用原值自身低方差。

全期2022—2025已暴露，未取得2019完整窗、独立功效与未来确认。五项原p公共Holm只作预注册共同五项家族的描述校正，singleton原生family=1不恢复资格；中央累计曝光/确认预算保留。源发布、目标差、成交干预、有效活动日与功效不互换。

真实stdout/stderr经wrapper持续保存；pandas全NA concat FutureWarning保留。早期只读终端个别路径未命中/Windows rg通配符失败输出未各自单独落文件；早期wrapper覆盖缺口、未覆盖时间和CPU归因仍未知。原research stage真实start/end及最终task clock保留，阶段包含时间不相加冒充墙钟；结案后的归档/commit属于交付工作，不回填研究时间。本轮截至经济比较完成没有模型/worker中断或账户失败/竞争重跑；不因此称整个流程零错误。

报告、代码、原账户与输入按NAS stage/register/resolve和异目录SHA/原生账户读取验收。稳定封存等待原stdout写进程结束；封存自身结束stdout另作独立登记。父验收/合入/D盘整worktree保全，本子不移动/删除/合main。
'''
text+='\n分类首版另有辅助勘误：按每代码首行业标签映射全期持仓，跨形成标签变化会漏000935。父在唯一标签assert保守失败后只读核清；本子保留原classification脚本/证据/已关联review，v2逐形成池数量保持，角色改列任一形成曾标非银代码的全期贡献及标签变化。02/03数字不受该首标签缺口影响，04parent各五情景补入000935 25853.13/25083.97/26944.91/20572.26/20780.11元，全部持有在源首次变类后；新增只是解释更正，非账户重跑。最新02/03 classification-v3和04 classification-v2关联旧原件，全期代码投影不是当期行业收益。父原失败脚本/stdout归父NAS保全，本子不冒称自己的账户错误。\n第五项候选强卖0/0，对照正上行双费强卖1、原值低方差普通/双费2/1，其收盘储备观察均0；原账保留。\n'
(REPORT/'process-deviations.md').write_text(text,encoding='utf-8');print('Actual process deviations and contract note saved',flush=True)
