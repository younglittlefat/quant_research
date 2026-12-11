from common import *
import json
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
with session.session_scope(l) as timer,timer.stage('verify_predecessor_summary_correct_structure'):
 old=Path('D:/quant-research-cleanup/20261002/aer-ten-rounds/quant-research-aer-ten-20261002-06')/'artifacts/research-sessions/research-387e53713dad4626bacb5eada2bcceba'
 body,revision=store.get('research_session',LANE+'/research-387e53713dad4626bacb5eada2bcceba');assert body['status']=='completed'
 p=read_json(old/'progress.json');assert p['N']>=5 and p['M']==p['R'] and p['ready']
 h=l.handoff(compact=True);assert not h['lease'] and not h['pending_trials']
 write_json(REPORT/'receipts/bootstrap-v2.json',{'predecessor_status':body['status'],'predecessor_revision':revision,'predecessor_progress':ref(old/'progress.json'),'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready'],'handoff':h,'old_summary_failure':'bootstrap.py raw session record layer; zero accounts, old script preserved'})
 entries=read_json(ART/'current-nonprice-sources.json')['entries'];print(json.dumps({'predecessor':body['run_id'],'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready'],'lease':h['lease'],'pending':h['pending_trials'],'sources':{k:{'columns':v.get('columns'),'date_range':v.get('date_range'),'codes':v.get('codes')} for k,v in entries.items()}},ensure_ascii=False))