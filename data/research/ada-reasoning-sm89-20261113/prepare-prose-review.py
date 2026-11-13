import sys
sys.dont_write_bytecode=True
import hashlib,json
from pathlib import Path
ROOT=Path('/home/codex/develop/bonsai27');sys.path.insert(0,str(ROOT/'tools'))
from synthetic_reasoning_suite import blinded_packet
raw=ROOT/'results/ada-reasoning-sm89-20261113/remote-cohort/synthetic-reference-cohort'
out=ROOT/'results/ada-reasoning-sm89-20261113/offline-review';out.mkdir(exist_ok=False)
fixture=json.loads((ROOT/'tests/reasoning-data/synthetic60.json').read_text())
previous=ROOT/'results/synthetic-reasoning-20261113/offline-review'
consensus_path=previous/'consensus-before-unblinding.json'
freeze=json.loads((previous/'consensus-freeze.json').read_text())
assert hashlib.sha256(consensus_path.read_bytes()).hexdigest()==freeze['consensus_sha256']
prior={ (x['task_sha256'],x['answer_sha256']):x for x in json.loads(consensus_path.read_text()) }
answers=[]
for policy in ('baseline','bounded-delimiter'):
 folder=raw/policy;report=json.loads((folder/'report.json').read_text());assert report['status']=='completed'
 for row in report['rows']:
  if row['warmup']:continue
  response=json.loads((folder/row['artifact']/'response.json').read_text())
  answers.append({'response_id':policy+':'+row['case_id'],'case_id':row['case_id'],'answer':response['choices'][0]['message'].get('content') or ''})
packet,key=blinded_packet(fixture,answers)
unique=[];aliases=[];reuse=[];seen={}
for row in packet:
 signature=(row['task_sha256'],row['answer_sha256'])
 if signature not in seen:
  seen[signature]=row['review_id']
  if signature in prior:
   grade=dict(prior[signature]);grade['review_id']=row['review_id'];reuse.append(grade)
  else:unique.append(row)
 aliases.append({'review_id':row['review_id'],'canonical_id':seen[signature]})
for name,data in [('packet.json',unique),('private-key.json',key),('private-aliases.json',aliases),('reused-frozen-consensus.json',reuse)]:
 (out/name).write_text(json.dumps(data,indent=2)+'\n')
(out/'answers.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in answers))
for offset in range(0,len(unique),10):(out/f'batch-{offset//10+1:02d}.json').write_text(json.dumps(unique[offset:offset+10],indent=2)+'\n')
disclosure={'kind':'metadata-anonymized-synthetic-development-review','all_answers':len(answers),'all_prose':len(packet),'new_unique_units':len(unique),'reused_exact_task_answer_hash_units':len(reuse),'prior_consensus_sha256':freeze['consensus_sha256'],'reuse_rule':'Only exact task_sha256 AND answer_sha256 match from pre-existing frozen adjudicated grades; all aliases retained. No outcome selection.','limits':'Reviewers have prior aggregate execution context and have reviewed other answers to the same authored tasks. Not a fully context-blind independent holdout.'}
(out/'review-disclosure.json').write_text(json.dumps(disclosure,indent=2)+'\n');print(json.dumps(disclosure))
