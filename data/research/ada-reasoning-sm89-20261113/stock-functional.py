import sys
sys.dont_write_bytecode=True
import ast,datetime,json,socket,subprocess,urllib.request
from pathlib import Path
ROOT=Path('/home/codex/develop/bonsai27/source')
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'tools')]
from benchmark_evidence import capture,atomic_json,finalize
from synthetic_reasoning_benchmark import assert_runtime
out=Path('/home/codex/develop/bonsai27/results/stock-functional')
out.mkdir(exist_ok=False)
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(url):
 with opener.open(url,timeout=10) as response:return json.load(response)
addresses=['127.0.0.1','[::1]']
for address in subprocess.check_output(['hostname','-I'],text=True).split():
 if ':' not in address and not address.startswith('127.'):addresses.append(address);break
health={host:get('http://'+host+':8090/health') for host in addresses}
atomic_json(out/'network-health.json',health)
capture(out,'bonsai-sm89-stock-functional','http://127.0.0.1:8090','sm89-stock-functional-20261113',1)
identity=json.loads((out/'identity.json').read_text());assert_runtime(identity)
assert identity['compute_capability']=='8.9'
cases=[('arithmetic','What is 17 times 19? Return only the integer.',lambda a:a.strip()=='323'),('unicode','Copy exactly this text and nothing else: Grüße, Größe, Straße.',lambda a:a.strip()=='Grüße, Größe, Straße.'),('python-syntax','Write a Python function double(x) that returns twice x. Return only Python source, without Markdown.',lambda a:bool(ast.parse(a).body))]
rows=[]
for name,prompt,check in cases:
 state=get('http://127.0.0.1:8090/slots');atomic_json(out/(name+'-slots-before.json'),state)
 assert state and not any(s.get('is_processing',True) for s in state)
 body={'model':'bonsai2-27b','messages':[{'role':'user','content':prompt}],'max_tokens':512,'reasoning_effort':'medium','temperature':0,'seed':4711,'cache_prompt':True,'chat_template_kwargs':{'enable_thinking':True}}
 atomic_json(out/(name+'-request.json'),body)
 request=urllib.request.Request('http://127.0.0.1:8090/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json'})
 with opener.open(request,timeout=180) as response:raw=json.load(response)
 atomic_json(out/(name+'-response.json'),raw)
 choice=raw['choices'][0];message=choice['message'];answer=message.get('content')or''
 valid=choice['finish_reason']=='stop' and bool(message.get('reasoning_content')) and check(answer)
 usage=raw['usage'];assert usage['prompt_tokens']+usage['completion_tokens']==usage['total_tokens']
 rows.append({'name':name,'passed':valid,'completion_tokens':usage['completion_tokens'],'reasoning_nonempty':bool(message.get('reasoning_content'))})
 if not valid:break
atomic_json(out/'report.json',{'kind':'excluded-functional-only','notice':'Compilation concurrent; no comparable timing measurement. Python source syntax checked, not executed.','network_addresses':addresses,'rows':rows,'passed':len(rows)==len(cases) and all(r['passed'] for r in rows)})
(out/'server.log').write_bytes(subprocess.check_output(['podman','logs','bonsai-sm89-stock-functional'],stderr=subprocess.STDOUT))
atomic_json(out/'final-slots.json',get('http://127.0.0.1:8090/slots'))
finalize(out,'completed' if len(rows)==len(cases) and all(r['passed'] for r in rows) else 'failed',0 if len(rows)==len(cases) and all(r['passed'] for r in rows) else 1)
print(json.dumps(rows))
