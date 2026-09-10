"""One generated package projection; published decision index is authoritative."""
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json,file_hash
ROOT=Path(__file__).resolve().parents[1]
release=read_json(ROOT/'reports/latest.json')['release'];source=ROOT/'reports'/release/'decision_index.json'
write_json(ROOT/'src/quant_research/data/research_memory.json',{'source':source.relative_to(ROOT).as_posix(),'source_sha256':file_hash(source),'decisions':read_json(source)['decisions']})
print('bundled latest 60 decisions from',release)
