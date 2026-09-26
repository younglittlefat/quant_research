# 预筛原件脚本引用字段勘误

01的pre-return-no-difference.json里original_probe_ref实际指向随后复核目标的probe_remaining.py，字段名容易误读为首次失败脚本。首次assert diff>1e-6触发位于原probe.py；两份代码原字节保留，[本回执](receipts/probe-reference-correction.json)分别绑定正确SHA。目标最大差0、无候选账户和不计N的结论不变，未重放账户。首次错误的单独时间戳未记录，不补造。
