#!/usr/bin/env -S python3 -B
"""Bind pre-unmasking visual verdicts and summarize matched new-seed comparisons."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import random
import shutil
import statistics


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def analyze(root, verdict_path, mapping_path, baseline_path, result_path):
    report = json.loads((root/'report.json').read_text())
    plan = json.loads((root/'format-plan.json').read_text())
    cases = json.loads((root/'image-cases.json').read_text())
    frozen = json.loads(verdict_path.read_text())
    mapping = json.loads(mapping_path.read_text())
    baseline = json.loads(baseline_path.read_text())
    offsets = plan['protocol']['quality_seed_offsets']
    assert report['success'] and offsets[0] == 0 and len(offsets) == 6
    # Preserve the pre-review technical report and the exact coded judgments.
    if not (root/'report-technical.json').exists():
        shutil.copy2(root/'report.json', root/'report-technical.json')
    shutil.copy2(verdict_path, root/'blind-verdicts.json')
    shutil.copy2(mapping_path, root/'blind-mapping.json')
    shutil.copy2(Path(__file__), root/'analysis.py')
    review = dict(method='manual_visual_checklist', reviewer='Codex',
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        cases_sha256=report['cases_sha256'], scope=frozen['review_scope'],
        frozen_verdicts_sha256=digest(verdict_path), mapping_sha256=digest(mapping_path),
        original_seed_scope='Byte-identical replay; original verdicts carried forward and excluded from new-seed means.',
        formats=[])
    inverse = {(entry['size'], entry['offset']):(block, code)
               for block, row in mapping.items() for code, entry in row.items()}
    results = []
    scores = {}
    for shape in report['formats']:
        size = shape['size']
        old = next(s['quality'] for s in baseline['formats'] if s['size'] == size)
        visual = dict(size=size, passed=0, possible=len(offsets)*40, unclear=0, cases=[])
        seeds = []
        scores[size] = {c['id']:[] for c in cases['quality_cases']}
        for offset in offsets:
            per_case = {}
            for index, case in enumerate(cases['quality_cases']):
                seed = (case['seed']+offset) % 2**32
                name = 'quality-'+case['id']+(f'-seed-{seed}' if offset else '')
                raw = next(r for r in shape['records'] if r['name'] == name)
                if offset == 0:
                    assessment = next(c for c in old['cases'] if c['id'] == case['id'])
                    assert assessment['png_sha256'] == raw['png_sha256'], 'Original seed did not replay exactly'
                    verdicts, observations = assessment['verdicts'], assessment['observations']
                    source = 'previous bound review, exact original PNG replay'
                else:
                    block, code = inverse[size, offset]
                    item = frozen['sets'][block][code]['cases'][index]
                    bad, unsure = set(item.get('fail',[])), set(item.get('unclear',[]))
                    assert not bad & unsure and all(1 <= n <= 10 for n in bad | unsure)
                    verdicts = ['fail' if n in bad else 'unclear' if n in unsure else 'pass' for n in range(1,11)]
                    observations, source = item['observations'], f'label-hidden set {block}/{code}'
                value = verdicts.count('pass')
                per_case[case['id']] = value
                visual['passed'] += value
                visual['unclear'] += verdicts.count('unclear')
                visual['cases'].append(dict(id=case['id'], seed=seed, offset=offset,
                    png_sha256=raw['png_sha256'], verdicts=verdicts,
                    observations=observations, review_source=source))
                if offset:
                    scores[size][case['id']].append(value)
            seeds.append(dict(offset=offset, passed=sum(per_case.values()), possible=40, per_case=per_case))
        review['formats'].append(visual)
        new = [s['passed'] for s in seeds if s['offset']]
        results.append(dict(size=size, original_score=seeds[0]['passed'], seed_scores=seeds,
            new_mean=statistics.mean(new), new_min=min(new), new_max=max(new),
            new_sample_sd=statistics.stdev(new), measured=shape['summary'],
            case_means={name:statistics.mean(values) for name, values in scores[size].items()}))
    # Balanced, paired resampling within each fixed prompt. Intervals are
    # conditional on these four prompts, not a claim about arbitrary prompts.
    rng = random.Random(20261023)
    draws = {size:[] for size in scores}
    for _ in range(20000):
        indices = {c['id']:[rng.randrange(5) for _ in range(5)] for c in cases['quality_cases']}
        for size, rows in scores.items():
            draws[size].append(sum(sum(values[i] for i in indices[name])/5 for name, values in rows.items()))
    def interval(values):
        ordered = sorted(values)
        return [ordered[int((len(ordered)-1)*q)] for q in (.025,.975)]
    target = '512x1024'
    differences = {control:dict(target_minus_control=next(r['new_mean'] for r in results if r['size']==target)
        - next(r['new_mean'] for r in results if r['size']==control),
        conditional_95_interval=interval([a-b for a,b in zip(draws[target],draws[control])]))
        for control in scores if control != target}
    save(root/'quality-review.json', review)
    report['quality_review'] = dict(path='quality-review.json', sha256=digest(root/'quality-review.json'),
        original_replayed_images=12, new_images_reviewed=60)
    save(root/'report.json', report)
    output = dict(schema=1, study='512x1024 matched-seed follow-up', image_id=report['image_id'],
        container_id=report['container_id'], source_report=str(root/'report.json'), source_sha256=digest(root/'report.json'),
        cases_sha256=report['cases_sha256'], plan_sha256=report['plan_sha256'],
        frozen_verdicts_sha256=digest(verdict_path), mapping_sha256=digest(mapping_path),
        analysis_sha256=digest(Path(__file__)), total_images=87, original_replayed_images=12,
        new_quality_images=60, bootstrap=dict(replicates=20000,seed=20261023,
        scope='Paired within-prompt stratified resampling of five new seeds; four fixed motifs; exploratory intervals, no multiple-comparison adjustment.'),
        comparisons=differences, formats=results, visual_review=review)
    save(result_path, output)
    save(root/'checksums.json',{str(p.relative_to(root)):digest(p) for p in sorted(root.rglob('*'))
                               if p.is_file() and p.name!='checksums.json'})
    print(json.dumps(dict(formats=[{k:r[k] for k in ('size','original_score','new_mean','new_min','new_max','case_means')}
                                  for r in results],comparisons=differences),indent=2))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--verdicts',type=Path,required=True)
    p.add_argument('--mapping',type=Path,required=True)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--result',type=Path,required=True)
    a=p.parse_args();analyze(a.directory,a.verdicts,a.mapping,a.baseline,a.result)
