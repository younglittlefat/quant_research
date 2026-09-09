"""Read-only queries through the legacy public research repository."""
from pathlib import Path
import json
from datetime import datetime,timezone
from common.mysql_manager import MySQLManager
from common.research_artifact_repository import ResearchArtifactRepository
from common.research_artifact_reader import ResearchArtifactReader
from common.research_mysql_profile import apply_research_mysql_profile
from scripts.research_artifacts.query_repository import search_history

root=Path(__file__).resolve().parents[1]
apply_research_mysql_profile('local-defaults')
manager=MySQLManager(initialize_schema=False)
repository=ResearchArtifactRepository(manager)
reader=ResearchArtifactReader(repository)
queries={
 'adaptive_etf_rotation':['funding','valuation','inflation','PMI','margin','currency','creation','redemption','NAV','commodity','correlation','liquidity','downside','carrier'],
 'trend_following':['creation','redemption','NAV','intraday','turnover','crowding','breadth','funding','credit','currency','commodity','valuation','inflation','PMI','correlation'],
 'bank_fire_cashflow':['receivable','supplier','customer','research','pricing','profit','accrual','recurring','leverage','construction','asset','intangible','capex','distribution','inventory'],
 'equity_market_neutral':['receivable','supplier','customer','research','pricing','profit','accrual','recurring','leverage','construction','asset','intangible','capex','distribution','inventory'],
}
out={'queried_at':datetime.now(timezone.utc).isoformat(),'queries':{},'interpretation':'Lexical retrieval is not proof of semantic novelty; primary-agent review and historical-delta contract remain required.'}
for lane,terms in queries.items():
    out['queries'][lane]={}
    for term in terms:
        out['queries'][lane][term]=search_history(repository,strategy_family=lane,query=term,limit=3)
    print(lane,'history terms',len(terms),flush=True)
target=root/'artifacts/legacy/history_preflight.json'
target.write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
for run_id in ['20260909_equity_market_neutral_emn52_broad_mainboard_formal','20260909_fire_iter39_seven_formal']:
    for name in ['action_clock_corrections','action_version_repair','source_refs','research_item_contracts','human_mechanism_review']:
        try:
            content=reader.read_json(run_id,'artifact_paths/'+name)
            (root/'artifacts/legacy/history'/run_id/(name+'.json')).write_text(json.dumps(content,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
            print(run_id,name,'copied',flush=True)
        except Exception as e: print(run_id,name,type(e).__name__,flush=True)
