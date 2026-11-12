import sys
sys.dont_write_bytecode=True
sys.path.insert(0,'tools')
import json,hashlib
from pathlib import Path
from reasoning_diagnostics import analyze_run,sha
root=Path('results/strategic-20261112')
paths=[root/'native-stratified60-bounded-delimiter128-8192-dev',root/'native-stratified60-bounded-room1024-8192-dev']
reports=[]
for p in paths:
 analyze_run(p)
 reports.append({r['case_id']:r for r in json.loads((p/'report.json').read_text())['rows'] if not r['warmup']})
rows=[]
for cid,left in reports[0].items():
 right=reports[1][cid]; records=[]
 for p,r in zip(paths,[left,right]):
  a=p/r['artifact']
  request=json.loads((a/'attempt-00/request.json').read_text())
  raw=json.loads((a/'attempt-00/response.json').read_text())
  selected=json.loads((a/'response.json').read_text())
  records.append((request,raw,selected))
 q0,q1=[dict(x[0]) for x in records]
 cap0=q0.pop('max_tokens');cap1=q1.pop('max_tokens')
 if q0!=q1: raise ValueError('Unexpected request change')
 row={'case_id':cid,'first_cap':[cap0,cap1],
 'first_finish':[x[1]['choices'][0]['finish_reason'] for x in records],
 'first_reasoning_equal':records[0][1]['choices'][0]['message'].get('reasoning_content')==records[1][1]['choices'][0]['message'].get('reasoning_content'),
 'first_answer_equal':records[0][1]['choices'][0]['message'].get('content')==records[1][1]['choices'][0]['message'].get('content'),
 'first_tokens':[x[1]['usage']['total_tokens'] for x in records],
 'attempt_count':[len(x[2].get('bonsai_controller',{}).get('attempts',[])) for x in records],
 'all_tokens':[left['total_tokens'],right['total_tokens']],
 'recorded_selected_grade':[left['passed'],right['passed']]}
 rows.append(row)
result={'kind':'Passive matched completion-room mechanism analysis; no new decisions or regrading',
 'source_sha256':sha(Path(__file__)),
 'source_index_sha256':[sha(p/'evidence-index.json') for p in paths],
 'measured':len(rows),'requests_equal_except_cap':True,
 'equal_first_reasoning':sum(r['first_reasoning_equal'] for r in rows),
 'length_to_stop':sum(r['first_finish']==['length','stop'] for r in rows),
 'first_token_change':sum(r['first_tokens'][1]-r['first_tokens'][0] for r in rows),
 'all_token_change':sum(r['all_tokens'][1]-r['all_tokens'][0] for r in rows),
 'rows':rows,
 'limitations':['Retrospective mechanism only; no independence or quality guarantee.','Original selected grades are observations, not an input to the controller.','No task identifiers or grades are used to design a new routing rule.']}
p=Path('data/research/strategic-20261112/room-transition-measurement.json')
if p.exists(): raise ValueError('Refuse overwrite')
p.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
print(json.dumps([r for r in rows if r['recorded_selected_grade']==[True,False]],indent=2))
