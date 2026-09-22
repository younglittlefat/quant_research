# 结案归档更正：已有回测重跑 0 次

五个候选和全部经济复盘已完成，五个 trial 归档包均已异目录恢复并逐成员验证 SHA。首次结案脚本把正在重定向写入的 closeout-driver.log 纳入固定证据；close_session 随后向该日志写入进度，引用校验拒绝了变化的本地文件。脚本同时收集了可变的 session.json；本次恢复只纳入其静态副本，实时会话和当前日志均排除。这是一次性归档脚本错误，公共校验正常挡住了不一致，没有改变策略、账户或统计资格。

原 close.py、已关闭的失败日志、五项即时复盘及最终复盘全部保留。README.md 已被中央经济复盘按 SHA 引用，因此不改旧字节，由本补充说明关联更正。恢复脚本 finish_recovery.py 只复核现有交付并完成 NAS 结案；新增回测、账户重跑均为 0。

- 原 README：`D:\git\quant-research-r9-trend\reports\research-6c320a7c9b2b4f03bdc3d98910b94809\README.md`，SHA `d9a25206ccceb3cfe47fc6bd38242d69b8779a6d822840c7799ca55007d5fd07`。
- 原脚本：`D:\git\quant-research-r9-trend\tools\research\research-6c320a7c9b2b4f03bdc3d98910b94809\close.py`，SHA `5cf1c146f0f560896adbaecdee2a427d81208c8a5fcf08071688b700c0607512`。
- 原失败日志：`D:\git\quant-research-r9-trend\artifacts\research-sessions\research-6c320a7c9b2b4f03bdc3d98910b94809\closeout-driver.log`，SHA `63cc6792f4d83531127f0e34842dd11bc457cc4351a495116a5290959b0518fc`。
- 静态会话快照：`D:\git\quant-research-r9-trend\artifacts\research-sessions\research-6c320a7c9b2b4f03bdc3d98910b94809\session-before-closeout-recovery.json`，SHA `aa05d7646a92135ae2413de2332ac6cdae94ad7c59230b9fc96f025e7af8a0c3`。
