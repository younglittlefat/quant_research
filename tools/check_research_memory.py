"""Query a published negative result and reject unsupported exact restarts."""
import argparse,json
from pathlib import Path


def check(index,formula_key,*,new_evidence=None):
    matches=[r for r in index['decisions'] if r['formula_key']==formula_key]
    if not matches:return {'status':'no_exact_match','semantic_review_still_required':True}
    if not new_evidence:
        return {'status':'blocked_exact_restart','matches':matches,'reason':'Existing result and reopening conditions must be addressed; a new output folder is not new evidence.'}
    evidence=Path(new_evidence)
    if not evidence.is_file():return {'status':'blocked_missing_evidence'}
    proposal=json.loads(evidence.read_text(encoding='utf-8'))
    if proposal.get('change_type') not in ['prospective_data','economic_mechanism','verified_source_correction'] or not proposal.get('explanation') or not proposal.get('evidence_refs'):
        return {'status':'blocked_incomplete_reopen_contract'}
    return {'status':'requires_semantic_review','matches':matches,'proposal':proposal,'automatic_research_authorization':False}


def main():
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser();p.add_argument('--index',type=Path);p.add_argument('--formula',required=True);p.add_argument('--new-evidence')
    a=p.parse_args()
    if a.index:index=json.loads(a.index.read_text(encoding='utf-8'))
    else:
        from publish_research import build_memory
        index=build_memory(root,json.loads((root/'reports/latest.json').read_text(encoding='utf-8')))
    result=check(index,a.formula,new_evidence=a.new_evidence)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(2 if result['status'].startswith('blocked') else 0)


if __name__=='__main__':main()
