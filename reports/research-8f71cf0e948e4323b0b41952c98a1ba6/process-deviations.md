# FIRE77 过程错误与边界

来源/历史读取在目标和收益前发生如下更正，原件保持：

- sources初稿调用FIRE75 load()隐式寻找本轮不存在的source-frame-v2，发生FileNotFound；sources-draft-v1.py与当次真实stdout/stderr保留。改为本轮native/raw quote pivot核close/volume和amount×1000，source-frame-v3及后来的v4显式读取。
- source_audit字段统计键被st中的fields覆盖，TypeError在显示租入覆盖后发生；source_audit-draft-v1.py与当次日志保留，field_stats分列。租入原方向实际每形成0—5行，零目标/零候选账户时撤回，不填缺值0，不计N。修正审计v1原件及替代FV审计v2共存。
- invest_loss旧substring在HTML先匹配uncon_invest_loss；source-semantics77.json及旧stdout保留。source_supplement精确HTML表首格匹配，source-semantics77-v2使用正确投资损失原行。原字段数学符号不改变，没有收益后更正账户。
- draft-v1误写FIRE71 payroll/tax背景，实际相关原件为FIRE58-04。v2修正并实际阅读全文；原draft-v1保持。study-draft-v1模板将02—05混写工业comp_type1/非金融，本轮实际仅02/03为cash76工业1、02—04按实际行业范围，04未请求comp_type、05是支付向量。study当前元数据修正，本轮detail绑定input-detail-v1，旧FIRE76 detail仅上游证据。
- evidence_before_targets首次run.ps1传入裸文件名，Python在工作区根未找到脚本而退出2；当次真实20261003-045634-7571 stdout/stderr保留，随后传入实际工具路径成功，未形成目标/收益。始终使用指定D:/git/quant-research/.venv/Scripts/python.exe -B；其报错显示底层解释器路径不表示改用新环境。
- 几次只读工具查找使用Windows通配目录或猜测不存在的脚本名/错误文件目录，工具报路径错误；这些早期交互tool输出并未从起点持久截获，无法把事后重建当原stdout，日志归因及耗时保持未知。

父指出02精确零平台在多数形成足以十股，主分同分代码无经济优先含义，低毛规模gross强控需完整五情景保留；01边际尾频率、线性分位算法/严格不等与最终peer共同池必须明示；03双年零业务排除动机收益前明示；04含VAT/旧源时点及comp_type未知；05旧方法为_quarter_names、mean二级同分影响与跨年互补分列。完整草案和源码在目标前吸收这些反馈。父现金单位反馈明确10%是当时NAV目标，不能称固定8万+2万。

原FIRE76零估值数量/日期不沿用，本轮正数量持股即占槽，所有新账户按原始订单、持仓、行动和官方来源实际核验；不删股、加回或修改冻结账寻优。旧SHA缺证、当前MySQL投影及NAS原件分别列，当前投影不代表历史字节完整恢复。failed_spans=0至多是已记录事件状态，绝不表示没有上述错误。所有阶段按实际起止保留，不回填未知开始/耗时，不重置根时钟。

首项账户后的解释更正：原judgment/review将全共同池leave-one-out中位数peer池误写“行业中性未做残差”，父核指出实际未作行业中性化。原版完整中央经济review/delivery登记后保留，关联explanation-correction、judgment-v2/review-v2/economic-review-v2明确全共同池、非行业中性、未做残差；行业最多两股约束仅在最终选股，不能冒充peer中性。冻结代码、目标、账户及数值不变，未重跑。首项原登记尾部task_progress耗时包含在实际进程日志；first-review阶段结束在登记已成后、进度尾部尚读中央时，随后等待阶段包含只读更正工作，阶段名不假定全部纯等待。

报告准备中apply_patch曾因同路径删除/添加组合被工具拒绝，未改变文件；原汇总模板随后另存summary-initial-template.py，本轮汇总另写，未改父目录。
