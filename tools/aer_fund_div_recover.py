"""Bounded NAS-first recovery; failures and current-file discovery remain explicit."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.core.experiment import EvidenceError
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_recovery_source import ROOT,OUT,TRIAL,CODE

class Recovery:
    def __init__(self):
        self.store=CentralStore();self.plan=read_json(OUT/'plan.json');self.contract=self.plan['source_contract']
        assert MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT).status()['state']['trials'][TRIAL]['status']=='running'
        for p in CODE:assert file_hash(p)==self.contract['code_refs'][p.name]['sha256']
        self.path=OUT/'recovery-index.json';self.index=read_json(self.path) if self.path.exists() else {'objects':[],'routes':[],'network_calls':0}
    def save(self):write_json(self.path,self.index)
    def keep(self,path,record):
        size=path.stat().st_size;assert 0<size<=self.contract['max_object_bytes']
        assert len([r for r in self.index['objects'] if r['status']=='received'])<self.contract['max_objects']
        assert sum(r.get('bytes',0) for r in self.index['objects'])+size<=self.contract['max_total_bytes']
        dest=OUT/'objects'/record['sha256'];dest.parent.mkdir(exist_ok=True);dest.write_bytes(path.read_bytes());assert file_hash(dest)==record['sha256']
        record.update(status='received',file=dest.relative_to(OUT).as_posix(),bytes=size)
        try:
            d=read_json(dest);record.update(JSON_root=type(d).__name__,root_keys=list(d)[:20] if isinstance(d,dict) else [],root_rows=len(d) if isinstance(d,list) else len(d['rows']) if isinstance(d,dict) and isinstance(d.get('rows'),list) else None)
        except (ValueError,UnicodeError):record['JSON_root']='not_single_JSON_object'
        return record
    def recover(self,digest,paths,origin):
        prior=next((r for r in self.index['objects'] if r['sha256']==digest),None)
        if prior:return prior
        assert len(self.index['objects'])<self.contract['max_objects']
        row={'sha256':digest,'observed_paths':paths,'origin':origin,'recorded_at':datetime.now(timezone.utc).isoformat(),'status':'unavailable','local_checks':[],'historical_hash_known':True}
        try:
            p=self.store.resolve(digest);row['recovery_method']='existing_NAS';self.keep(p,row)
        except EvidenceError as exc:
            row['initial_NAS_error']={'type':type(exc).__name__,'message':str(exc)}
            if not any(x in str(exc) for x in ['object is not registered','registered archive object missing or changed']):raise
            for rawpath in paths:
                p=Path(rawpath);assert p.is_absolute();check={'path':str(p),'exists':p.is_file()};row['local_checks'].append(check)
                if not check['exists']:continue
                check['sha256']=file_hash(p);check['matches_expected']=check['sha256']==digest
                if not check['matches_expected']:continue
                try:
                    obj=self.store.stage_object(p,digest);self.store.register_objects([obj]);fresh=self.store.resolve(digest);row['recovery_method']='exact_observed_original_restored_to_NAS';row['restored_object']=obj;self.keep(fresh,row)
                except EvidenceError as error:row['restore_error']={'type':type(error).__name__,'message':str(error)}
                break
        self.index['objects'].append(row);self.save();return row
    def current_contract(self,path,origin):
        p=Path(path);assert p.is_absolute()
        if not p.is_file():return {'status':'unavailable','path':str(p),'reason':'No registered version and observed current file absent.'}
        size=p.stat().st_size;assert 0<size<=self.contract['max_object_bytes'];digest=file_hash(p)
        prior=next((r for r in self.index['objects'] if r['sha256']==digest),None)
        if prior:return prior
        obj=self.store.stage_object(p,digest);obj['sources']=['quant-research:source135-current-contract:'+str(p)];self.store.register_objects([obj]);fresh=self.store.resolve(digest)
        row={'sha256':digest,'observed_paths':[str(p)],'origin':origin,'historical_hash_known':False,'recorded_at':datetime.now(timezone.utc).isoformat(),
          'recovery_method':'new_current_contract_discovery','current_discovery_object':obj,'qualification':'Current observed contract bytes, not an authenticated historical version. Match original pointer hashes and scope before using its routing claims.'}
        self.keep(fresh,row);self.index['objects'].append(row);self.save();return row
    def initial(self):
        assert not any(r.get('phase')=='initial' for r in self.index['routes'])
        rows=[self.recover(x['sha256'],x['paths'],{'phase':'initial','pointer':x}) for x in self.contract['initial_objects']]
        self.index['routes'].append({'phase':'initial','objects':[x['sha256'] for x in rows]});self.save()
        print(json.dumps({'initial_objects':len(rows),'received':sum(x['status']=='received' for x in rows),'methods':{m:sum(x.get('recovery_method')==m for x in rows) for m in {x.get('recovery_method') for x in rows}}},ensure_ascii=False),flush=True)
    def contracts(self):
        assert not any(r.get('phase')=='contracts' for r in self.index['routes']);results=[]
        for key in ['plan_path','progress_path','chunk_results_path','events_path']:
            path=self.contract['observed_contract'][key];source_key='backtesting:'+str(Path(path));versions=self.store.source_versions(source_key)
            row={'contract_key':key,'observed_path':path,'migration_source_key':source_key,'versions':versions,'phase':'contracts','objects':[]}
            if len(versions)>self.contract['max_versions_per_contract_path']:row['status']='version_count_exceeds_bound'
            elif versions:
                for v in versions:
                    r=self.recover(v['sha256'],[path],{'phase':'contracts','source_key':source_key});row['objects'].append(r['sha256'])
                row['status']='registered_versions_recorded_no_latest_inference'
            else:
                r=self.current_contract(path,{'phase':'contracts','source_key':source_key});row['status']=r['status']
                if r.get('sha256'):row['objects'].append(r['sha256'])
                else:row['current_path_result']=r
            results.append(row)
        self.index['routes'].extend(results);self.save();print(json.dumps({'contracts':[{'key':r['contract_key'],'versions':len(r['versions']),'objects':len(r['objects']),'status':r['status']} for r in results]},ensure_ascii=False),flush=True)
    def linked(self,routefile):
        route=read_json(routefile);parent=next(r for r in self.index['objects'] if r['sha256']==route['observed_in_sha256'] and r['status']=='received');text=(OUT/parent['file']).read_text(encoding='utf-8')
        assert route['sha256'] in text and (route['path'] in text or json.dumps(route['path'],ensure_ascii=False)[1:-1] in text)
        obj=self.store.stage_object(routefile);self.store.register_objects([obj]);assert read_json(self.store.resolve(obj['sha256']))==route
        r=self.recover(route['sha256'],[route['path']],{'phase':'linked','route_ref':obj,'observed_in_sha256':route['observed_in_sha256']});self.index['routes'].append({'phase':'linked','route_ref':obj,'object_sha256':r['sha256']});self.save()
        print(json.dumps({'linked_object':r['sha256'],'status':r['status'],'method':r.get('recovery_method')},ensure_ascii=False),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['initial','contracts','linked']);p.add_argument('--route');a=p.parse_args();r=Recovery()
    if a.action=='linked':r.linked(Path(a.route))
    else:getattr(r,a.action)()
