# FIRE59 实现框架（收益前；尚未运行目标或账户）

工作区 `D:/git/quant-research-fire-ten-20261001-b-01`。主实现将写在 `tools/research/research-b5a04c47f3e54551abb98245e3d6d0d1/study.py`，引用已冻结的 FIRE55 基础适配器和 FIRE58 收入准入/补位函数，不更改原脚本。正式草案为 `reports/research-b5a04c47f3e54551abb98245e3d6d0d1/plan-draft-v4.md`；父核后复制为 `plan.md` 并把该文、实现、源帧及全部历史搜索/来源审计 SHA 在收益前 `designs.json` 冻结。

1. `features()` 验证 `source-frame-financing.parquet` SHA，只取原194源日中的每12日、共17个60会话形成日。按 `max(ann_date,f_ann_date)` 后下一交易日可用和550日年龄掩码计算02—05候选与同池控制。02为客户收款扣四类列示付款/客户收款、旧两类付款/同分母、CFO/同分母；03为(CFO−购建)/混合分配与利息实付、(CFO−购建)/资产、−混合实付/资产；04为−min(借款实收,综合偿债实付)/资产、两个单边各/资产；05为CFO/(CFO+收回投资总现金)、CFO/资产、−收回投资/资产。缺失一律排除，`inf` 置缺，不做填0。
2. `income_sleeve(day,role)` 复用FIRE58-01形成日前准入与补位，固定每期十股及其收入/价格袖标签。取已实际支付365日每股现金/形成日原价，算两个袖平均历史已付率。候选收入袖预算 `min(0.5*(0.5+0.25*(yI-yP)/(yI+yP)),0.075*nI)`；等权控制每股5%；固定超配参照 `min(0.30,0.075*nI)`；反向诊断变号。两袖各等权，每股最多7.5%，国债35%/15%。记录现金每股分子、价格分母、两袖强度、预算、上限约束及同名单证明；确认候选预算在不同形成期实际变化。
3. `adapter().targets(key,direction)` 使用原生 `stocks.targets` 生成非01同池选择，再把股票总目标从旧75%缩至50%，两国债补至35%/15%；01使用同一FIRE58名单及上项预算。缓存每个角色，记录形成日状态。真实部署Base来自原适配器，不复制研究资产配置。
4. `freeze()` 在任何目标/收益前写 `designs.json`；`prepare()` 运行原生preflight和 `prepare_check`，检验17期、有效源时点、同池、同名单、资金权重、目标差异和容量。保存 `target-preflight.json` 与 `feasibility.json`。若源或实施有误，留原失败并修正受影响路径；不看收益调公式。
5. `representative()` 沿用FIRE58七步交付验证的独立2019短窗Base样本；随后 `execute(limit=1)` 运行第一项完整原生比较，立即经济复盘，再依次余四项。每项普通、双费、T+2、提款、双费提款及负控与真实Base；原生账户、资格、统计和独立参考引用留在session，五项逐项100%经济复盘后才 closeout。

已有来源脚本 `capture_financing.py`、`source_audit.py`、`financing_pool_audit.py` 和原始/续抓manifest不覆盖。当前只有来源审计及历史搜索，没有生成候选目标或读取本轮账户收益；此框架不代替冻结代码。
