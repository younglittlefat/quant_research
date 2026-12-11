from pathlib import Path
from types import SimpleNamespace
import json, shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.storage_cli import dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path('D:/git/quant-research-aer-ten-20260930-05'); RUN='research-a106f68803e04539a94e9e67f2021f95'
ART=ROOT/'artifacts/research-sessions'/RUN; ART.mkdir(parents=True,exist_ok=True)
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
queries=['AER226','AER227','AER228','钢铁','黄金']
with session.session_scope(l) as timer,timer.stage('central_history_search'):
    searches=[]
    for i,q in enumerate(queries):
        p=ART/f'search-{i:02d}.json'
        if not p.exists(): dispatch(SimpleNamespace(action='search',lane=l.central_lane,query=q,limit=20,run=None,out=p))
        data=read_json(p)
        searches.append({'query':q,'ref':session.reference(p),'truncated':data.get('results_truncated'),'eligible_scope_complete':data.get('eligible_scope_complete')})
    rows=[]
    for number,rid in [(226,'research-3ca2a28961a14363ab020bab0fbc892d'),(227,'research-c2994209c37f41c9a99f1aba3e47c66f'),(228,'research-d0cdf2d5405b44b0bc19731a2ddba6c7')]:
        rec,rev=l.store.get('research_session',l.central_lane+'/'+rid)
        assert rec['status']=='completed' and rec['round_number']==number
        original=rec['closeout_ref']; close=read_json(l.store.resolve(original['sha256']))
        refs=[('closeout.json',original)]
        for d in close['documents']:
            name=d['path'].replace('\\','/')
            if name.endswith('/README.md') or name.endswith('/plan.md') or name.endswith('/review.md') or name.endswith('/freeze-timing-addendum.md'):
                refs.append((name.replace('/','__'),{'path':name,'sha256':d['sha256']}))
        for name,source in refs:
            p=ART/'history-originals'/f'AER{number}'/name
            p.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(l.store.resolve(source['sha256']),p)
            assert file_hash(p)==source['sha256']
            rows.append({'round':number,'name':name,'original':source,'restored':session.reference(p)})
    write_json(ART/'history-readback.json',{'queries':searches,'rows':rows,'note':'Bounded lexical search; exact previous three completed sessions and all closeout report/plan/review bytes recovered by SHA. Does not prove all-history novelty.'})
    print(json.dumps({'searches':len(searches),'restored':len(rows),'rounds':[226,227,228]},ensure_ascii=False))
