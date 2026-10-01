# 本批十轮研究接续入口

最新验收状态：第9/10轮AER243已完成、父原账验收通过、合main并整体保全。当前严格前驱为 research-d3d9395c5cd140eb8cfba68941b49a0e；下一全新代理为第10/10轮，工作区 D:/git/quant-research-aer-ten-20261001-10、分支 codex/aer-ten-20261001-10，从接续时main实际HEAD创建，中央预期AER244但须正式领取。累计中央N/M/R=45/46/46，48有账正式尝试、425正式角色路径，无合格替代；余1轮未验收。第9轮七次尝试、04失败/修复及历史分类更正、06零账户预筛、07参数修订与QA见README第9节。下文是早先阻塞/恢复时点的保留说明，不据旧状态重做已验收九轮。

恢复说明：用户随后明确要求继续完成剩余6轮；新一次派发已成功创建全新 `/root/oct01_aer_round05`（gpt-6-sol/xhigh），保持原代理与工作区安排，无须复用代理或另建接续任务。当前父验收仍为4/10，第5轮工作区从main 7baa9c0a396e4669ebaa64287214343f37116914建立。见[恢复回执](receipts/round-05-dispatch-resumed.json)。下文首段保留此前阻塞时点的历史记录；其中“待用户选择／未开始”不代表恢复后的当前状态。

本批2026-10-01十轮尚未全部完成：前4轮AER235–238已验收、合main、原worktree整体保全，剩余第5–10轮共6轮未开始。创建第5位全新代理两次均返回代理线程数量上限；没有领取AER239 task、创建第5工作区或新增账户。错误原文及当前安排见[派发回执](receipts/round-05-dispatch-limit.json)。接续方式待用户选择，不能自行把复用代理说成全新代理。

## 已完成及必须保持的范围

当前已验收主干提交4a8e822cb1ac3486880a31a2e8148b3445705e71，主库D:/git/quant-research。后续从接续时main的实际HEAD建立新分支，先确认包含该提交。本批报告入口[README](README.md)，父回执在receipts/round-01至round-04，各子报告已合入reports/<run>。20完整不同候选、21次有账户的正式比较尝试、184条正式角色路径已验收；第2轮补充参照6新账户及12旧角色读取另列，不计N/M/R。没有正式替代、新认证Base或生产变更。

严格前驱是completed research-030dcc16d5c24af19113c098cff714ab（AER238，中央revision 10e86511035b5839f8dddb941fe6dfa042a9ca9299d656583c9a98c8f87cd481）。下一轮预期239，须实际领取，不能自填或continue已结案task。AER238五候选均未过原门，正式N/M/R=5/5/5、45新角色计算/0复用/33唯一ID；额外代表账户1新算。总时钟3083.896秒有效，1个reading阶段未闭合，未覆盖1835.171秒保持历史未知，不能补造。

原“每轮全新gpt-6-sol/xhigh代理、新worktree、严格串行、父只读审计后合并保全”的安排未被改变。读主库AGENTS.md、.agents/skills/continuous-lane-research/SKILL.md及tools/research/aer-ten-rounds-20261001/agent-brief.md获取完整合同、历史教训和环境约定。不要再次运行前四轮或父accept/retire。第5轮规划工作区D:/git/quant-research-aer-ten-20261001-05、分支codex/aer-ten-20261001-05；后续编号至10。每轮>=5不同完整候选、所有已回测项100%六项复盘，普通/20bps/T+2及50000本金/真实Base/44资产/原科学门不变。已暴露609日不是OOS。

所有脚本测试使用D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3 D:/git/quant-research/.venv/Scripts/python.exe -B ...，PYTHONPATH为实际执行worktree/src、UTF8及PYTHONDONTWRITEBYTECODE=1；不换环境、不装包、不改中央runtime。每次pytest使用唯一未存在的session artifacts basetemp与-p no:cacheprovider。父可复用已核公共基线，只有必要变化才新增验证。

## 后六轮父验收及最终收口

每个新子代理完成closeout、仅提交本run reports/tools并停止写入后，父先审README/全部复盘/QA/clock/提交范围，运行tools/research/aer-ten-rounds-20261001/parent.py accept --sequence N --run-id RUN --previous PREV，确认中央完成、前驱链、原生账户、v2双期摘要与NAS引用。此时原worktree须存在。合并后写同目录merge.json及QA/异常事实回执；可参考前四轮和父artifacts中的一次性执行脚本，但不得机械沿用旧ID/计数/路径。

再运行parent.py retire --phase before，目标固定为D:/quant-research-cleanup/20261001/aer-ten-rounds/quant-research-aer-ten-20261001-NN。核绝对原路径、目的父目录、目的不存在后，PowerShell Move-Item整目录保全；只prune dry-run中唯一相应失效worktree登记，随后--phase after复核。所有原件/临时脚本保留，不删除，主库与NAS及R3历史依赖保持。其他FIRE等lane工作区属于独立任务，不触碰。将本轮父汇总/回执按SHA归档并提交，main干净后才派下一位。前四轮均已保全，不重复移动。

全部10轮完成后运行overview.py导出三情景比较总表及第2轮补充参照独立附表；finish.py核十轮真实completed/revision/前驱/串行时钟、十个不同代理与工作区、原件/NAS、生产调度SHA及无残留AER批次worktree，然后封存现有父协调时钟。若用户明确批准改变代理安排，先把该决定持久记录，并只针对相应完成验证做有依据调整，不能伪造十位全新代理。

父时钟仍是主库artifacts/aer-ten-rounds-20261001/timing.jsonl及receipts/setup.json中的原span，接续不得重开时钟。最终按既有流程保全父artifacts/cache到D盘并记录哈希清单；根目录共享.pytest_cache早于本批，曾被本批测试更新，不能当作本批独占删除。正式报告/工具及AGENTS/docs入口变更前保全旧字节并归档。最终报告单列失败、修复、更正、计时缺口、测试跳过与未完成项，不能提前生成10轮completed回执。
