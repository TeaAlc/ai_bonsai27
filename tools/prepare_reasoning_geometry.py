#!/usr/bin/env -S python3 -B
"""Validate independent references and retain exact medium-thinking capture inputs."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from coding_runner import run_generated


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    data=json.loads((ROOT/'data/research/strategic-20261112/independent-geometry-cases.json').read_text())
    cases=data['cases']
    if len(cases)!=24 or len({row['prompt'] for row in cases})!=24:
        raise ValueError('Twenty-four distinct public questions required')
    checks=[];evidence=[];endpoints=[];prefixes=[]
    def post(route,body):
        request=urllib.request.Request('http://127.0.0.1:8090'+route,
            data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=15) as response: result=json.load(response)
        evidence.append(dict(route=route,request=body,response=result))
        return result
    for split in ('fit','test'):
        for domain in ('math','code'):
            if sum(row['split']==split and row['domain']==domain for row in cases)!=6:
                raise ValueError('Fixed split/domain balance required')
    # Independent cross-checks use a different computation where possible.
    for row in cases:
        if row['domain']=='code':
            check=run_generated(row['reference'],row['tests'],out/(row['id']+'.py'))
            checks.append(dict(id=row['id'],**check))
        else:
            n=7 if row['split']=='fit' else 11
            from itertools import combinations
            from fractions import Fraction
            a=n
            for _ in range(3): a=3*a+1
            expected=[sum([13]*n)-19,(n*n*n*n*n)%17,len(list(combinations(range(n),2))),a,
                      len(list(combinations(range(n+2),2))),str(Fraction(n+2+n,n*(n+2)))]
            i=int(row['id'].rsplit('-',1)[1])
            checks.append(dict(id=row['id'],passed=str(expected[i])==row['answer']))
        rendered=post('/apply-template',dict(messages=[dict(role='user',content=row['prompt'])],
            reasoning_effort='medium',add_generation_prompt=True))['prompt']
        if not rendered.endswith('<|im_start|>assistant\n<think>\n'):
            raise ValueError('Unexpected medium-thinking template endpoint')
        prompt_tokens=len(post('/tokenize',dict(content=rendered,add_special=False,parse_special=True))['tokens'])
        for style in ('direct','verbose','necessary'):
            paragraphs=row['traces'][style]
            if len(paragraphs)!=2 or any(not p or '\n' in p for p in paragraphs):
                raise ValueError('Exactly two genuine single-paragraph steps required')
            for boundary in (1,2):
                trace='\n\n'.join(paragraphs[:boundary])+'\n\n'
                prefix=rendered+trace
                tokens=post('/tokenize',dict(content=prefix,add_special=False,parse_special=True))['tokens']
                if not 0<len(tokens)<=512: raise ValueError('Complete microbatch size exceeded')
                endpoints.append(dict(row=len(endpoints),id=row['id'],split=row['split'],domain=row['domain'],
                    style=style,boundary=boundary,prefix_tokens=len(tokens),prompt_tokens=prompt_tokens,
                    trace_incremental_tokens=len(tokens)-prompt_tokens,trace_characters=len(trace),
                    prefix_sha256=hashlib.sha256(prefix.encode()).hexdigest()))
                prefixes.append(prefix)
    (out/'cases.json').write_text(json.dumps(data,indent=2)+'\n')
    (out/'reference-checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    (out/'template-evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    (out/'endpoint-metadata.json').write_text(json.dumps(endpoints,indent=2)+'\n')
    (out/'prefixes.jsonl').write_text(''.join(json.dumps(p)+'\n' for p in prefixes))
    report=dict(passed=all(c['passed'] for c in checks),cases=len(cases),endpoints=len(prefixes),
        inference_generation_calls=0,actual_generation_usage_tokens=0,
        sha256={name:sha(out/name) for name in ['cases.json','reference-checks.json','template-evidence.json',
                                              'endpoint-metadata.json','prefixes.jsonl']})
    (out/'preparation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
