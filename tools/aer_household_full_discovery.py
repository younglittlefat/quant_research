"""Bounded source-route discovery for the18 missing household survey reports."""
from datetime import datetime, timezone
from pathlib import Path
import json, shutil, subprocess, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-household-full-discovery-v1'
PREP=ROOT/'artifacts/aer-household-full-discovery-preparation-v1'
BEFORE='9f7c2b4fee941b1e6b093b611886fa0d160f071b00f087121ba53c0821d2e9c9'
PARENT='de1a7c9ac8295bae3f9c2b457c73d50473c34a1c'
QUERIES=['居民收入和消费支出','自产自用']


def ref(p):return {'path':str(Path(p).resolve()),'sha256':file_hash(p)}


def collect():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT
    record=read_json(ROOT/'reports/aer-household-survey-review.json');assert record['ledger_sha256']==BEFORE
    assert s.get('history_review',record['history_review_key'])==(record['central_body'],record['history_review_revision'])
    post=read_json(s.resolve('27e72869395ba0ea417b2844fdeeecd6f74cb3a8711699aca1964e8f1ed18573'))['files']
    accepted=read_json(s.resolve(post['validation.json']['sha256']));assert accepted['git_head']==PARENT and accepted['ledger_sha256']==BEFORE and accepted['git_clean']
    assert not OUT.exists() and not PREP.exists();OUT.mkdir();PREP.mkdir()
    periods=[f'{y}Q{q}' for y in range(2021,2027) for q in range(1,5) if y<2026 or q==1]
    already=['2021Q1','2021Q4','2026Q1'];missing=[p for p in periods if p not in already];assert len(missing)==18
    plan={'central_queries':QUERIES,'central_limit_per_query':50,'web_initial_queries':[f'site:stats.gov.cn "{y}年" "居民收入和消费支出情况"' for y in range(2022,2026)],
        'max_web_queries':24,'adaptive_web_rule':'Use remaining bound only for exact missing year/quarter original titles and official same-report aliases. Domains stats.gov.cn; collect observed links, no guessed URL or province-to-national substitution.',
        'all_periods':periods,'already_captured':already,'missing_periods':missing,'source160_ref':record['source_ref'],'source160_review_ref':record['review_ref'],
        'source160_post':accepted,'history65_ref':record['history_ref'],'before_sha256':BEFORE,'git_parent':PARENT,'driver_ref':ref(__file__),
        'previous_goal_turn':'Progress: Source160 fouroriginals/547uniqueDOMcells/312numericvalues/18roundingchecks and242NASrefs verified;de1a7c9/newprocesspost accepted. Sourcebasisandmetadata/URLclockdifferences now evidenced. No liveprocess.',
        'limits':'Same source continuation only; no A215 formula/control/targets or newincome input qualification. Web results are route discovery, not full raworiginal capture or historicalvintage. Preserve Source160/H65failures, allcharges, exposure andconfirmation rules.',
        'new_formal_GETs':0,'new_plans':0,'new_attempts':0,'new_accounts':0}
    write_json(PREP/'plan.json',plan);shutil.copyfile(__file__,PREP/Path(__file__).name);write_json(OUT/'preparation-ref.json',s.freeze_tree(PREP))
    write_json(OUT/'lane-before.json',before);write_json(OUT/'handoff-before.json',h)
    for i,query in enumerate(QUERIES):
        assert l.status()==before
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--limit','50']
        started=datetime.now(timezone.utc).isoformat();p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout);(OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json',{'query':query,'command':cmd,'started_at':started,'finished_at':datetime.now(timezone.utc).isoformat(),'returncode':p.returncode});assert p.returncode==0
        body=json.loads(p.stdout.decode('utf-8-sig'));assert body['continuous']['ledger_sha256']==BEFORE
        write_json(OUT/f'{i:02}-search.json',{'query':query,'result':body})
        print(json.dumps({'query':query,'legacy_matches':len(body['legacy']['matches']),'continuous_matches':len(body['continuous']['matches']),'truncated':body['legacy']['results_truncated']},ensure_ascii=False),flush=True)
    assert l.status()==before


if __name__=='__main__':collect()
