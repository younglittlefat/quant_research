from common import *
from quant_research.adapters.storage import file_hash,write_json
from quant_research.adapters.central import CentralStore
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002');refs=[]
for p in [parent/'round-04-first-economic-review.md',*(parent/'receipts/round-04').glob('*.json')]:
    if not p.exists():continue
    sha=file_hash(p);dest=OUT/'parent-audit-readback'/sha/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==sha;CentralStore().stage_object(p,expected=sha);refs.append({'original':str(p),'sha256':sha,'readback':str(dest)})
write_json(REPORT/'receipts/parent-check-refs.json',{'references':refs,'scope':'Parent existing exact pretarget and firsteconomic acceptance originals; does not claim future final acceptance.'})
p=REPORT/'process-deviations.md';t=p.read_text(encoding='utf8');t+='\n首完整比较完成后立即原账复盘中央登记，N=M=R=1，再经父核验保留原正文并关联amount-log-v2，仅明确candidate/control及旧F71父使用log(CNY金额)，extra才为原始金额均值。两中央review均同一26角色/52双期摘要，未重算账户、未增候选；科学negative_controls实际true与强父失败分列。说明登记后才继续余四。原只读工具另有查询不存在entry.json及campaign/research_timing.jsonl的路径错误，原对话输出保留，不伪造原终端日志。\n';p.write_text(t,encoding='utf8');print('Parent exact first check originals andminimal log-amount correction recorded',flush=True)
