# 四条研究线日常回测切换

2026-12-06，本机趋势、FIRE、AER、红利的新回测使用 Rust 通用订单。环境为 `engineering`，构建 SHA-256 为 `1aff9757ee3587218c69430b5c61246c4badb96e9e01dbe07ec08840ffcd6d49`。无窗口 HTTP 服务及单个 worker 使用登录启动的计划任务，队列为 `qr_bt_eng_rust_four_lane_`，NAS 根为 `\\FNOS\backtesting_archive\quant_research\research\four-lane-rust`。默认安装由 `active-release-four-lane.txt` 定位。

## 默认客户端验收

下表记录首次切换。后续日常安装已升级至 `four-lane-rust-b48893cd80e2`，沿原队列运行。新构建的四线和旧回执验收见[升级实测](simplification-validation.md)。

安装 `four-lane-rust-1aff9757ee35` 复用已验收版本 `rust-complete-research-88f2c2f8cd8a` 的客户端库及原密钥文件。两项安装均须保留。日常服务使用独立的持久队列、计划目录和 NAS 根。

在无实例或版本覆盖的客户端从冻结样例重新形成、登记、提交，验签后与原签账表逐表对照。趋势检查费用与成交合同，FIRE、AER 走原现金流复盘，主动红利复算原评价。用相同试验身份重发均返回同一运行。

| 研究线 | 运行 ID | 定义 SHA-256 | 签名包 SHA-256 | 账户 | 账表 | 提交前形成至验签墙钟（秒） |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 趋势 | `2b00d10b25b64aa8a77224e8d7cac64a` | `5ed7884dd6c58c519cdaceab91ec5b93da76c0d4c6b2d216923e3605b93328ef` | `7d624ba6dd791dc7d157119998d4ed5110060479f5552252c32ec3f0206401fe` | 66 | 528 | 265.49 |
| FIRE | `32866c2b203046f4b8a6ddcb3e491984` | `a6c9a14fe334cfe2c44419f17615544ad7ed1e898623e43758bca5d7354ad0b1` | `386c17fbeb6d0c0e844a237c963ef1f9761f5a1994598eb9a35ba4df1e82b68f` | 26 | 260 | 135.68 |
| AER | `9385ddd372ae4ebeb902403b36699ead` | `680485a597102b25cd7e8105dc12911569f88da4e19fc21da0a11d19097ca3e7` | `0cb92b8a689d2578c56f22aba85456d4b53bac1d9a463ef51db07a0d0e5c6e45` | 9 | 45 | 30.05 |
| 红利 | `9a1cb9248e774bc2a035452ac141a4b1` | `c88eda58275719168298b41d96204a72baec8397f8de03837465eda29bc2f4d6` | `a06af740f60339a4d7f048cd2d089391e33829fabb388859e552855a45625218` | 12 | 96 | 37.71 |

113 个账户、929 张表通过对照。验收复用了冻结策略，未创建新的中央螺旋研究任务、发表业绩或变更实盘策略。活动任务的 `research run` 会校验任务并返回排队回执，随后由各线收集和交付。此次没有用新的中央研究轮次走到发表和结案。

## 旧服务与历史验签

切换时逐实例检查注册计划及队列，16 个四线独占的 Python 队列均无活动作业。已停用其 32 个 HTTP 和 worker 计划任务并核实原端口关闭。5 个混合队列的入口已按 lane 限制 Python 新计算，3 个在运行的共享入口均实测拒绝提交四线计划并成功返回旧运行。另 2 个共享入口原为停止状态，已更新启动动作。其他研究线继续使用其原服务。

下表按旧运行 ID 用仓库客户端 `verify --tables` 读取，签名包摘要与停机前逐一核对。历史原件、安装、公钥、原输入及中央交付引用沿用原位置。

| 原实例 | 旧运行 ID | 原签名包 SHA-256 | 账户 | 账表 |
| --- | --- | --- | ---: | ---: |
| aer-study | `00031cd659a9470a8fefb03358627eca` | `b07733141e9e7251b205bc795c90707fdcdc9806bb9996cc14ad35a3e7e4b6b7` | 15 | 105 |
| fire-reserves | `0092068269664888b4ca328af8921e95` | `686ac5841274838a98f71f9dd7ad5ba48cc4d3abe96799c15130dbd5e2ed21b7` | 21 | 210 |
| dividend-cost | `298d88a2eaa7420a97892f9164f0e52d` | `1bd7e8cd3525efd4841988e981dac6246e36db09c7bb1b3d053f29497441ae2d` | 352 | 3168 |
| salvage | `08d06926cfc84631a2921daf0969e1ee` | `547b1420b101663b4d14da107633fc51cb71094ed2bbc9b5df96576e30013570` | 24 | 192 |

历史带签回执沿原安装验签；原来只有中央结果的策略按该次交付的 `result_ref` 读取。表中 `dividend-cost` 是队列名称，本机历史查询显式设置 `QR_BACKTEST_RELEASE_NAME=live-cost-dividend-same-20261204-a46dcd1`。其他三项可用表内实例名。未适配通用订单的旧策略可以查账，修改定义或期间后重新计算时需要订单适配。[操作说明](../../ops/backtest_service/README.md#四线日常研究)

回归入口为 `tests/test_four_lane_cutover.py`、`tests/test_backtest_service.py` 和四线逐表脚本。首次连续性测试发现新调度模块未登记到运行时清单，已登记并核对原金融检查摘要。子进程测试按合同固定 `PYTHONHASHSEED=0` 后通过。仅限 PowerShell 7 和显式 MySQL 夹具的测试按环境跳过；实际切换使用 Windows PowerShell、本机 MySQL 连接与 NAS 归档完成验签。
