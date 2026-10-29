# 后台研究任务的无窗口启动

2026-10-29 起，用户要求后台研究任务不得弹出或闪现终端窗口。主计算和资源采样已接入无窗口启动，并通过隔离模拟任务验证；不要直接把 `pwsh.exe`、`powershell.exe` 或 `cmd.exe` 注册为交互式计划任务的执行程序，也不要只依赖 `-WindowStyle Hidden`。

主计算继续使用 `tools/start_native_owner.ps1`，调用方式不变。新任务会冻结无窗口启动器及 `pythonw.exe` 的引用和哈希，原有 owner PID、启动回执、退出状态及其标准输出／错误日志继续保留。

资源采样必须使用下列入口，传入原先使用的采样脚本、批次前缀和全新 NAS 输出目录：

```powershell
& .\tools\start_native_resource.ps1 -SamplerPath $sampler -BatchPrefix $batchPrefix -OutputRoot $resourceOutput
```

返回 JSON 中的 `task_name`、`sampler_sha256`、`utc` 可按既有流程保存为启动记录。该入口在 `$resourceOutput-task-launch` 中保存冻结启动器及 `scheduled-launcher.stdout.log`、`scheduled-launcher.stderr.log`，不预先创建采样器自身的输出目录。

其他必须通过计划任务启动的后台命令，使用 `tools/start_hidden_task.ps1`：先把 `tools/hidden_task_runner.py` 复制到该任务独立的控制目录，计算 SHA-256，然后把冻结文件路径和哈希分别传给 `-RunnerPath` 和 `-RunnerSha256`。执行程序及参数分别作为 `-Executable` 和字符串数组 `-ArgumentList` 传入。任务注册保持现有交互式用户身份，不使用无法访问 NAS 的 S4U 登录。

启动器将 PowerShell 作为无窗口进程运行，并等待它结束、传递退出码。计划任务被停止时，启动器及其直接启动的 PowerShell 会结束，已独立启动的 owner 可继续运行；不要把计划任务停止等同于 owner 已结束，仍须按既有 PID／出生时间与回执检查。已在运行的旧任务不会被本次改动重启或接管。
