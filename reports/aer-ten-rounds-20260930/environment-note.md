# 启动环境检查与更正

父任务最初将 ultralytics 工作区的 CV 环境要求沿用到量化任务。在 `mxd_yolo3` 的 Python 3.9.21 下，sys/cv2 和中央 handoff 可运行，但两份定向测试因缺少 pyarrow 发行元数据失败：10 failed、1 error、1 skipped；失败发生在测试 fixture 的 environment_identity，不是经济策略回测。已通知子代理暂停经济账户，没有修改中央科学合同或升级共享 CV 环境。

量化项目 pyproject.toml 要求 Python >=3.10，中央冻结执行环境为 Python 3.10.19、numpy 2.2.6、pandas 2.3.3、pyarrow 25.0.1、scipy 1.15.3。实测 `D:/git/quant-research/.venv/Scripts/python.exe` 的 environment_identity 与中央冻结环境完全相同，preflight passed。后续由 `conda run -n mxd_yolo3` 启动该既有研究解释器，PYTHONPATH 显式指向实际工作区。

更正后相同定向集合 test_round_delivery_aer.py、test_round9_numbering.py：11 passed、1 skipped，原始输出见 [baseline-tests.txt](receipts/baseline-tests.txt)。跳过项按现有测试条件保留，不记为通过。CV 环境和经济合同均未改动；研究任务及总时钟没有重新开启。子任务等待由子任务记录，父初始读取及排查未记录的时长不补估。
