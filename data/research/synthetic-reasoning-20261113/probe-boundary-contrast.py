#!/usr/bin/env -S python3 -B
"""Run the preregistered, excluded decoded-text boundary contrast once."""
import sys
sys.dont_write_bytecode = True
import copy
import json
import subprocess
import time
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27')
sys.path.insert(0, str(ROOT / 'tests'))
from reasoning_benchmark import post, slots, known_usage, utc, save_index
from benchmark_evidence import atomic_json, capture, digest

raw_root = ROOT / 'results/synthetic-reasoning-20261113'
plan_path = ROOT / 'data/research/synthetic-reasoning-20261113/boundary-functional-contrast-plan.json'
plan = json.loads(plan_path.read_text())
if json.loads((raw_root / 'queue.json').read_text())['status'] != 'completed':
    raise SystemExit('Frozen reference cohort must complete first')
destination = raw_root / 'boundary-functional-contrast'
destination.mkdir(exist_ok=False)
base = 'http://127.0.0.1:8090'
container = 'bonsai-reasoning-followup-dev'
report = dict(kind='excluded-functional-contrast-only', started_at=utc(),
              plan_sha256=digest(plan_path), status='running', rows=[], pairs=[], issued_calls=[])
template = dict(model='bonsai2-27b', reasoning_effort='medium', temperature=0,
                seed=4711, cache_prompt=True, max_tokens=512)
native_fields = ('accepted_reasoning_tokens_including_prefill',
                 'boundary_positions', 'accepted_marker_tokens')

def require_idle():
    current = slots(base)
    if not current or any(row.get('is_processing', True) for row in current):
        raise ValueError('Server not confirmed idle')
    return current

try:
    atomic_json(destination / 'initial-slots.json', require_idle())
    capture(destination, container, base, raw_root.name, 1)
    atomic_json(destination / 'plan.json', plan)
    for number, prompt in enumerate(plan['public_prompts'], 1):
        responses = {}
        for shape, settings in plan['settings'].items():
            for warmup in (True, False):
                require_idle()
                folder = destination / f'{number}-{shape}-{"warmup" if warmup else "probe"}'
                folder.mkdir()
                body = copy.deepcopy(template)
                body.update(settings)
                body['messages'] = [dict(role='user', content=prompt)]
                atomic_json(folder / 'request.json', body)
                call_record = dict(artifact=folder.name, cost_status='unknown')
                report['issued_calls'].append(call_record)
                atomic_json(destination / 'report.json', report)
                tick = time.monotonic()
                response = post(base, '/v1/chat/completions', body, 120)
                atomic_json(folder / 'response.json', response)
                if not known_usage(response):
                    raise ValueError('Unknown actual usage; abort without further inference')
                call_record.update(cost_status='known', generated_tokens=response['usage']['completion_tokens'])
                report['rows'].append(dict(prompt=number, shape=shape, warmup=warmup,
                    usage=response['usage'], seconds=time.monotonic()-tick, artifact=folder.name))
                atomic_json(destination / 'report.json', report)
                message = response['choices'][0]['message']
                if not isinstance(message.get('reasoning_content'), str) or not isinstance(message.get('content'), str):
                    raise ValueError('Malformed channels')
                if shape == 'active':
                    stats = response.get('reasoning_control_stats', {})
                    if any(type(stats.get(key)) is not int or stats[key] < 0 for key in native_fields):
                        raise ValueError('Missing or malformed native counters')
                    if any(stats[key] > stats[native_fields[0]] for key in native_fields[1:]):
                        raise ValueError('Inconsistent native counters')
                if not warmup:
                    responses[shape] = response
        ordinary, active = responses['ordinary'], responses['active']
        ordinary_text = ordinary['choices'][0]['message']['reasoning_content'].rstrip()
        active_text = active['choices'][0]['message']['reasoning_content'].rstrip()
        count = active['reasoning_control_stats'][native_fields[0]]
        active_choice = active['choices'][0]
        ordinary_choice = ordinary['choices'][0]
        pair = dict(prompt=number, active_accepted_reasoning_including_prefill=count,
                    active_finish_reason=active_choice['finish_reason'],
                    ordinary_finish_reason=ordinary_choice['finish_reason'],
                    active_visible_transition_observed=bool(active_choice['message']['content'].strip()),
                    decoded_active_reasoning_chars=len(active_text),
                    decoded_ordinary_reasoning_chars=len(ordinary_text),
                    active_before_hard_budget=count < 256,
                    ordinary_continues_decoded_prefix=bool(active_text) and
                        len(ordinary_text) > len(active_text) and ordinary_text.startswith(active_text))
        pair['functional_effect_established'] = (pair['active_before_hard_budget'] and
            pair['ordinary_continues_decoded_prefix'] and pair['active_visible_transition_observed'] and
            active_choice['finish_reason'] in ('stop', 'length') and ordinary_choice['finish_reason'] in ('stop', 'length'))
        report['pairs'].append(pair)
        atomic_json(destination / 'report.json', report)
    report['functional_effect_established'] = any(row['functional_effect_established'] for row in report['pairs'])
    report['status'] = 'completed'
    report['interpretation'] = ('Right-whitespace-normalized decoded-prefix evidence only. Nonempty visible text establishes the observed phase transition, including when the later answer hits its cap. No retained raw token identity, exact native stop cause, quality or performance claim.')
except Exception as error:
    report.update(status='incomplete', error=type(error).__name__ + ': ' + str(error))
finally:
    report['known_generated_tokens_excluded_calls'] = sum(row['usage']['completion_tokens'] for row in report['rows'])
    report['unknown_cost_calls'] = sum(row['cost_status'] != 'known' for row in report['issued_calls'])
    report['generated_tokens_all_excluded_calls'] = (None if report['unknown_cost_calls'] else report['known_generated_tokens_excluded_calls'])
    report['finished_at'] = utc()
    try:
        final_slots = slots(base)
        atomic_json(destination / 'final-slots.json', final_slots)
        if not final_slots or any(row.get('is_processing', True) for row in final_slots):
            raise ValueError('Final server idle state not confirmed')
        logs = subprocess.run(['podman', 'logs', container], capture_output=True, check=True)
        (destination / 'server.log').write_bytes(logs.stdout + logs.stderr)
    except Exception as error:
        report.update(status='incomplete', final_evidence_error=type(error).__name__ + ': ' + str(error))
    atomic_json(destination / 'report.json', report)
    save_index(destination, report['status'])
print(json.dumps(report, indent=2))
if report['status'] != 'completed':
    raise SystemExit(1)
