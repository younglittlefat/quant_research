from pathlib import Path
import json
from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile
from common.research_artifact_repository import ResearchArtifactRepository
from common.research_artifact_reader import ResearchArtifactReader
root=Path(__file__).resolve().parents[1]
apply_research_mysql_profile('local-defaults')
repo=ResearchArtifactRepository(MySQLManager(initialize_schema=False));reader=ResearchArtifactReader(repo)
run='20260909_deployment_base_cohorts_v2'
out=root/'artifacts/legacy/history'/run;out.mkdir(parents=True,exist_ok=True)
for name in ['summary.json','decision_index.json']:
    value=reader.read_json(run,name)
    (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print(json.dumps(repo.get_run(run),ensure_ascii=True,default=str))
docs=repo.list_documents(run)
(out/'document_index.json').write_text(json.dumps(docs,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
