"""Read the service's authenticated event chain, including both failed support jobs."""
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path

from v1_accounts import OUT,V1,REPORT,TASK,load,checked,archive,encoded,ServiceClient,store_for,daily_release
from quant_research.adapters.order_timing import checked_events,job_event_rows,queue_spans


def main():
    with ServiceClient(daily_release()) as client:
        store=store_for(client.settings)
        matrix=json.loads(checked(store,load(REPORT/'v1-complete-matrix-ref.json')))
        runs={p['stream']:(load(Path(p['spec_path']).parent/'job.json')['run_id'],p['plan']['trial_id']) for p in matrix['new_plans']}
        runs.update({k:(matrix[k]['run_id'],'r109-c2-base-v1') for k in ('failed_support_run','failed_stress_run')})
        records={}; sums=defaultdict(float); measured=defaultdict(float)
        for label,(run,trial) in runs.items():
            events=list(checked_events(job_event_rows(client.settings,run)))
            spans=list(queue_spans(events,run,TASK,'adaptive_etf_rotation',trial))
            records[label]=dict(run_id=run,events=events,spans=spans)
            for span in spans:
                sums[span['phase']]+=span['wall_seconds']
                seconds=span.get('counters',{}).get('worker_stage_seconds')
                if isinstance(seconds,(int,float)): measured[span['phase']]+=seconds
        now=datetime.now(timezone.utc)
        frozen=json.loads(checked(store,load(REPORT/'freeze-ref.json')))
        result=dict(schema='qr-r109-c2-service-timing-v1',completed_at=now.isoformat(),
            records=records,transition_wall_seconds=dict(sums),worker_measured_seconds=dict(measured),
            preparation_seconds=matrix['preparation_seconds'],
            largest_machine_phase=max(((k,v) for k,v in sums.items() if k!='queue_wait'),key=lambda x:x[1]),
            since_first_freeze_wall_seconds=(now-datetime.fromisoformat(frozen['frozen_at'])).total_seconds(),
            unknown=['pre-freeze total task wall','separate repair-admission subprocess wall'],
            note='Transition wall and worker self-time overlap; never add them. Includes both failed attempts.')
        ref=archive(store,V1/'service-timing.json',result); (REPORT/'service-timing-ref.json').write_bytes(encoded(ref))
        lines=['# C2 阶段计时','', '下表来自NAS MySQL服务事件链，逐事件核对序号及摘要，包含6成功运行和2个失败支持工单。', '',
               '|阶段|状态迁移墙钟合计秒|worker自报秒|','|---|---:|---:|']
        for k,v in sums.items(): lines.append(f'|{k}|{v:.6f}|{measured[k]:.6f}|' if k in measured else f'|{k}|{v:.6f}|未知|')
        lines+=['',f"正式订单形成与全计划登记17.364464秒；初始特征/目标3.497129秒，R06复用增量0.763700秒。最大机器状态阶段为{result['largest_machine_phase'][0]}，合计{result['largest_machine_phase'][1]:.6f}秒。",'',
                '迁移墙钟包含转换开销，worker自报是其中的计算时间，不能相加。archive四项是sealing内部子步骤，不再叠加到总墙钟。客户端轮询/verify墙钟与服务时间也重叠。最初冻结至本次计时读回的墙钟为'+f"{result['since_first_freeze_wall_seconds']:.3f}"+'秒，包含研究分析、通信、等待与补充报告；冻结前阅读总时长及修复登记子步骤耗时未知。', '',
                'final-review.json内的successful_jobs为状态投影，完整机器阶段以本补充事件链为准。没有定位到值得扩张工程范围的性能热点；后续同路复用冻结q、目标和既有控制。', '', '[认证事件及计时原件](service-timing-ref.json)']
        raw=('\n'.join(lines)+'\n').encode('utf8'); (REPORT/'timing.md').write_bytes(raw)
        from quant_research_backtest_service.admission import archive_approved_bytes
        archive_approved_bytes(store,raw)
        print(json.dumps({'timing_ref':ref,'wall':dict(sums),'worker':dict(measured),'largest_machine_phase':result['largest_machine_phase']}))


if __name__=='__main__':
    main()
