# 原生执行与Round12优化方案

用户已授权用 [Round12](research-efficiency-round12-requirements.md) 优化流程继续剩余原生回测；当前先核查AER24305中断及完成原技术/性能门接入。状态读 [唯一进度投影](../reports/native-period-status.json)，原范围与全部金融/科学门见 [覆盖需求](all-lane-period-coverage-requirements.md)。本文件不复制进度数字或历史状态前缀。

Root本人执行、经济复核和typed对账；不开subagent，一个main，最多3个Python计算worker。固定spec/同一批入口复用worker，逐job原Gate和单writer不变。批处理必须保留每格六字段、角色/情景、完整NI、真Base及原科学判断；预检、复盘包和归档采用公共函数，避免逐格造脚本。

R12优先测PeriodFIRE，其次PeriodAER；股票、趋势和特殊执行模型分别按原合同和真实Base验证，不能以AER/FIRE普通账户覆盖全部模型。原零事件、whole dailyBase、来源和Gap等STOP保留，不为凑批去掉失败格，也不重跑已完成FSTA。

新流程按相同冻结输入做AB/BA/AB，完整NI/审计/所有账表/异常及PUBLIC财务载荷exact；工程闭合不得冒正式PUBLIC或新增完成格。正常首五固定基准和两个五样本窗口1.2倍阻断仍在原组执行。新版本不借换组重置计数。

本轮工程验收后先汇报实测方法、秒数、收益与局限；不能把组件提速宣称正式完整研究提速。用户已明确选择大产物全部直存NAS、仅优化NAS读写，不启用C/D盘磁盘scratch；Backtesting/imported75延后。旧方案完整原件见 [Git/NAS历史](history/pre-round12.references.json)。
