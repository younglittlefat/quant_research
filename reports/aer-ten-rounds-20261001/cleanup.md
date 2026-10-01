# 本次十轮临时产物保全

每轮均在父原账验收、有效内容合main、NAS归档及异目录回读通过后，整体搬移独立工作区。研究产物删除数为0，Git只撤销已迁离工作区的失效登记；D盘保留供用户自行处理。主仓库、NAS长期原件、共享来源和D:/git/quant-research-r3-acceptance历史依赖不属于清理范围。

|轮次|原工作区|保全路径|证据|
|---|---|---|---|
|1 / AER235|D:\git\quant-research-aer-ten-20261001-01|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-01|[前后核验](receipts/round-01/retirement.json)|
|2 / AER236|D:\git\quant-research-aer-ten-20261001-02|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-02|[前后核验](receipts/round-02/retirement.json)|
|3 / AER237|D:\git\quant-research-aer-ten-20261001-03|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-03|[前后核验](receipts/round-03/retirement.json)|
|4 / AER238|D:\git\quant-research-aer-ten-20261001-04|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-04|[前后核验](receipts/round-04/retirement.json)|
|5 / AER239|D:\git\quant-research-aer-ten-20261001-05|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-05|[前后核验](receipts/round-05/retirement.json)|
|6 / AER240|D:\git\quant-research-aer-ten-20261001-06|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-06|[前后核验](receipts/round-06/retirement.json)|
|7 / AER241|D:\git\quant-research-aer-ten-20261001-07|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-07|[前后核验](receipts/round-07/retirement.json)|
|8 / AER242|D:\git\quant-research-aer-ten-20261001-08|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-08|[前后核验](receipts/round-08/retirement.json)|
|9 / AER243|D:\git\quant-research-aer-ten-20261001-09|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-09|[前后核验](receipts/round-09/retirement.json)|
|10 / AER244|D:\git\quant-research-aer-ten-20261001-10|D:\quant-research-cleanup\20261001\aer-ten-rounds\quant-research-aer-ten-20261001-10|[前后核验](receipts/round-10/retirement.json)|

父报告、工具与入口文件另存D:/quant-research-cleanup/20261001/aer-ten-rounds/parent-payload，并有NAS恢复的parent-readback。最终协调时钟封存后，父artifacts/aer-ten-rounds-20261001整体保全到同一根目录的parent-artifacts；实际搬移结果、普通文件SHA和不跟随链接的目录清单以[最终清理回执](housekeeping.json)为准。

各轮pytest实际命令与私有basetemp见逐轮qa-evidence.json；旧失败脚本、未使用草稿和原账随整目录保全。主库共享.pytest_cache早于本批存在，没有视为本批独占产物；未移动共享Temp、其他lane工作区或长期数据。不把上一批2026-09-30的外置pytest目录清理误记为本批操作。
