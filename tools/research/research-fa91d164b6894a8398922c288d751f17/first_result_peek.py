from common import *
import json
r=read_json(ART/'candidates/AER252-01/evaluation/result.json');v=read_json(ART/'candidates/AER252-01/evaluation/development-review.json')
print(json.dumps({'complete':r['descriptive_comparison_complete'],'candidate':{s:v['roles']['information:'+s]['metrics'] for s in ('normal','cost','delay')},'gaps':{k:z['annual_return_gap'] for k,z in v['comparisons'].items()},'groups':{k:z.get('private_candidate_group') for k,z in r['required_sleeve_participation'].items() if k.startswith('information:')}},ensure_ascii=False))
