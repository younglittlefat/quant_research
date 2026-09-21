# Round8：代表验证原件归档补漏

`validate_delivery` 完成代表账户的 payload 归档后，才生成代表 receipt；外层 `record_validation` 原先只校验并登记引用，receipt 原字节与其引用的 `archive.json` 可能未进入 NAS。

提交 `75d7067` 只补 `session.record_validation`：取得已经验证过的 receipt，调用现有 `archive_evidence` 归档原 receipt 与七步全部 evidence_refs，成功后才保存 validation_ref。代表账户的原始表继续沿用已有 payload 归档，无嵌套扫描、额外账本或历史结果修改。

实际 native 代表链路新增两项测试：归档后将整个本地验证目录保全移走，receipt 及七步原件仍能逐 SHA 回读到不同目录，字节相同；若归档报错，中央 session 记录、版本与本地 session 文件均不更新。最终 session 组 18 项全过，4.85 秒。此前 runtime 补丁的 37 项测试属于其原源码快照，不与本组简单相加为新的完整通过数。

本补丁不补写旧结案结果；父任务单独核查五 lane 既有代表原件，并从保全目录补存实际缺失的原字节。源码/XML/计时和 NAS 异目录回读见 receipt.json。
