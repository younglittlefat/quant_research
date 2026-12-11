from pathlib import Path
import importlib.util
from quant_research.adapters.storage import write_json
ROOT=Path(__file__).resolve().parents[3]
RUN='research-0c4ab69b1e1c4eb988c76472f858487f'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
REPORT.mkdir(parents=True,exist_ok=True)
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
old=module('fire68_source',ROOT/'tools/research/research-c5ede6d6e26342ce89d883fe4368189f/policy.py')
write_json(OUT/'scope.json',{'round_scope':'FIRE70单轮：真实百万每日Base、1872长期参考继承、17形成/60交易会话、已暴露2022—2025同cohort合同。至少五实质不同候选及全部账户尝试经济复盘，收益前查历史与实际来源共同池、父方向审读、公式/强控制/实现声明冻结；首完整比较立即复盘。至少两个独立探索，其余依据历史未决问题配置，控制不凑新机制；原PIT/2019全窗/风险/独立确认门不变，NAS回读及原时钟closeout后交权。'})
print(RUN,flush=True)
