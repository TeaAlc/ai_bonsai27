import sys
sys.dont_write_bytecode=True
sys.path.insert(0,'tools')
import json
from pathlib import Path
from reasoning_diagnostics import analyze_run,sha
p=Path('results/strategic-20261112/native-stratified60-bounded-delimiter128-8192-dev')
analyze_run(p)
report=json.loads((p/'report.json').read_text())
rows=[]
for row in report['rows']:
 if row['warmup']: continue
 a=p/row['artifact']
 selected=json.loads((a/'response.json').read_text())
 attempts=selected['bonsai_controller']['attempts']
 if len(attempts)<2:continue
 parts=json.loads((a/'reasoning-tokenize.json').read_text())['parts']
 if len(parts)!=len(attempts): raise ValueError('Mismatched parts')
 for n,(part,attempt) in enumerate(zip(parts,attempts)):
  if n==0:continue
  rows.append({'case_id':row['case_id'],'attempt':n,'reasoning_tokens':part['count'],
    'reasoning_source':part['source'],'actual_total_tokens':attempt['response']['usage']['total_tokens'],
    'estimated_reasoning_above_1024':max(0,part['count']-1024)})
result={'kind':'Grade-free optimistic fallback reasoning-tail opportunity; not measured saving',
 'run':str(p),'source_index_sha256':sha(p/'evidence-index.json'),
 'source_sha256':sha(Path(__file__)),'fallbacks':len(rows),
 'estimated_reasoning_above_1024':sum(r['estimated_reasoning_above_1024'] for r in rows),
 'actual_fallback_total_tokens':sum(r['actual_total_tokens'] for r in rows),
 'rows':rows,'limitations':['Reasoning counts are server-retokenization estimates already included in completion usage.',
 'Assumes removing a reasoning tail while keeping answer and every other cost unchanged; not an executable policy or quality claim.',
 'A new intermediate attempt would incur fresh prompt and completion costs.','No grades select this bound.']}
out=Path('data/research/strategic-20261112/fallback-reasoning-bound-measurement.json')
if out.exists():raise ValueError('Refuse overwrite')
out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
