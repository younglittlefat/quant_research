# 原生执行与Round12优化方案

用户已授权用 [Round12](research-efficiency-round12-requirements.md) 优化流程继续剩余原生回测。AER24305原中断已恢复闭合，当前185原模型接入后推进AER244正常整格试点。状态读 [唯一进度投影](../reports/native-period-status.json)，原范围与全部金融/科学门见 [覆盖需求](all-lane-period-coverage-requirements.md)。本文件不复制进度数字或历史状态前缀。

Root本人执行、经济复核和typed对账；不开subagent，一个main，最多3个Python计算worker。采用固定spec与公共阶段入口，逐job原Gate和单writer不变。跨5组复用worker已通过工程A/B；当前正式AER每M仍是3个任务，尚未接入跨格常驻worker，不得冒称保持了该工程实验的复用粒度。原guard31及首格闭合规则保持，不能把研究worker伪装成无关项目进程，不能为留池跳过原guard。批处理必须保留每格六字段、角色/情景、完整NI、真Base及原科学判断；预检、复盘包和归档采用公共函数，避免逐格造脚本。

R12优先测PeriodFIRE，其次PeriodAER；股票、趋势和特殊执行模型分别按原合同和真实Base验证，不能以AER/FIRE普通账户覆盖全部模型。原零事件、whole dailyBase、来源和Gap等STOP保留，不为凑批去掉失败格，也不重跑已完成FSTA。

新流程按相同冻结输入做AB/BA/AB，完整NI/审计/所有账表/异常及PUBLIC财务载荷exact；工程闭合不得冒正式PUBLIC或新增完成格。正常首五固定基准和两个五样本窗口1.2倍阻断仍在原组执行。新版本不借换组重置计数。

本轮工程验收后先汇报实测方法、秒数、收益与局限；不能把组件提速宣称正式完整研究提速。用户已明确选择大产物全部直存NAS、仅优化NAS读写，不启用C/D盘磁盘scratch；Backtesting/imported75延后。旧方案完整原件见 [Git/NAS历史](history/pre-round12.references.json)。
