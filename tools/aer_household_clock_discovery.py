"""Bounded exact-alias discovery for four evidenced publication-clock gaps."""
from pathlib import Path
import json, shutil, subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-household-clock-discovery-v1';PREP=ROOT/'artifacts/aer-household-clock-discovery-preparation-v1'
BEFORE='532a069ca4a303366e227c0d4bd4bf7a76b40c33eb69c8b30b74461ada548789';PARENT='69a1e1b20d47cf9c3fd28f1a439c437757604595'
PERIODS=['2022Q1','2022Q3','2022Q4','2024Q1']


def collect():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT
    record=read_json(ROOT/'reports/aer-household-full-review.json');assert record['ledger_sha256']==BEFORE and s.get('history_review',record['history_review_key'])==(record['central_body'],record['history_review_revision'])
    post=read_json(s.resolve('391087033556e7cb44e6fc39ff9c6cc029a779e6719aa1ad4663f7afb9f2842d'))['files'];accepted=read_json(s.resolve(post['validation.json']['sha256']))
    assert accepted['git_head']==PARENT and accepted['ledger_sha256']==BEFORE and accepted['git_clean']
    review=read_json(s.resolve(record['review_ref']['sha256']))['files'];sources=read_json(s.resolve(review['original-review.json']['sha256']))['sources']
    gaps=[r for r in sources if r['publication_clock_gap']];assert [r['period'] for r in gaps]==PERIODS
    assert not OUT.exists() and not PREP.exists();OUT.mkdir();PREP.mkdir()
    plan={'periods':PERIODS,'original_gaps':gaps,'initial_queries':[f'site:stats.gov.cn/sj/zxfb/ "{r["title"]}"' for r in gaps],
        'max_web_queries':12,'adaptive_rule':'Only exact four titles plus main official page aliases or official catalog entries for their documented date. Domain stats.gov.cn; no URL guessing; stop once four eligible aliases found.',
        'source161_ref':record['source_ref'],'source161_review_ref':record['review_ref'],'source161_post':accepted,'ledger_before':BEFORE,'git_parent':PARENT,
        'previous_turn':'Progress: Source16118GETs/21periodraworiginals/2184numericvalues/126equations and344NASrefs pluscommit69a1e1b/newprocesspost accepted. Four actualdate-only gaps determine this nextaction.',
        'historical_basis':'Continuation of Source161 source-only diagnostic; H65 and Source161 central searches preserved. No new economic mechanism or A215 formula.',
        'max_formal_GETs_in_discovery':0,'new_plans':0,'new_attempts':0,'new_accounts':0}
    write_json(PREP/'plan.json',plan);shutil.copyfile(__file__,PREP/Path(__file__).name);write_json(OUT/'preparation-ref.json',s.freeze_tree(PREP))
    write_json(OUT/'lane-before.json',before);write_json(OUT/'handoff-before.json',h)
    assert l.status()==before;print(json.dumps({'ledger':BEFORE,'mode':h['mode'],'gaps':PERIODS,'budget_remaining':h['budget_remaining'],'initial_queries':plan['initial_queries']},ensure_ascii=False),flush=True)


if __name__=='__main__':collect()
