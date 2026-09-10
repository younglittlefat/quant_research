"""Extract the actually used pure execution model; omit legacy platform consumers."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/git/backtesting/scripts/research/common')
DEST = ROOT / 'artifacts/fsta-preparation/extracted-source'


def main():
    # Regeneration is an extraction comparison, never a replacement of the
    # corrected, reviewed execution implementation in src.
    if DEST.exists():raise FileExistsError('Extraction destination already exists')
    DEST.mkdir(parents=True)
    receipts = {}
    source = SOURCE / 'execution_integrity.py'
    body = source.read_text(encoding='utf-8-sig')
    tree = ast.parse(body)
    definitions = {n.name:n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef))}
    needed = {'ExecutionIntegrityError','build_execution_contract','build_execution_integrity_summary',
              'frame_fingerprint','reconcile_portfolio_accounting','reconcile_position_accounting',
              'require_position_price_coverage','validate_target_execution_coverage','validate_target_weight_contract'}
    while True:
        more = {n.id for key in needed for n in ast.walk(definitions[key]) if isinstance(n,ast.Name)} & definitions.keys()
        if more <= needed: break
        needed |= more
    segments = []
    for node in tree.body:
        if isinstance(node,(ast.Import,ast.ImportFrom)):
            if isinstance(node,ast.ImportFrom) and (node.module or '').startswith('scripts.'):
                continue
            segments.append(ast.get_source_segment(body,node))
        elif isinstance(node,(ast.Assign,ast.AnnAssign)):
            segments.append(ast.get_source_segment(body,node))
        elif isinstance(node,(ast.ClassDef,ast.FunctionDef)) and node.name in needed:
            start = min([node.lineno]+[d.lineno for d in node.decorator_list])
            segments.append('\n'.join(body.splitlines()[start-1:node.end_lineno]))
    output = '\n\n'.join(segments).replace('class ExecutionIntegrityError(ResearchContractError):','class ExecutionIntegrityError(ValueError):') + '\n'
    target = DEST / 'weight_integrity.py'
    target.write_text(output,encoding='utf-8',newline='\n')
    receipts[target.name] = {'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                            'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'retained_definitions':sorted(needed)}
    source = SOURCE / 'one_shot_execution.py'
    body = source.read_text(encoding='utf-8-sig').replace('from scripts.research.common.execution_integrity import (',
                                                       'from quant_research.markets.weight_integrity import (')
    target = DEST / 'weight_account.py'
    target.write_text(body,encoding='utf-8',newline='\n')
    receipts[target.name] = {'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                            'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
    path = DEST / 'extraction-manifest.json'
    path.write_text(json.dumps(receipts,indent=2),encoding='utf-8')
    print(json.dumps({k:len((DEST/k).read_text(encoding='utf-8').splitlines()) for k in receipts}))


if __name__ == '__main__':
    main()
