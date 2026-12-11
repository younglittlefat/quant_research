"""FIRE71-04 frozen definition judged against existing original books."""
from common import REPORT,OUT
from quant_research.adapters.storage import read_json,write_json
s=read_json(OUT/'analysis/FIRE71-04/source-diagnostic.json')['records']
counts={'selected_repeated_formation_rows':len(s),'raw_quantized_candidate_positive':sum(z['candidate_raw']>0 for z in s),'raw_quantized_candidate_zero':sum(z['candidate_raw']==0 for z in s),'raw_quantized_candidate_negative':sum(z['candidate_raw']<0 for z in s)}
assert counts['raw_quantized_candidate_positive']==len(s)==150
write_json(OUT/'analysis/FIRE71-04/selected-source-counts.json',counts)
write_json(REPORT/'candidates/FIRE71-04/judgment.json',{
 'mechanism':'同日流通市值/总市值比的120会话端点变化取负，候选独立粗化原始差，两个水平控制各独立粗化原始水平，extra独立粗化原始总股数相对变化，均1e-5且零组留池；不是先粗化水平再相减。实际源SQL两市值同日同单位万元，两个raw close端点逐值一致，用总市值/价格恢复总股数。所有150个重复形成选中记录的候选粗化原值为正（占比下降），不是末位浮点零值排到前列；它不等于150个独立供给事件。形成日和准确120会话端点已冻结，不把年度available_at冒充行情最晚可得日。',
 'findings':'普通净盈利27229.30元是两国债67435.68元覆盖股票净损40206.38元，不能归于占比下降。001267正36874.11、000657正27200.46与603185负16801.97并存，绝对股票贡献前五占17.03%。相对负过去占比父净差-34035.18元，成本节省-1232.86元，固定账簿毛加回差-32802.32元，落后主要在实际组合而非成本。候选/父平均股票38.207%/38.653%、现金4.405%/4.097%，投放略低但并无大规模闲置救回理由。',
 'risk':'候选五情景都低于当前占比、过去占比、总股数变化三控及Base；普通波动10.008%高于当前8.154%与过去8.061%，回撤19.147%比两水平控13.529%更差，也高于总股数控16.432%。全期四年度均低于Base，2024差-29.940pp。前两形成共同已实付率暖机共121会话，净损47847.63元；新规则自2022-07-07起848会话，普通年化2.281%仍低于当前4.439%、过去3.277%、总股数2.989%、Base18.353%，回撤18.662%仍输三控。T+2自其自身真实执行日对齐847会话；原账户切片不是新cohort。',
 'controls':'全期普通候选0.701%、负当前占比2.558%、负过去占比1.558%、负总股数变化1.311%，reverse-0.926%；高于反向只说明本方向在本窗局部符号关系，三强控失败。普通/双费提款含已付财富1007498.35/995655.97元，均低于三控；净实付覆盖16.583%低于当前29.197%、过去27.781%、总股数18.803%及Base71.264%。原生提款复利年化0.552%/0.223%不等同末财富盈亏；现金桥与已付金额164864.32元分列。候选、两个水平控、总股数控及Base各普通/双费原生flag与固定8万元观察皆0日；候选最低现金88875.80/87351.07元且强卖0/0，总股数控普通仍2次强卖而双费0次，不能以0flag声称全组无需卖资产。',
 'decision':'关闭当前流通占比下降的精确端点变化实现，不晋级；相对reverse的局部符号线索不能补足直接强控、财富和风险失败。',
 'unresolved':'流通占比变化可以来自总股本、送转、分子或分母分类变化；总股数恢复也含公司行动，不能直接叫自由流通股、可交易供给扩张、解禁或净融资。现有来源没有逐事件股本/股份类别实证。',
 'minimum_evidence':'同日价格在占比代数约掉，准确raw close只用于直接总股数变化控制。三直接控制、共同暖机对齐、固定账簿成本毛加回及实际投放检查已完成，均不能救回；没有收益后改精度、筛非零组或改变分母。重开须有新可追溯股本/股份类别事件证据，先冻结供给层级控制，在未暴露窗口按原资格确认。'
})
print('04 original-book judgment prepared',flush=True)
