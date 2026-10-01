# FIRE57-01 已登记经济复盘的来源计量补注

本补注保留原`review.md`与中央经济复盘，不重新生成账户。原复盘中35个旧收入名单位置被剔除，按冻结来源帧、旧/新形成日和原续存判断复核：7个在当期来源帧没有行，10个在两次形成之间有本期或上期收入信息变为可见，18个没有新变为可见的收入信息。它们不是35次新的利润率恶化，也不是35笔成交。

3个旧名字在被续存判定剔除后仍进入当期收入袖：
- 2022-04-07 603301.SH；全池fallback=True；分类=new_income_visible_since_prior_formation。
- 2022-07-06 603920.SH；全池fallback=False；分类=new_income_visible_since_prior_formation。
- 2023-07-03 002270.SZ；全池fallback=False；分类=new_income_visible_since_prior_formation。

原因在于新付款挑战者准入仍可重新包含旧名字，且2022-04-07的合法收入池不足五名时会回退全源池。因此门只约束旧名单的直接续存路径，不能宣称严格排除所有不合财务条件的目标。原生账户、实际经济劣于主控制的结论和原资格失败不变。

[诊断原始行](D:/git/quant-research-fire-ten-20261001-09/artifacts/research-sessions/research-1794955741af479ebd122f6c96d10f39/analysis/FIRE57-01/retention-source-diagnostic.json) SHA `4a95b1bf36566875155c13bc3e9e92fb20cfe706806cf29cc6f6ed0ade0f79f4`。
