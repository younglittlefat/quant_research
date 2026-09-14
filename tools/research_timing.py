"""Append-only task/phase observations, separate from reserved research budgets."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime,timezone
from pathlib import Path
import json,os,time,uuid

_parent=ContextVar('research_timing_parent',default=None)

class ResearchTiming:
    def __init__(self,path,*,run_id,lane,trial_id=None):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.context={'schema':1,'run_id':run_id,'lane':lane,'trial_id':trial_id,'pid':os.getpid()}

    def _write(self,event):
        with self.path.open('a',encoding='utf-8') as f:
            f.write(json.dumps({**self.context,**event},ensure_ascii=False,allow_nan=False)+'\n')
            f.flush()

    def start_task(self):
        rows=self._task_events()
        if rows: raise ValueError('Use a new run_id; an existing task clock cannot reset')
        self._write({'event':'task_started','at':datetime.now(timezone.utc).isoformat()})

    def _task_events(self):
        if not self.path.exists(): return []
        return [r for r in map(json.loads,self.path.read_text(encoding='utf-8').splitlines())
                if r.get('run_id')==self.context['run_id'] and r.get('event','').startswith('task_')]

    def finish_task(self,status='completed'):
        rows=self._task_events()
        if len(rows)!=1 or rows[0]['event']!='task_started': raise ValueError('Expected one unfinished task clock')
        end=datetime.now(timezone.utc)
        self._write({'event':'task_finished','at':end.isoformat(),'status':status,
            'wall_seconds':(end-datetime.fromisoformat(rows[0]['at'])).total_seconds(),
            'scope':'End-to-end UTC elapsed time, includes orchestration and waiting; phase spans explain covered portions'})

    @contextmanager
    def stage(self,phase,*,parent_mechanism=None,reason=None,**fields):
        span=uuid.uuid4().hex; parent=_parent.get(); mark=_parent.set(span)
        start=time.perf_counter(); cpu=time.process_time()
        row={'span_id':span,'parent_span_id':parent,'phase':phase,'parent_mechanism':parent_mechanism,
             'reason':reason,**fields,'started_at':datetime.now(timezone.utc).isoformat()}
        self._write({**row,'event':'started'})
        counters={}; status='completed'; error=None
        try:
            yield counters
        except BaseException as exc:
            status='failed'; error={'type':type(exc).__name__,'message':str(exc)}
            raise
        finally:
            self._write({**row,'event':'finished','status':status,'error':error,'counters':counters,
                'finished_at':datetime.now(timezone.utc).isoformat(),'wall_seconds':time.perf_counter()-start,
                'cpu_seconds':time.process_time()-cpu,'cpu_scope':'this process; instrument child workers separately',
                'aggregation':'inclusive span; do not sum parent and child durations'})
            _parent.reset(mark)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['start','finish'])
    p.add_argument('--path',required=True); p.add_argument('--run-id',required=True)
    p.add_argument('--lane',required=True); p.add_argument('--trial-id'); p.add_argument('--status',default='completed')
    a=p.parse_args(); timer=ResearchTiming(a.path,run_id=a.run_id,lane=a.lane,trial_id=a.trial_id)
    timer.start_task() if a.action=='start' else timer.finish_task(a.status)
