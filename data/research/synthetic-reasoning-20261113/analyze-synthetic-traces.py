import sys
sys.dont_write_bytecode=True
import collections,hashlib,json,re
from pathlib import Path
ROOT=Path('/home/codex/develop/bonsai27')
raw=ROOT/'results/synthetic-reasoning-20261113'
out=ROOT/'data/research/synthetic-reasoning-20261113'
policies=('baseline','bounded-delimiter','bounded-fallback-margin12-128')
marker=re.compile(r'\b(?:wait|alternatively|however|reconsider|double.check|verify|but)\b',re.I)
def text_stats(text):
    words=re.findall(r'\w+|[^\w\s]',text)
    grams=collections.Counter(tuple(words[i:i+5]) for i in range(max(0,len(words)-4)))
    total=sum(grams.values())
    return {'characters':len(text),'reflection_marker_occurrences':len(marker.findall(text)),
            'lexical_5gram_redundancy':sum(n-1 for n in grams.values())/total if total else 0,
            'unit_notice':'Regex lexical pieces and character counts, not model tokens or correctness.'}
result={'kind':'post-hoc-descriptive-diagnostics-only',
        'notice':'No online decision or quality grading uses these patterns. All model-token costs come from actual usage.',
        'policies':{}}
baseline={}
for policy in policies:
    folder=raw/policy
    report=json.loads((folder/'report.json').read_text())
    if report['status']!='completed':raise ValueError('All references must finish first')
    rows=[]
    for row in report['rows']:
        if row['warmup']:continue
        artifact=folder/row['artifact']
        attempts=[]
        for part in sorted(artifact.glob('attempt-*')):
            body=json.loads((part/'request.json').read_text())
            response=json.loads((part/'response.json').read_text())
            choice=response['choices'][0];message=choice['message']
            reason=message.get('reasoning_content')or'';visible=message.get('content')or''
            item={'artifact':str(part.relative_to(folder)),
                  'request_sha256':hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),
                  'reasoning':text_stats(reason),'visible':text_stats(visible),
                  'completion_tokens':response['usage']['completion_tokens'],
                  'finish_reason':choice['finish_reason'],
                  'native_stats':response.get('reasoning_control_stats'),
                  'native_stop_cause':'unknown',
                  'timings':response.get('timings')}
            key=row['case_id']
            if policy=='baseline':baseline[key]=(body,reason,visible)
            else:
                original,reference_reason,reference_visible=baseline[key]
                item['same_request_as_baseline']=body==original
                if body==original:
                    item['same_reasoning_text_as_baseline']=reason==reference_reason
                    item['same_visible_text_as_baseline']=visible==reference_visible
            attempts.append(item)
        rows.append({'case_id':row['case_id'],'attempts':attempts,
                     'all_attempt_generated_tokens':row['completion_tokens'],
                     'task_seconds':row['seconds']})
    result['policies'][policy]={'source_index_sha256':hashlib.sha256((folder/'evidence-index.json').read_bytes()).hexdigest(),'rows':rows}
(out/'trace-diagnostics.json').write_text(json.dumps(result,indent=2)+'\n')
print('Saved full-cohort descriptive trace diagnostics; no quality decisions.')
