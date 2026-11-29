"""Identify a fresh account replay against an operator-retained historical plan."""

import os
from pathlib import Path

from quant_research.core.experiment import canonical_hash

from .protocol import digest, parse_json, plan_filename


PREFIX = 'qr_bt_eng_reserves_'
FIELD = 'original_approved_plan'


def original_matches(plan):
    execution = plan['execution']
    approval = execution.get(FIELD)
    if not isinstance(approval, dict) or set(approval) != {'release', 'sha256'}:
        return False
    releases = Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering/releases'
    release = releases / approval['release']
    if release.resolve().parent != releases.resolve() or release.name != approval['release']:
        return False
    settings = parse_json((release / 'installation.json').read_bytes())
    filename = plan_filename(plan['trial_id'], plan['definition_sha256'])
    old = parse_json((release / 'plans' / filename).read_bytes())
    old_execution = old['execution']
    ignored = {FIELD, 'verified_reuse', 'restored_source_refs', 'independent_signal_source_ref'}
    restored = execution.get('restored_source_refs', {})
    if not isinstance(restored, dict) or any(
            not digest(key) or not isinstance(ref, dict) or ref.get('sha256') != key
            or Path(ref.get('path') or '').name != key or type(ref.get('bytes')) is not int or ref['bytes'] < 0
            for key, ref in restored.items()):
        return False
    return (settings['environment'] == 'engineering' and settings['store_prefix'] == 'qr_bt_eng_'
            and settings['build_sha256'] == old['build_sha256']
            and approval['sha256'] == canonical_hash(old)
            and plan['runner'] == old['runner'] == 'historical'
            and 'verified_reuse' not in execution and FIELD not in old_execution
            and {k:v for k,v in plan.items() if k not in {'execution','build_sha256'}}
            == {k:v for k,v in old.items() if k not in {'execution','build_sha256'}}
            and {k:v for k,v in execution.items() if k not in ignored}
            == {k:v for k,v in old_execution.items() if k not in ignored})
