# 本次十轮临时产物保全

所有搬移均发生在父验收、有效内容合main、NAS归档及异目录回读之后。没有直接删除研究产物；Git仅清理已迁离worktree的失效登记。回执files_deleted=0指研究产物，D盘内容留给用户自行删除。长期原件、主仓库和D:/git/quant-research-r3-acceptance不属于本次清理。

|轮次|原工作区|保全路径|证据|
|---|---|---|---|
|1 / AER225|D:\git\quant-research-aer-ten-20260930-01|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-01|[前后核验](receipts/round-01/retirement.json)|
|2 / AER226|D:\git\quant-research-aer-ten-20260930-02|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-02|[前后核验](receipts/round-02/retirement.json)|
|3 / AER227|D:\git\quant-research-aer-ten-20260930-03|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-03|[前后核验](receipts/round-03/retirement.json)|
|4 / AER228|D:\git\quant-research-aer-ten-20260930-04|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-04|[前后核验](receipts/round-04/retirement.json)|
|5 / AER229|D:\git\quant-research-aer-ten-20260930-05|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-05|[前后核验](receipts/round-05/retirement.json)|
|6 / AER230|D:\git\quant-research-aer-ten-20260930-06|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-06|[前后核验](receipts/round-06/retirement.json)|
|7 / AER231|D:\git\quant-research-aer-ten-20260930-07|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-07|[前后核验](receipts/round-07/retirement.json)|
|8 / AER232|D:\git\quant-research-aer-ten-20260930-08|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-08|[前后核验](receipts/round-08/retirement.json)|
|9 / AER233|D:\git\quant-research-aer-ten-20260930-09|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-09|[前后核验](receipts/round-09/retirement.json)|
|10 / AER234|D:\git\quant-research-aer-ten-20260930-10|D:\quant-research-cleanup\20260930\aer-ten-rounds\quant-research-aer-ten-20260930-10|[前后核验](receipts/round-10/retirement.json)|

父报告/工具及入口文件另存D:/quant-research-cleanup/20260930/aer-ten-rounds/parent-payload，并有NAS恢复的parent-readback。最终协调时钟封存后，父artifacts/aer-ten-rounds-20260930整体移至同保全根的parent-artifacts；每份普通文件的前后SHA与不跟随链接的目录清单见[最终搬移回执](housekeeping.json)。

两次系统pytest临时文件已单独逐SHA保全：第1轮413文件到round-01-pytest-18，第8轮149文件到round-08-pytest-19。C盘原pytest-18和pytest-19各保留8个无数据的目录别名，未动共享pytest-current或其他Temp；各自目标/属性及原始清单在D盘和[第1轮](receipts/round-01/external-pytest-preservation.json)、[第8轮](receipts/round-08/external-pytest-preservation.json)回执中。不能称C盘零残留。后续pytest均要求每次显式私有唯一basetemp。

旧失败脚本、未使用草稿、原账户和回读副本随各自目录保全；主干只提交本轮有效报告、研究工具和父回执。已冻结的大审计原件保持，不因压缩报告改写；NAS中的内容哈希对象和正式MySQL状态保持。
