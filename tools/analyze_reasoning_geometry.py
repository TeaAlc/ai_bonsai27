#!/usr/bin/env -S python3 -B
"""Fixed ten-dimensional, fit-only teacher-trace geometry; no intervention."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def analyze(states, metadata):
    states=np.asarray(states,dtype=np.float64)
    if states.ndim!=2 or len(states)!=len(metadata) or not np.isfinite(states).all():
        raise ValueError('Finite aligned activation matrix required')
    fit=np.array([row['split']=='fit' for row in metadata])
    direct=np.array([row['style']=='direct' for row in metadata])
    if fit.sum()<11 or not (fit & direct).any():raise ValueError('Insufficient fit observations')
    center=states[fit].mean(axis=0)
    _,singular,right=np.linalg.svd(states[fit]-center,full_matrices=False)
    if len(singular)<10 or singular[:10].min()<=0:raise ValueError('Ten-dimensional fit rank required')
    basis=right[:10].T
    projected=(states-center)@basis
    direct_center=projected[fit & direct].mean(axis=0)
    distances=((projected-direct_center)**2).mean(axis=1)
    rows=[dict(**row,mean_squared_distance_to_fit_direct_center=float(distance))
          for row,distance in zip(metadata,distances)]
    tasks=[]
    for identity in sorted({r['id'] for r in rows if r['split']=='test'}):
        group=[r for r in rows if r['id']==identity]
        if len(group)!=6 or {(r['style'],r['boundary']) for r in group}!={(s,b) for s in ('direct','verbose','necessary') for b in (1,2)}:
            raise ValueError('Every test task needs all six states')
        values={s:[next(r['mean_squared_distance_to_fit_direct_center'] for r in group
                       if r['style']==s and r['boundary']==b) for b in (1,2)]
                for s in ('direct','verbose','necessary')}
        tasks.append(dict(id=identity,domain=group[0]['domain'],distances_by_boundary=values,
            task_mean_distance={s:float(np.mean(v)) for s,v in values.items()},
            verbose_minus_direct_by_boundary=[values['verbose'][b]-values['direct'][b] for b in (0,1)],
            necessary_minus_direct_by_boundary=[values['necessary'][b]-values['direct'][b] for b in (0,1)]))
    summaries={}
    for domain in ('all','math','code'):
        group=[t for t in tasks if domain=='all' or t['domain']==domain]
        if not group:continue
        summaries[domain]=dict(tasks=len(group),
            direct_closer_than_verbose=sum(t['task_mean_distance']['direct']<t['task_mean_distance']['verbose'] for t in group),
            necessary_no_farther_than_verbose=sum(t['task_mean_distance']['necessary']<=t['task_mean_distance']['verbose'] for t in group),
            mean_verbose_minus_direct=float(np.mean([t['task_mean_distance']['verbose']-t['task_mean_distance']['direct'] for t in group])),
            mean_necessary_minus_direct=float(np.mean([t['task_mean_distance']['necessary']-t['task_mean_distance']['direct'] for t in group])),
            by_boundary={str(b+1):dict(
                direct_closer_than_verbose=sum(t['verbose_minus_direct_by_boundary'][b]>0 for t in group),
                mean_verbose_minus_direct=float(np.mean([t['verbose_minus_direct_by_boundary'][b] for t in group])),
                mean_necessary_minus_direct=float(np.mean([t['necessary_minus_direct_by_boundary'][b] for t in group]))) for b in (0,1)})
    testrows=[r for r in rows if r['split']=='test']
    lengths=np.array([r['trace_incremental_tokens'] for r in testrows])
    testdist=np.array([r['mean_squared_distance_to_fit_direct_center'] for r in testrows])
    correlation=float(np.corrcoef(lengths,testdist)[0,1]) if lengths.std() and testdist.std() else None
    return dict(pca_dimensions=10,fit_states=int(fit.sum()),test_states=int((~fit).sum()),
        fit_explained_variance_fraction=float((singular[:10]**2).sum()/(singular**2).sum()),
        summaries=summaries,test_tasks=tasks,states=rows,
        descriptive_length_distance_correlation=correlation,
        independent_unit='task; paragraph endpoints are correlated repeated observations',
        active_projection=False,weight_training=False,quality_acceptance=False,
        token_savings=None,latency_savings=None,
        limitations=['Teacher-authored prefixes, not Bonsai-generated trajectories.',
            'Fit/test share six mathematical and six coding templates, with distinct public instances.',
            'Twelve test tasks cannot separate length, wording, domain and semantic progress reliably.',
            'Distance to a shared direct center is not correctness, confidence or causal inefficiency.',
            'Necessary controls use explicit pitfall/correction wording; style remains confounded.',
            'No projection, convex-region fitting, threshold selection or backend integration is justified.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    directory=args.capture.resolve()
    report=json.loads((directory/'report.json').read_text())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    if report['status']!='completed' or sha(directory/'activations.jsonl')!=report['activations_sha256']:
        raise ValueError('Successful checksum-bound capture required')
    vectors=[json.loads(line) for line in (directory/'activations.jsonl').read_text().splitlines()]
    metadata=json.loads((directory/'endpoint-metadata.json').read_text())
    if len(vectors)!=len(metadata) or any(v['row']!=i or v['prefix_tokens']!=metadata[i]['prefix_tokens'] for i,v in enumerate(vectors)):
        raise ValueError('Activation row/token mismatch')
    result=analyze([v['state'] for v in vectors],metadata)
    result['source_sha256']=sha(Path(__file__))
    result['capture_sha256']={p.name:sha(p) for p in [directory/'report.json',directory/'activations.jsonl',directory/'endpoint-metadata.json']}
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({key:value for key,value in result.items() if key not in ('states','test_tasks')}))


if __name__=='__main__':main()
