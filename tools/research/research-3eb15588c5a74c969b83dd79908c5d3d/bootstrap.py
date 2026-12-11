import argparse
from common import *
from quant_research.adapters.storage import file_hash, Snapshot
from quant_research.continuity.representative import validate_delivery

def history():
    l=ledger(); store=l.store; restored=[]
    for query in sorted(OUT.glob('search-*.json')):
        data=read_json(query)
        for item in data.get('legacy',{}).get('matches',[]):
            for ref in item.get('files',[]):
                if not ref.get('sha256'): continue
                try:
                    p=store.resolve(ref['sha256'])
                    restored.append({'query':query.name,'ref':ref,'resolved':str(p),'text_prefix':p.read_text(encoding='utf8')[:400]})
                except Exception as e: restored.append({'ref':ref,'error':str(e)})
    # These exact source originals were restored and hashed in Round6; read all relevant prior contracts.
    sources=[SETUP/'history/EMN51-research-item-contracts.json', ROOT/'docs/campaigns/equity_market_neutral.json',
             ROOT/'reports/research-65d7bac3381b43259d8c269d2ece8c95/economic-summary-corrected.json']
    for p in sources:
        content=read_json(p)
        restored.append({'ref':session.reference(p),'read':True,'size':p.stat().st_size})
    write_json(OUT/'history-originals-read.json',restored)
    print([(str(p),p.stat().st_size) for p in sources])
    print(str(read_json(sources[0]))[:25000])

def validate():
    l=ledger()
    with session.session_scope(l) as timer, timer.stage('representative_validation'):
        prepared=base()
        known=read_json(SETUP/'base-account-result-v3.json')
        ref=validate_delivery(base,root=OUT/'representative',reference_root=SETUP/'base-account-v3',reference_account=known,
            cost=1.,delay=1,store=l.store,bindings={'central_base':read_json(OUT/'mandate.json')['benchmarks']['research_base'],
            'cohort':WINDOW,'initial_cash':1000000,'scope':'Round8 exact same funded Base, current public delivery flow'})
        session.record_validation(l,ref)
        write_json(REPORT/'receipts/representative.json',ref)
        print(ref)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action');args=a.parse_args();{'history':history,'validate':validate}[args.action]()
