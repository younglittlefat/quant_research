# FIRE64 结案后不可覆写补注

本补注形成于中央任务完成及原三树NAS归档之后，作为追加证据，不改写原冻结方案、收益、原closeout或原归档回执。原始失败与完整重试日志均保留在 `artifacts/research-sessions/research-2bd52b8318e448178f6e8c7e0e50edbe/`，补注与三份最终日志另行注册NAS对象并逐份SHA回读；回执见 `receipts/postclose-evidence.json`。

首次 `finalize.py close` 执行在注册证据前失败：构建不可变引用时误纳入仍在写入的 `close.stdout-stderr.txt`，`verify_ref` 报 `central_storage: local evidence missing or changed`。失败日志保持1808字节原件，另复制到 `bootstrap/close-v1-failed.stdout-stderr.txt`，两份SHA256同为 `9bed8a000a45c21a9f06b18a61e77c69bc8c27ee20bee5c6a58863aa7f0aecf5`。检查后中央session仍为active，无lease/pending。只修 `finalize.py` 中不可变引用的动态close日志排除条件，未更动冻结策略、已运行账户、比较或复盘。

重试 `finalize.py close` 成功，完整 `close-v2.stdout-stderr.txt` 为2880字节，SHA256 `1b58bc4f52f8fd853acfa2792d44171fa1a909774b9478b368729ad000092838`；13,778条证据引用stage/register/readback全部完成，中央task状态completed。其后 `finalize.py archive` 成功，完整 `archive.stdout-stderr.txt` 为217字节，SHA256 `321593cb928fbdc9367d868bbfe8c312b74f8a49757d229b340a01a723d9bfe8`；原三树包异目录回读1043/34/7文件、105角色/85物理账户、代表账户1份通过。原归档在archive命令仍写stdout时冻结artifact树，因此archive日志的最终字节以本次**追加NAS对象回读**为准，不以原artifact树内该进行中日志为准。

首次失败的原日志、成功close日志及archive日志的原路径与SHA均列在追加回执，NAS解析原件逐份做SHA核对；该追加不重做经济回测，也不重跑中央closeout。
