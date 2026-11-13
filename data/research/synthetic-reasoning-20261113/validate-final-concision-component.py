import sys
sys.dont_write_bytecode=True
import importlib.util,json,hashlib,ast
from pathlib import Path
root=Path(__file__).resolve().parents[3]
p=root/'data/research/synthetic-reasoning-20261113'
f=p/'run-final-concision-component.py'
for path in (f,): ast.parse(path.read_text())
spec=importlib.util.spec_from_file_location('component',f);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
plan=json.loads((p/'final-concision-component-plan.json').read_text())
a=m.make_plan(plan,'baseline'); b=m.make_plan(plan,'final-concision')
assert len(a)==len(b)==22 and sum(x['warmup'] for x in a)==6
for left,right in zip(a,b):
 assert left['request']['messages']==right['request']['messages'][1:]
 assert right['request']['messages'][0]=={'role':'system','content':plan['policy_instruction']}
 assert set(left['request'])=={'model','messages','reasoning_effort','temperature','seed','cache_prompt','max_tokens'}
 assert len(left['request']['messages'])==1
 assert all(left['request'][key]==right['request'][key] for key in left['request'] if key!='messages')
try: m.costs([{}])
except ValueError: pass
else: raise AssertionError('Unknown costs accepted')
assert m.costs([{'usage':{'prompt_tokens':2,'completion_tokens':3,'total_tokens':5}}])['completion_tokens']==3
bad=json.loads(json.dumps(plan));bad['cases'].pop()
try: m.make_plan(bad,'baseline')
except ValueError:pass
else:raise AssertionError('Incomplete cohort accepted')
refs=json.loads((p/'final-concision-trusted-references.json').read_text());checks=json.loads((p/'final-concision-component-checks.json').read_text())['checks'];assert refs.keys()==checks.keys()
from coding_runner import run_generated
import argparse
parser=argparse.ArgumentParser(description='Validate frozen component exports and trusted references without model inference.')
parser.add_argument('--output', type=Path, required=True)
args=parser.parse_args()
out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
results=[]
for name,code in refs.items():
 ast.parse(code);ast.parse(checks[name])
 result=run_generated(code,checks[name],out/(name+'.py'))
 results.append({'task':name,'result':result})
 print(name,result['passed'],flush=True)
 if not result['passed']: raise RuntimeError(result)
(out/'summary.json').write_text(json.dumps({'status':'completed','trusted_references_passed':len(results),'public_export_checks':'passed','unknown_usage_rejected':True,'checks_sha256':hashlib.sha256((p/'final-concision-component-checks.json').read_bytes()).hexdigest(),'references_sha256':hashlib.sha256((p/'final-concision-trusted-references.json').read_bytes()).hexdigest(),'results':results},indent=2)+'\n')
