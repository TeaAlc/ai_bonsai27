"""Join frozen blind prose consensus and unchanged private software checks."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27')
raw = ROOT / 'results/ada-reasoning-sm89-20261113/remote-cohort/synthetic-reference-cohort'
review = ROOT / 'results/ada-reasoning-sm89-20261113/offline-review'
meta = ROOT / 'data/research/ada-reasoning-sm89-20261113'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
freeze = json.loads((review / 'consensus-freeze.json').read_text())
consensus_path = review / 'consensus-before-unblinding.json'
assert sha(consensus_path) == freeze['consensus_sha256']
consensus = {x['review_id']: x for x in json.loads(consensus_path.read_text())}
reused_path = review / 'reused-frozen-consensus.json'
consensus.update({x['review_id']: x for x in json.loads(reused_path.read_text())})
aliases = {x['review_id']: x['canonical_id'] for x in json.loads((review / 'private-aliases.json').read_text())}
key = json.loads((review / 'private-key.json').read_text())
answers = {x['response_id']: x for x in map(json.loads, (review / 'answers.jsonl').read_text().splitlines())}
software_path = raw / 'offline-review/software-evidence/graded/grades.json'
software = json.loads(software_path.read_text())
rows = []
for x in key:
    grade = consensus[aliases[x['review_id']]]
    assert x['answer_sha256'] == grade['answer_sha256']
    assert hashlib.sha256(answers[x['response_id']]['answer'].encode()).hexdigest() == x['answer_sha256']
    rows.append({'response_id': x['response_id'], 'case_id': x['case_id'], 'answer_sha256': x['answer_sha256'],
                 'review_id': aliases[x['review_id']], 'passed': grade['solved'] and all(v == 2 for v in grade['criterion_scores']) and not grade['critical_errors'],
                 'assessment': 'two-independent-initial-reviews-then-blind-consensus'})
for x in software:
    assert hashlib.sha256(answers[x['response_id']]['answer'].encode()).hexdigest() == x['answer_sha256']
    rows.append({'response_id': x['response_id'], 'case_id': x['case_id'], 'answer_sha256': x['answer_sha256'],
                 'passed': x['functional_result']['passed'], 'assessment': 'unchanged-restricted-executable-checks'})
fixture = json.loads((ROOT / 'tests/reasoning-data/synthetic60.json').read_text())
cases = {x['id']: x for x in fixture['cases']}
policies = ('baseline', 'bounded-delimiter')
assert len(rows) == 120 and len({x['response_id'] for x in rows}) == 120
out = {'kind': 'complete-sm89-synthetic-development-quality', 'review_limits': freeze['limitations'],
       'full_prose_pass_rule': freeze['full_pass_rule'], 'source_hashes': {str(p.relative_to(ROOT)): sha(p) for p in (consensus_path, review/'consensus-freeze.json', software_path, review/'private-key.json', review/'private-aliases.json', reused_path)}, 'policies': {}, 'paired_vs_baseline': {}, 'rows': rows}
for policy in policies:
    rr = [x for x in rows if x['response_id'].startswith(policy + ':')]
    assert {x['case_id'] for x in rr} == set(cases)
    report = json.loads((raw / policy / 'report.json').read_text())
    out['policies'][policy] = {'tasks': len(rr), 'passed': sum(x['passed'] for x in rr),
      'by_domain': {d: {'tasks': sum(cases[x['case_id']]['domain']==d for x in rr), 'passed': sum(x['passed'] for x in rr if cases[x['case_id']]['domain']==d)} for d in ('proof','software','philosophy')},
      'by_difficulty': {d: {'tasks': sum(cases[x['case_id']]['difficulty']==d for x in rr), 'passed': sum(x['passed'] for x in rr if cases[x['case_id']]['difficulty']==d)} for d in ('easy','hard')},
      'execution':report['summary'], 'evidence_index_sha256':sha(raw/policy/'evidence-index.json')}
baseline = {x['case_id']: x['passed'] for x in rows if x['response_id'].startswith('baseline:')}
for policy in policies[1:]:
    rr = [x for x in rows if x['response_id'].startswith(policy + ':')]
    losses = [x['case_id'] for x in rr if baseline[x['case_id']] and not x['passed']]
    gains = [x['case_id'] for x in rr if not baseline[x['case_id']] and x['passed']]
    out['paired_vs_baseline'][policy] = {'losses':len(losses),'gains':len(gains),'loss_case_ids':losses,'gain_case_ids':gains,'accuracy_change_pp':100*(len(gains)-len(losses))/60}
(meta/'quality-summary.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('rows','source_hashes')},indent=2))
