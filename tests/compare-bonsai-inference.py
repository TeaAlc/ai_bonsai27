#!/usr/bin/env python3
"""Compare completed Bonsai-Inference trials against the frozen controls."""
import sys
sys.dont_write_bytecode = True

import argparse
import json
import re
import statistics
from pathlib import Path

from benchmark_evidence import atomic_json, digest
from llm_engine_reference import phase_metrics, read_plan, summary

WEIGHTS = {'decode': .35, 'prefill-4096': .35, 'prefill-30400': .15, 'vision': .15}
EXPECTED_SAMPLES = {'decode': 6, 'prefill-4096': 3, 'prefill-30400': 3, 'vision': 6,
                    'cache-hit': 3}
MARGIN = .03
EXPERIMENT_ENV_KEYS = ('BONSAI_CONCAT_TRANSPOSE', 'BONSAI_PTQ_FWHT_MMQ', 'BONSAI_MTP_SINGLE_PROPOSAL')
ROOT = Path(__file__).resolve().parents[1]
BASELINE = read_plan(ROOT / 'data/research/llm-engine-reference-v1/baseline-20261130.json')
SELECTED_REFERENCE = ROOT / 'data/research/bonsai-inference-20261201/selected-reference.json'


def verify_stream(path, row):
    markers = {}
    text, reasoning = [], []
    usage, timings, finish = {}, {}, None
    previous = 0
    with path.open() as trace:
        for line in trace:
            event = json.loads(line)
            seconds = event['seconds']
            if seconds < previous or 'done' in markers:
                raise ValueError(f'Invalid stream timestamps: {path}')
            previous = seconds
            if event['data'] == '[DONE]':
                markers['done'] = seconds
                continue
            frame = json.loads(event['data'])
            usage = frame.get('usage') or usage
            timings = frame.get('timings') or timings
            for choice in frame.get('choices', []):
                delta = choice.get('delta', {})
                visible = delta.get('content') or ''
                thought = delta.get('reasoning_content') or ''
                text.append(visible)
                reasoning.append(thought)
                if thought or visible:
                    markers.setdefault('first_generated_delta', seconds)
                    markers['last_generated_delta'] = seconds
                if visible.strip():
                    markers.setdefault('first_visible_delta', seconds)
                if choice.get('finish_reason'):
                    finish = choice['finish_reason']
                    markers['finish'] = seconds
    recorded = (row['markers_seconds'], row['usage'], row['raw_timings'], row['finish_reason'],
                row['content'], row['reasoning'], row['phases'])
    parsed = (markers, usage, timings, finish, ''.join(text), ''.join(reasoning), phase_metrics(timings))
    if 'done' not in markers or recorded != parsed:
        raise ValueError(f'Raw events and measured result differ: {path}')


def load_arm(root, groups, role):
    index_path = root / 'evidence-index.json'
    index = read_plan(index_path)
    if index['status'] != 'completed':
        raise ValueError(f'Incomplete benchmark: {root}')
    index_digest = digest(index_path)
    if role == 'reference-text' and index_digest != BASELINE['evidence_index_sha256']:
        raise ValueError('The text control differs from the archived reference evidence')
    is_vision = groups == ['vision']
    is_reference = role.startswith('reference')

    def verified(path):
        source = (root / path).resolve()
        if not source.is_relative_to(root.resolve()) or digest(source) != index['files'].get(path):
            raise ValueError(f'Invalid checksum: {source}')
        return source

    def checked(path):
        return read_plan(verified(path))

    plan = checked('plan.json')
    execution = checked('execution.json')
    overall = checked('summary.json')
    experiment_env = execution.get('experiment_env', {})
    if not isinstance(experiment_env, dict) or set(experiment_env).difference(EXPERIMENT_ENV_KEYS):
        raise ValueError(f'Unrecognized experiment environment: {root}')
    if execution['repetitions'] != 3 or overall['qualification'] != ('not_run' if is_vision else 'passed'):
        raise ValueError(f'Wrong run count or qualification status: {root}')
    if not is_vision:
        for path in ('quality/quality/summary.json', 'quality/vision/summary.json',
                     'quality/roundtrip/tool-result-response.json'):
            checked(f'run-3/{path}')
    requests = {item['id']: item['payload'] for item in plan['cases'] if item['group'] in groups}
    counts = {group: [] for group in groups}
    signatures = {}
    memory_peaks = []
    host_peaks = []
    ready = []
    metrics = {}
    vision_stage_blocks = []
    identities = []
    containers = set()
    arguments = []
    for number in range(1, 4):
        directory = f'run-{number}'
        report = checked(f'{directory}/report.json')
        block = checked(f'{directory}/summary.json')
        identity = checked(f'{directory}/identity.json')
        container = identity.get('container_id')
        if not container or container in containers or identity.get('repetition') != number:
            raise ValueError(f'Invalid fresh-container identity: {root / directory}')
        containers.add(container)
        gpu = checked(f'{directory}/gpu.json')
        logs = verified(f'{directory}/server.log').read_text()
        image = identity['image_id']
        exe = identity['executable_sha256']
        libraries = identity.get('loaded_backend_libraries')
        labels = identity['image_labels']
        container_env = identity['container']['Config']['Env']
        if any(item.startswith('LD_PRELOAD=') and item != 'LD_PRELOAD=' for item in container_env):
            raise ValueError(f'Preloaded diagnostic library in canonical evidence: {root / directory}')
        actual_env = dict(item.split('=', 1) for item in container_env
                          if item.partition('=')[0] in EXPERIMENT_ENV_KEYS)
        if actual_env != experiment_env:
            raise ValueError(f'Experiment environment differs from the execution record: {root / directory}')
        if (image != execution['image'] or identity['compute_capability'] != '12.0'
                or identity['models']['--model']['sha256'] != BASELINE['llm_weights_sha256']
                or identity['models']['--mmproj']['sha256'] != BASELINE['vision_projector_sha256']
                or not gpu['samples'] or gpu['errors']):
            raise ValueError(f'Incomplete or mismatched runtime identity: {root / directory}')
        if is_reference and (image != BASELINE['image'] or exe != BASELINE['llama_server_sha256']):
            raise ValueError(f'Mismatched reference image/executable: {root / directory}')
        if role != 'reference-text' and (not libraries or len(libraries) < 3):
            raise ValueError(f'Missing loaded backend hashes: {root / directory}')
        if not is_reference and (labels.get('io.bonsai.backend.blackwell-profile') != 'bonsai-inference'
                or labels.get('io.bonsai.git.dirty') != 'false'
                or 'Bonsai-Inference SM120 (Prism source fork)' not in logs):
            raise ValueError(f'Expected a clean Bonsai-Inference source image: {root / directory}')
        identities.append((image, exe, libraries))
        arguments.append(identity['argv'])
        if not report['passed'] or block['peak_global_mib'] > 11600:
            raise ValueError(f'Failed correctness or memory gate: {root / directory}')
        memory_peaks.append(block['peak_global_mib'])
        ready.append(block['ready_seconds'])
        status_path = f'{directory}/process-status.txt'
        if status_path in index['files']:
            status = root / status_path
            if digest(status) != index['files'][status_path]:
                raise ValueError(f'Invalid checksum: {status}')
            for line in status.read_text().splitlines():
                if line.startswith('VmHWM:'):
                    host_peaks.append(int(line.split()[1]) / 1024)
        scheduled = plan['cases'] + (plan['qualification'] if number == 3 and not is_vision else [])
        if len(report['rows']) != len(scheduled):
            raise ValueError(f'Incomplete request schedule: {root / directory}')
        for item, row in zip(scheduled, report['rows'], strict=True):
            if (row['id'], row['group'], row['warmup']) != (item['id'], item['group'], item['warmup']) or row['errors']:
                raise ValueError(f'Unqualified or out-of-order request: {root / directory}')
            request_dir = f'{directory}/{row["id"]}'
            if checked(f'{request_dir}/request.json') != item['payload']:
                raise ValueError(f'Executed request differs from the plan: {root / request_dir}')
            verify_stream(verified(f'{request_dir}/events.jsonl'), row)
            if checked(f'{request_dir}/result.json') != row:
                raise ValueError(f'Raw and collated results differ: {root / request_dir}')
        rows = [row for row in report['rows'] if row['group'] in groups and not row['warmup']]
        for row in rows:
            signature = (row['usage']['prompt_tokens'], row['usage']['completion_tokens'],
                         row['cached_prompt_tokens'], row['finish_reason'], row['content'],
                         row['reasoning'], row['raw_timings'].get('draft_n'),
                         row['raw_timings'].get('draft_n_accepted'))
            signatures.setdefault(row['id'], set()).add(signature)
        selected_metrics = summary(rows)
        for group in groups:
            samples = [row['id'] for row in rows if row['group'] == group]
            if len(samples) != EXPECTED_SAMPLES[group] or len(set(samples)) != len(samples):
                raise ValueError(f'Wrong sample count for {group}: {root / directory}')
            counts[group].append(samples)
            for name, value in selected_metrics[group]['metrics'].items():
                if value['median'] is not None:
                    metrics.setdefault(group, {}).setdefault(name, []).append(value['median'])
        if is_vision and not is_reference:
            stages = {name: re.findall(rf'Bonsai-Inference {marker}: (\d+) us', logs)
                      for name, marker in (('image_preprocess', 'image preprocess'),
                                           ('vision_encoder', 'Vision encoder'))}
            vision_stage_blocks.append(any(stages.values()))
            if not vision_stage_blocks[-1]:
                continue  # Stage markers can be absent at the measured log level.
            if any(len(values) != len(plan['cases']) for values in stages.values()):
                raise ValueError(f'Missing Vision stage times: {root / directory}')
            for name, values in stages.items():
                measured = [int(value) / 1e6 for value, item in zip(values, plan['cases'], strict=True)
                            if not item['warmup']]
                metrics['vision'].setdefault(name, []).append(statistics.median(measured))
    if any(vision_stage_blocks) and not all(vision_stage_blocks):
        raise ValueError(f'Inconsistent Vision stage coverage across blocks: {root}')
    if any(blocks[0] != blocks[1] or blocks[0] != blocks[2] for blocks in counts.values()):
        raise ValueError(f'Measured blocks use different requests: {root}')
    if any(len(values) != 1 for values in signatures.values()):
        raise ValueError(f'Greedy output changed across blocks: {root}')
    if any(identity != identities[0] for identity in identities):
        raise ValueError(f'Runtime identity changed across blocks: {root}')
    if any(argv != arguments[0] for argv in arguments):
        raise ValueError(f'Server arguments changed across blocks: {root}')
    return {'metrics': metrics, 'signatures': signatures, 'requests': requests,
            'peak_global_mib': max(memory_peaks), 'peak_process_mib': max(host_peaks, default=None),
            'ready_seconds': ready, 'evidence_sha256': [index_digest], 'identity': identities[0],
            'experiment_env': experiment_env,
            'conditions': (index['files']['plan.json'], arguments[0])}


def selected_paths(selection):
    return tuple(ROOT / selection[track]['results'] for track in ('text', 'vision'))


def verify_selected(arm, selection):
    evidence = [selection[track]['evidence_index_sha256'] for track in ('text', 'vision')]
    if arm['evidence_sha256'] != evidence or arm['identity'][0] != selection['image_id']:
        raise ValueError(f"Evidence differs from the selected {selection['selected_engine']} reference")


def range_summary(values):
    return {'median': statistics.median(values), 'min': min(values), 'max': max(values),
            'block_medians': values}


def summarise(arm, reference):
    metrics = {group: {name: range_summary(values) for name, values in group_metrics.items()}
               for group, group_metrics in arm['metrics'].items()}
    e2e = {group: metrics[group]['done'] for group in WEIGHTS}
    control = {group: statistics.median(reference['metrics'][group]['done']) for group in WEIGHTS}
    profile = {bound: sum(weight * e2e[group][bound] / control[group] for group, weight in WEIGHTS.items())
               for bound in ('median', 'min', 'max')}
    return {'groups': metrics, 'profile_ratio': profile, 'peak_global_mib': arm['peak_global_mib'],
            'peak_process_mib': arm['peak_process_mib'], 'ready_seconds': range_summary(arm['ready_seconds']),
            'experiment_env': arm['experiment_env'],
            'evidence_sha256': arm['evidence_sha256']}


def merge_tracks(text_arm, vision_arm):
    if text_arm['identity'][:2] != vision_arm['identity'][:2]:
        raise ValueError('Text and Vision arms use different runtimes')
    if text_arm['identity'][2] and text_arm['identity'][2] != vision_arm['identity'][2]:
        raise ValueError('Text and Vision arms use different backend libraries')
    if text_arm['experiment_env'] != vision_arm['experiment_env']:
        raise ValueError('Text and Vision arms use different experiment settings')
    merged = {**text_arm, 'evidence_sha256': text_arm['evidence_sha256'] + vision_arm['evidence_sha256'],
              'conditions': (text_arm['conditions'], vision_arm['conditions']),
              'peak_global_mib': max(text_arm['peak_global_mib'], vision_arm['peak_global_mib']),
              'peak_process_mib': max((arm['peak_process_mib'] for arm in (text_arm, vision_arm)
                                       if arm['peak_process_mib'] is not None), default=None)}
    for key in ('metrics', 'requests', 'signatures'):
        merged[key] = {**text_arm[key], **vision_arm[key]}
    return merged


def compare(text, vision, benchmark, candidate_vision, best=None, best_vision=None, selection=None):
    text_groups = [group for group in EXPECTED_SAMPLES if group != 'vision']
    reference = merge_tracks(load_arm(text, text_groups, 'reference-text'),
                             load_arm(vision, ['vision'], 'reference-vision'))
    candidate = merge_tracks(load_arm(benchmark, text_groups, 'candidate'),
                             load_arm(candidate_vision, ['vision'], 'candidate'))
    if reference['conditions'] != candidate['conditions']:
        raise ValueError('Frozen plan or server arguments differ from control')
    differing = sorted(path for path in reference['signatures'].keys() | candidate['signatures'].keys()
                       if reference['signatures'].get(path) != candidate['signatures'].get(path))
    report = {'reference': summarise(reference, reference),
              'candidate': summarise(candidate, reference), 'differing_output_case_ids': differing}
    if best:
        previous_arm = merge_tracks(load_arm(best, text_groups, 'best'),
                                    load_arm(best_vision, ['vision'], 'best'))
        if selection:
            verify_selected(previous_arm, selection)
        if (previous_arm['conditions'] != reference['conditions']
                or previous_arm['signatures'] != reference['signatures']):
            raise ValueError('Selected best differs from the frozen workload or output')
        previous = summarise(previous_arm, reference)
        report['best'] = previous
        candidate_result = report['candidate']['profile_ratio']
        best_result = previous['profile_ratio']
        report['gain_over_best'] = 1 - candidate_result['median'] / best_result['median']
        report['exceeds_observed_spread'] = candidate_result['max'] < best_result['min']
        report['track_regressions'] = {
            group: report['candidate']['groups'][group]['done']['median'] /
            previous['groups'][group]['done']['median'] - 1 for group in WEIGHTS
        }
        report['eligible_to_promote'] = (
            not candidate['experiment_env'] and not differing
            and report['gain_over_best'] >= MARGIN and report['exceeds_observed_spread']
            and all(value <= MARGIN for value in report['track_regressions'].values()))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--text-reference', type=Path, required=True)
    parser.add_argument('--vision-reference', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--candidate-vision', type=Path, required=True)
    parser.add_argument('--best', type=Path)
    parser.add_argument('--best-vision', type=Path)
    parser.add_argument('--use-selected-reference', action='store_true',
                        help='Use the pinned P01 text and vision evidence for best')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if bool(args.best) != bool(args.best_vision):
        parser.error('--best and --best-vision must be supplied together')
    selection = None
    if args.use_selected_reference:
        if args.best:
            parser.error('--use-selected-reference cannot be combined with --best or --best-vision')
        selection = read_plan(SELECTED_REFERENCE)
        args.best, args.best_vision = selected_paths(selection)
    report = compare(args.text_reference, args.vision_reference, args.candidate, args.candidate_vision,
                     args.best, args.best_vision, selection)
    atomic_json(args.output, report)
    if report['differing_output_case_ids']:
        sys.exit('Candidate changed greedy output, completion length or cache counters')


if __name__ == '__main__':
    main()
