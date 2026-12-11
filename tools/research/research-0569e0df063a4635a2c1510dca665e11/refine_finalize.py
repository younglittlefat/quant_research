from pathlib import Path
p=Path('D:/git/quant-research-worktrees/sep26-fsta9/tools/research/research-0569e0df063a4635a2c1510dca665e11/finalize.py')
s=p.read_text(encoding='utf-8-sig')
s=s.replace("paths += [p for p in ART.glob('*.json') if p.name not in ['session.json']]", "paths += [p for p in ART.glob('*.json') if p.name not in ['session.json']]\n        paths += list(ART.glob('*.log'))")
s=s.replace("refs += [ref(p) for p in ART.glob('*.json') if p.name not in ['session.json']]", "refs += [ref(p) for p in ART.glob('*.json') if p.name not in ['session.json']]\n    refs += [ref(p) for p in ART.glob('*.log')]")
s=s.replace('公共v2摘要保留全期/新规则真实分母和缺失字段；FSTA专门净PnL归因见economic-details，未把公共摘要缺失当成零贡献。', '公共v2摘要保留全期/新规则真实分母；其资产分类为unknown，原生逐资产PnL字段为空。FSTA专门净PnL归因见economic-details，未把公共摘要缺失当成零贡献，也未静默改写摘要。')
s=s.replace('结案前耗时快照不等于最终时钟。', '结案前耗时快照不等于最终时钟。task计时前的环境核验和初始入口阅读时间缺口保持未知，不补估。')
p.write_text(s,encoding='utf-8')
