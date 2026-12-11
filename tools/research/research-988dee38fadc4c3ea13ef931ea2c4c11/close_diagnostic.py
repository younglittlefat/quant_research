from common import *
import sys,json
import finalize
original_close=session.close_session

def diagnostic_close(ledger,*,evidence_refs,**kwargs):
    requested=list(evidence_refs)
    write_json(ART/'close-diagnostic-requestedrefs.json',requested)
    try:
        return original_close(ledger,evidence_refs=requested,**kwargs)
    except Exception as error:
        changed=[]
        for value in requested:
            path=Path(value['path'])
            actual=file_hash(path) if path.is_file() else None
            if actual != value['sha256']:
                changed.append({'path':str(path),'proposed_sha256':value['sha256'],'current_sha256':actual,'bytes':path.stat().st_size if path.is_file() else None})
        write_json(REPORT/'receipts/close-failure-ref.json',{'run_id':RUN,'original_failed_command_ref':ref(ART/'final-close.command.json'),'diagnostic_requestedrefs_ref':ref(ART/'close-diagnostic-requestedrefs.json'),'exception':repr(error),'changed_refs':changed,'public_code_changed':False,'account_recalculation':False,'scope':'私有close包装仅捕获原异常并保存真实入参和变化SHA；原close调用未改，无session重置'})
        raise

session.close_session=diagnostic_close
sys.argv=['finalize.py','close']
finalize.close()