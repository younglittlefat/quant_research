from common import *
import re,json
path=REPORT/'plan-draft-v1.md';text=path.read_text(encoding='utf8').replace(r'\n','\n')
text=text.replace('草案v1','草案v2')
text=text.replace('完整44列63日十进制收益协方差逐形成日计算Base预测方差，候选及每个必要控制独立只向下封顶','完整44列63日十进制收益协方差逐形成日计算Base预测方差，配置完成后候选及每个必要控制独立只向下缩放到风险上限')
text=text.replace('1. CN/RED内部虚拟持有漂移，20会话重置（配置实施改进）。','1. CN/RED内部虚拟持有漂移，20会话重置（配置实施改进）。')
old='首次风险ready形成日各半；随后内部份额按已观测经济总收益递推并归一化，每20个官方会话从首次ready起按固定原点重置各半；来源回退日不重置、仍按已知完整收益更新状态，若缺收益则保留并在下一共同ready重新各半，记录实际状态。'
new='首次共同ready形成日t0初始化各半，当日不再乘收益。此后重置日固定为t0官方会话位置+20k，不随缺口漂移；ready且到原定重置日直接各半，不二次更新。其他ready日只有当日CN/RED总收益均finite、>-1且observed为真时才将内部权重乘(1+r)再归一化。fallback日若两腿当天真实observed且finite、>-1、又未需重初始化，则继续更新内部代理；任一缺源不消费填充值，置需重新初始化标记。原定重置日落在fallback也置该标记。下次共同ready先各半并清标记、当日不再乘收益，未来重置日仍按原t0+20k。'
assert old in text;text=text.replace(old,new)
old='首次共同ready及此后每20官方会话更新选股，持有期间仍每日原Cov63复核；'
new='六行业总收益std(ddof=1)任一非有限或<=1e-28，63日日内raw_open/close任一非有限或<=0时，所有研究角色共同Base。首次共同ready t0排序；原t0官方会话位置+20k固定更新选股，原日程不因fallback漂移。fallback期间保留旧名单，若原定更新日fallback则置待更新标记，下次共同ready立即按当日合法完整63日排序并清标记，未来仍沿原t0+20k；持有期间仍每日原Cov63复核；'
assert old in text;text=text.replace(old,new)
start=text.index('4. 股市坏日商品价格对冲选择');end=text.index('\n\n5. ',start)
text=text[:start]+'''4. 股市坏日组合下行损失驱动商品对冲选择（经济探索，v1条件Cov草案保留未执行）。在63日CN<0子样本上，至少12个CN坏日；对三商品159980有色/159981能化/159985豆粕每只j构造p_j=0.8*r_CN+0.2*r_j，L_j=mean(min(p_j,0)^2 | r_CN<0)，选L最小者，代码升序破同分；原始CN80%、所选商品20%、gross1。matched在全部63日对同一p_j计算mean(min(p_j,0)^2)，选最低；fixed CN80%与三商品各20%/3；local全CN强机会成本。此评分直接包含坏日组合均值及商品自身风险，不把中心化Cov/min交叉项充当整体损失保证；只是保留样本的组合下行损失，不保证前瞻风险。全部角色共同63真实observed、三商品当日eligible，子样本不足12共同Base；共同失格/选择变化没有成交也如实保存。AER246-03三商品自身新规则段都亏，RC均衡未稳定胜逆波；本项不增加商品独立风险预算，不声称收益预测，而问商品与权益坏日的实际组合损失是否可改进。AER246-04行业条件一阶损失失败保持，此处对固定80/20跨资产组合的下行二阶损失排序，不改CN坏日门/63窗。动态商品组不能预定每只必买，required为CN；额外核商品组目标、新买、持有/真实替换，fixed必需三商品holding。如果仅仓位压缩/现金较多而无净风险改善，或输无条件、等分与纯CN，不支持条件对冲增量。''' +text[end:]
text=text.replace('5. 5万元下可实现的国债核心（经济探索）。','5. 固定5万元与T收盘报价的一手缓冲启发式国债核心（经济探索）。')
text=text.replace('1.10是收益前固定NAV/次日价格近似缓冲，不代表真实可成交保证。','1.10只是本次收益前固定10%启发式缓冲，资本分母固定50000，不使用实际NAV、不保证次日价格或实际可成交。')
text=text.replace('CN从原uCN向下求满足同一预测方差及gross1的最大非负值，解析二次根并核残差，不向上增加CN。','CN取满足同一预测方差的二次不等式上根，并同时限制0<=x<=uCN与x<=1-q；CN日方差A<=1e-28时按线性不等式处理交叉项，若线性系数也<=1e-28则只按上述边界。核有限/非负/gross<=1/完整44Cov63残差。提高TEN、减少CN是新配置，并非对连续20/80向量逐分量只缩小；最终没有超风险预算。先要求q单独可行是保守分支，不是全局最优整数组合。')
text=text.replace('若控制第一正目标不足一手或始终无法持核心，不放宽参与门，此零账户预筛不计N，需另立有经济依据的不同探索。','首正目标一手不足可在零账户盲预筛发现，不计N且保留失败；实际始终无核心持仓或参与失格只可能在账户后判断，属于有账失败尝试，必须保留正式登记和100%六项经济复盘，不能从M/R删除。不放宽参与门，必要时另立不同经济探索补足N。')
text+='\n\n父方向v1反馈采用：实时等待阶段保留，04收益前由条件中心化交叉协方差改为真实80/20组合条件下行二阶损失，其余状态/来源/边界明确化；全部在新目标/收益前完成，v1不覆写。代表是A196-02历史准入diagnostic、ActualDailyETF/5万元同交易模型七步回读，不是部署Base账户；此前聊天标签已纠正，不重开代表。Base每日gross另按真实部署provider的现成准备原件核，取消旧G断言本身不作为新资金或经济差异。\n'
audit=read_json(ART/'actual-base-audit.json');text+='\n真实Base目标gross核验：'+json.dumps({k:audit[k] for k in ('shape','minimum_gross','maximum_gross','not_equal_one_days')},ensure_ascii=False)+'；audit '+json.dumps(ref(ART/'actual-base-audit.json'),ensure_ascii=False)+'。\n'
assert not (REPORT/'plan-draft-v2.md').exists();(REPORT/'plan-draft-v2.md').write_text(text,encoding='utf8',newline='\n')
print(json.dumps({'v1':ref(path),'v2':ref(REPORT/'plan-draft-v2.md'),'base_audit':ref(ART/'actual-base-audit.json')},ensure_ascii=False))