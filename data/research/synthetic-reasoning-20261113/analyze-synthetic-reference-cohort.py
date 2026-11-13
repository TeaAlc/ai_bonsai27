import sys
sys.dont_write_bytecode=True
import datetime,hashlib,json,math,statistics
from pathlib import Path
root=Path('/home/codex/develop/bonsai27')
raw=root/'results/synthetic-reasoning-20261113'
out=root/'data/research/synthetic-reasoning-20261113'
fixture=json.loads((root/'tests/reasoning-data/synthetic60.json').read_text())
cases={row['id']:row for row in fixture['cases']}
policies=('baseline','bounded-delimiter','bounded-fallback-margin12-128')
def quantile(values,p):
    ordered=sorted(values)
    if not ordered:return None
    location=(len(ordered)-1)*p
    a=int(location);b=min(a+1,len(ordered)-1)
    return ordered[a]+(ordered[b]-ordered[a])*(location-a)
def summary(rows):
    times=[r['seconds'] for r in rows]
    costs=[r.get('completion_tokens') for r in rows]
    return {'tasks':len(rows),'normal_finishes':sum(r['normal_finish'] for r in rows),'terminal_reasoning_nonempty':sum(r['terminal_reasoning_nonempty'] for r in rows),'normal_with_reasoning':sum(r['normal_finish'] and r['terminal_reasoning_nonempty'] for r in rows),'terminal_caps':sum(r.get('terminal_finish_reason')=='length' for r in rows),'any_caps':sum(r.get('any_cap',False) for r in rows),'all_attempt_generated_tokens':sum(costs) if all(type(x)is int for x in costs) else None,'task_generation_seconds':sum(times),'seconds_p50':quantile(times,.5),'seconds_p90':quantile(times,.9),'seconds_p95':quantile(times,.95),'unknown_costs':sum(x is None for x in costs),'quality':None}
result={'kind':'synthetic-development-only','created_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'notice':'Execution and cost results only; substantive quality pending. All measured attempts charged; warmups excluded.','policies':{}}
for policy in policies:
    report=json.loads((raw/policy/'report.json').read_text())
    if report['status']!='completed':raise ValueError('Incomplete arm '+policy)
    measured=[r for r in report['rows'] if not r['warmup']]
    if len(measured)!=60:raise ValueError('Missing tasks')
    groups={}
    for tier in ('easy','hard'):
        for domain in ('proof','software','philosophy'):
            groups[tier+'/'+domain]=summary([r for r in measured if cases[r['case_id']]['difficulty']==tier and cases[r['case_id']]['domain']==domain])
    result['policies'][policy]={'source_index_sha256':hashlib.sha256((raw/policy/'evidence-index.json').read_bytes()).hexdigest(),'all':summary(measured),'cells':groups,'rows':measured}
(out/'execution-summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({p:result['policies'][p]['all'] for p in policies},indent=2))
