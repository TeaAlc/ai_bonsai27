#!/usr/bin/env -S python3 -B
"""Paired, warmed development/holdout screening; never a 0.5pp quality proof."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import json
import math
import os
import re
import signal
import shutil
import statistics
import subprocess
import threading
import time
import urllib.request
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from reasoning_policy import POLICIES, apply_policy
from reasoning_fallback import (CONTROLLERS, VARIANTS, EXPERIMENTS, PROFILES, CONTINUATIONS, MARKERS, NATIVE, PLANNING, ROOM,
                                   IDLE_GATED, run as run_controller, replay as replay_controller)
from reasoning_confidence import inspect_windows
from api_http import urlopen
from benchmark_evidence import atomic_json, capture, digest
from coding_runner import run_generated

RUNTIME_FLAGS = {'--ctx-size': '32000', '--device': 'CUDA0', '--override-tensor': '.*=CUDA0',
                 '--flash-attn': 'on', '--cache-type-k': 'q8_0', '--cache-type-v': 'q8_0',
                 '--spec-type': 'draft-mtp', '--spec-draft-n-max': '2',
                 '--spec-draft-device': 'CUDA0', '--spec-draft-type-k': 'q8_0', '--spec-draft-type-v': 'q8_0'}
GRADER_VERSION = 2
CONTROLLER_WARMUP_V1 = {'id': 'controller/warmup/boolean', 'family': 'bbh', 'split': 'warmup',
                     'prompt': 'Evaluate: True and not False', 'answer': 'True'}
CONTROLLER_WARMUP = dict(CONTROLLER_WARMUP_V1, prompt=CONTROLLER_WARMUP_V1['prompt'] +
    '\nPut only the final answer (number, choice label, or True/False) on the last line.')
# The first archived runner used strict numbers, before percentage normalization.
STRICT_GRADER_SOURCE = '9a0d7b43a7c140ba1002c37fcd59dcdf889bef717bfae5322c6ee3a545fa1084'


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def known_usage(response):
    """Only complete nonnegative, reconciled API counters may be charged."""
    usage = response.get('usage', {})
    keys = ('prompt_tokens', 'completion_tokens', 'total_tokens')
    return (all(type(usage.get(key)) is int and usage[key] >= 0 for key in keys)
            and usage['prompt_tokens'] + usage['completion_tokens'] == usage['total_tokens'])


def telemetry(stop, samples):
    smi = '/usr/lib/wsl/lib/nvidia-smi' if Path('/usr/lib/wsl/lib/nvidia-smi').exists() else shutil.which('nvidia-smi')
    if not smi:
        return
    while not stop.is_set():
        try:
            result = subprocess.run([smi, '-i', '0', '--query-gpu=uuid,memory.used,utilization.gpu,temperature.gpu,power.draw',
                                     '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=2)
            samples.append({'at': utc(), 'returncode': result.returncode, 'csv': result.stdout.strip(),
                            'host_load_average_1_5_15_minutes': list(os.getloadavg())})
        except subprocess.TimeoutExpired:
            samples.append({'at': utc(), 'error': 'telemetry timeout'})
        stop.wait(2)


def post(base, path, body, timeout):
    request = urllib.request.Request(base + path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urlopen(request, timeout=max(0.1, timeout)) as response:
        return json.load(response)


def slots(base):
    with urlopen(base.rstrip('/') + '/slots', timeout=3) as response:
        return json.load(response)


def final_line(answer):
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    return lines[-1].strip('`*$ ').removeprefix('Answer:').strip() if lines else ''


def grade(case, answer, directory, timeout=15, version=GRADER_VERSION):
    if case['family'] == 'humaneval':
        blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
        code = blocks[0] if len(blocks) == 1 else answer.strip() if not blocks else ''
        return run_generated(code, case['tests'] + '\ncheck(' + case['entry_point'] + ')',
                             directory / 'generated.py', timeout=timeout)
    actual = final_line(answer)
    expected = case['answer']
    if case['family'] == 'math500':
        # Exact integer subset only. No expression evaluation, rounding, or
        # searching reasoning for a matching number; +7 and leading zeros work.
        actual = answer.strip().splitlines()[-1].strip() if answer.strip() else ''
        try:
            passed = bool(re.fullmatch(r'[+-]?[0-9]+', actual)) and int(actual) == int(expected)
        except ValueError:
            passed = False
    elif case['family'] == 'gsm8k':
        try:
            # Parse only a complete numeric final line, never a convenient number
            # somewhere in the reasoning or an unsafe generated expression.
            numeric = actual.replace(',', '').removeprefix('$')
            # A percentage mentioned in the story does not make a count answer
            # a percentage. Accept '%' only for an explicit percentage question.
            pattern = r'percent|%' if version == 1 else r'\b(?:what|how)\s+(?:percentage|percent)\b'
            if version > 0 and re.search(pattern, case.get('prompt', ''), re.I):
                numeric = numeric.removesuffix('%')
            passed = Decimal(numeric) == Decimal(expected.replace(',', ''))
        except InvalidOperation:
            passed = False
    else:
        passed = actual.strip('(). ').casefold() == expected.strip('(). ').casefold()
    return {'passed': passed, 'actual': actual, 'expected': expected}


def summarize(rows, expected_count, run_status='completed', include_strata=True):
    measured = [row for row in rows if not row['warmup']]
    policies = list(dict.fromkeys(row['policy'] for row in measured))
    groups = {policy: [row for row in measured if row['policy'] == policy] for policy in policies}
    totals = {}
    for policy, group in groups.items():
        totals[policy] = {'cases': len(group), 'correct': sum(row['passed'] for row in group)}
        for key in ('prompt_tokens', 'completion_tokens', 'total_tokens', 'cached_tokens', 'reasoning_tokens'):
            values = [row.get(key) for row in group]
            totals[policy][key] = sum(values) if all(isinstance(x, (int, float)) for x in values) else None
        totals[policy]['wall_seconds'] = sum(row['seconds'] for row in group)
        times = sorted(row['seconds'] for row in group)
        totals[policy]['median_seconds'] = statistics.median(times) if times else None
        totals[policy]['p95_seconds'] = times[math.ceil(.95 * len(times)) - 1] if times else None
        cached, prompt = totals[policy]['cached_tokens'], totals[policy]['prompt_tokens']
        totals[policy]['weighted_cache_hit_rate'] = cached / prompt if cached is not None and prompt else None
        totals[policy]['score_percent'] = 100 * totals[policy]['correct'] / expected_count
        totals[policy]['wall_output_tokens_per_second'] = totals[policy]['completion_tokens'] / totals[policy]['wall_seconds'] if totals[policy]['completion_tokens'] is not None and totals[policy]['wall_seconds'] else None
        totals[policy]['reasoning_token_sources'] = sorted(set(row['reasoning_tokens_source'] for row in group))
        for name, numerator, denominator in (('server_decode_tokens_per_second', 'predicted_n', 'predicted_ms'),
                                              ('draft_acceptance_rate', 'draft_n_accepted', 'draft_n')):
            timings = [row.get('server_timings') or {} for row in group]
            numerators = [item.get(numerator) for item in timings]
            denominators = [item.get(denominator) for item in timings]
            totals[policy][name] = (sum(numerators) / sum(denominators) * (1000 if denominator.endswith('_ms') else 1)
                                   if all(isinstance(x, (int, float)) for x in numerators + denominators)
                                   and sum(denominators) else None)
    comparison = {}
    if len(policies) == 2:
        baseline, candidate = groups.get('baseline', []), groups[[x for x in policies if x != 'baseline'][0]]
        by_id = {row['case_id']: row for row in baseline}
        pairs = [(by_id[row['case_id']], row) for row in candidate if row['case_id'] in by_id]
        losses = sum(a['passed'] and not b['passed'] for a, b in pairs)
        comparison = {'paired_cases': len(pairs), 'regressions': losses,
                      'wins': sum(not a['passed'] and b['passed'] for a, b in pairs),
                      'common_failures': sum(not a['passed'] and not b['passed'] for a, b in pairs),
                      'quality_claim': 'Small-sample screen only; 0.5 percentage point noninferiority is unproven.',
                      'zero_loss_one_sided_95pct_upper': 1 - .05 ** (1 / len(pairs)) if pairs and losses == 0 else None}
        complete_pairs = len(pairs) == expected_count
        for key in ('completion_tokens', 'total_tokens', 'seconds'):
            left = [a.get(key) for a, _ in pairs]
            right = [b.get(key) for _, b in pairs]
            comparison[key + '_reduction'] = (1 - sum(right) / sum(left)) if complete_pairs and all(isinstance(x, (int, float)) for x in left + right) and sum(left) else None
        comparison['screen_gate_passed'] = (run_status == 'completed' and complete_pairs and losses == 0 and
            all(row.get('normal_completion', True) for row in measured) and
            comparison.get('total_tokens_reduction') is not None and comparison['total_tokens_reduction'] >= .5 and
            comparison.get('seconds_reduction') is not None and comparison['seconds_reduction'] > 0)
    result = {'totals': totals, 'comparison': comparison}
    if include_strata and any(row.get('difficulty') for row in measured):
        result['by_difficulty'] = {}
        for difficulty in ('easy', 'medium', 'hard'):
            subset = [row for row in rows if row.get('difficulty') == difficulty]
            count = expected_count // 3
            result['by_difficulty'][difficulty] = summarize(subset, count, run_status, False)
    return result


def validate_fixtures(fixtures, split):
    cases = [row for row in fixtures['cases'] if row['split'] == split]
    warmups = [row for row in fixtures['cases'] if row['split'] == 'warmup']
    if len({row['id'] for row in fixtures['cases']}) != len(fixtures['cases']):
        raise ValueError('Duplicate fixture IDs')
    if set(fixtures.get('excluded_ids', ())).intersection(row['id'] for row in fixtures['cases']):
        raise ValueError('Excluded historical ID reintroduced')
    factor = 2 if fixtures.get('schema_version') == 3 else 1
    if factor == 2:
        from reasoning_suite import expanded_suite
        if split != 'dev' or fixtures != expanded_suite():
            raise ValueError('120-task fixtures must exactly preserve the frozen expansion')
    if fixtures.get('schema_version') not in (2, 3):
        if len(cases) != 20 or len(warmups) != 4:
            raise ValueError('Legacy fixtures require 20 tasks and four warmups')
        return
    if len(cases) != 60 * factor or len(warmups) != 15:
        raise ValueError('Stratified fixtures require the declared 60/120 tasks and 15 warmups')
    quotas = {key: value * factor for key, value in
              {'humaneval': 6, 'math500': 6, 'gsm8k': 2, 'bbh': 4, 'arc': 2}.items()}
    for difficulty in ('easy', 'medium', 'hard'):
        tier = [row for row in cases if row.get('difficulty') == difficulty]
        if len(tier) != 20 * factor or any(sum(row['family'] == family for row in tier) != count for family, count in quotas.items()):
            raise ValueError('Each tier requires 20 tasks with six coding tasks and the frozen family quotas')
        if any(sum(row['family'] == family and row.get('difficulty') == difficulty for row in warmups) != 1 for family in quotas):
            raise ValueError('Each tested family and difficulty requires an excluded warmup')
        math_rows = [row for row in tier if row['family'] == 'math500']
        expected = {'easy': {1: 3, 2: 3}, 'medium': {3: 6}, 'hard': {4: 3, 5: 3}}[difficulty]
        expected = {level: count * factor for level, count in expected.items()}
        if {level: sum(row.get('published_level') == level for row in math_rows) for level in expected} != expected:
            raise ValueError('Wrong published MATH level balance')
    if any(not row.get('difficulty_reason') or row.get('difficulty_method') not in ('published_level', 'structural_rubric') for row in cases + warmups):
        raise ValueError('Missing difficulty provenance')


def save_index(directory, status):
    files = {str(path.relative_to(directory)): digest(path) for path in sorted(directory.rglob('*'))
             if path.is_file() and path.name not in ('evidence-index.json', 'benchmark-index.json')}
    atomic_json(directory / 'evidence-index.json', {'schema_version': 1, 'status': status, 'files': files})


def audit(directory):
    index = json.loads((directory / 'evidence-index.json').read_text())
    if index['status'] != 'completed':
        raise ValueError('Incomplete run')
    for name, expected in index['files'].items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory.resolve()) or digest(path) != expected:
            raise ValueError('Changed or escaped evidence: ' + name)
    required = {'report.json', 'identity.json', 'server.log', 'gpu-telemetry.json', 'sources.json', 'plan.json'}
    if not required.issubset(index['files']):
        raise ValueError('Missing mandatory evidence')
    identity = json.loads((directory / 'identity.json').read_text())
    argv = identity['argv']
    for flag, value in RUNTIME_FLAGS.items():
        if flag not in argv or argv[argv.index(flag) + 1] != value:
            raise ValueError('Wrong runtime contract: ' + flag)
    if '--no-mmproj-offload' not in argv:
        raise ValueError('Vision projector must remain on CPU')
    if (identity['container_id'] != identity['container']['Id'] or
            identity['image_id'].removeprefix('sha256:') != identity['container']['Image'].removeprefix('sha256:')):
        raise ValueError('Mixed container/image identity')
    report = json.loads((directory / 'report.json').read_text())
    if type(report.get('max_tokens', 4096)) is not int or report.get('max_tokens', 4096) not in (4096, 8192):
        raise ValueError('Invalid recorded completion cap')
    if report['status'] != 'completed' or len(report['rows']) != report['expected_requests']:
        raise ValueError('Missing planned requests')
    plan = json.loads((directory / 'plan.json').read_text())
    actual_plan = [{'case_id': row['case_id'], 'policy': row['policy'], 'warmup': row['warmup']} for row in report['rows']]
    if plan != actual_plan or len({(x['case_id'], x['policy']) for x in plan}) != len(plan):
        raise ValueError('Changed or duplicated request plan')
    sources = json.loads((directory / 'sources.json').read_text())
    fixtures_path = directory / 'fixtures.json'
    grader_version = report.get('grader_version', 0 if sources.get('tests/reasoning_benchmark.py') == STRICT_GRADER_SOURCE else 1)
    if grader_version not in (0, 1, GRADER_VERSION):
        raise ValueError('Unknown grader version')
    if grader_version == GRADER_VERSION:
        extra = {'initial-slots.json', 'final-slots.json', 'grader-image.json', 'fixtures.json'}
        if not extra.issubset(index['files']) or report.get('server_idle_after_run') is not True:
            raise ValueError('Missing idle-server or grader-image evidence')
        for name in ('initial-slots.json', 'final-slots.json'):
            states = json.loads((directory / name).read_text())
            if not states or any(slot.get('is_processing', True) for slot in states):
                raise ValueError('Server was not idle at comparison boundary')
        for name, expected in sources.items():
            snapshot = directory / 'source-snapshot' / name
            if digest(snapshot) != expected or str(snapshot.relative_to(directory)) not in index['files']:
                raise ValueError('Source snapshot mismatch')
    if not fixtures_path.exists():
        fixtures_path = ROOT / 'tests/reasoning-data/cases.json'
    if digest(fixtures_path) != sources[report.get('fixture_source', 'tests/reasoning-data/cases.json')]:
        raise ValueError('Fixture source mismatch')
    fixtures = json.loads(fixtures_path.read_text())
    if fixtures.get('schema_version') in (2, 3):
        validate_fixtures(fixtures, report['split'])
    cases = {case['id']: case for case in fixtures['cases']}
    selected = [case for case in fixtures['cases'] if case['split'] in ('warmup', report['split'])]
    if report.get('controller_priming'):
        if report['candidate'] not in CONTROLLERS:
            raise ValueError('Unexpected controller priming')
        version = report.get('controller_priming_version', 1)
        if version not in (1, 2):
            raise ValueError('Unknown controller priming version')
        priming = CONTROLLER_WARMUP if version == 2 else CONTROLLER_WARMUP_V1
        cases[priming['id']] = priming
        selected.append(priming)
    policies = (report['candidate'],) if report.get('single_policy') else ('baseline', report['candidate'])
    if report.get('single_policy') and report['single_policy'] != report['candidate']:
        raise ValueError('Single-policy identity mismatch')
    expected_pairs = {(case['id'], policy) for case in selected for policy in policies}
    if {(x['case_id'], x['policy']) for x in plan} != expected_pairs:
        raise ValueError('Plan does not cover the frozen split')
    if type(report.get('cache_prompt', False)) is not bool:
        raise ValueError('Invalid recorded cache setting')
    for row in report['rows']:
        case = cases[row['case_id']]
        artifact = directory / row['artifact']
        if not artifact.resolve().is_relative_to(directory.resolve()):
            raise ValueError('Escaped request artifact')
        request = json.loads((artifact / 'request.json').read_text())
        expected_request = apply_policy({'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': case['prompt']}],
                                         'reasoning_effort': 'medium', 'max_tokens': report.get('max_tokens', 4096), 'temperature': 0,
                                         'seed': 4711, 'cache_prompt': report.get('cache_prompt', False)},
                                        'baseline' if row['policy'] in CONTROLLERS else row['policy'], report['budget'])
        if report.get('observe_confidence'):
            if report.get('single_policy') != 'baseline' or 'tools/reasoning_confidence.py' not in sources:
                raise ValueError('Invalid passive observation configuration')
            expected_request.update(logprobs=True, top_logprobs=20)
        if request != expected_request:
            raise ValueError('Request policy mismatch')
        if (request['reasoning_effort'] != 'medium' or request['max_tokens'] != report.get('max_tokens', 4096) or
                request['temperature'] != 0 or request['seed'] != 4711 or request['cache_prompt'] is not report.get('cache_prompt', False)):
            raise ValueError('Changed inference contract')
        if row['warmup'] != (case['split'] == 'warmup') or row['family'] != case['family']:
            raise ValueError('Changed case metadata')
        if row.get('difficulty') != case.get('difficulty'):
            raise ValueError('Changed difficulty metadata')
        raw = json.loads((directory / row['artifact'] / 'response.json').read_text())
        if report.get('observe_confidence'):
            confidence_path = artifact / 'confidence.json'
            if str(confidence_path.relative_to(directory)) not in index['files'] or json.loads(confidence_path.read_text()) != inspect_windows(raw):
                raise ValueError('Changed passive confidence observation')
        if row['policy'] in CONTROLLERS:
            replay_controller(request, row['policy'], raw, report['budget'])
            if 'tools/strategic_reasoning.py' not in sources:
                raise ValueError('Missing controller source identity')
            if row['policy'] in VARIANTS and 'tools/reasoning_variants.py' not in sources:
                raise ValueError('Missing variant source identity')
            if row['policy'] in EXPERIMENTS and 'tools/reasoning_experiments.py' not in sources:
                raise ValueError('Missing experiment source identity')
            if row['policy'] in PROFILES and 'tools/reasoning_profiles.py' not in sources:
                raise ValueError('Missing profile source identity')
            if row['policy'] in PLANNING + ROOM and any('tools/' + name not in sources for name in
                    ('reasoning_planning.py', 'reasoning_code_exit.py', 'reasoning_profiles.py', 'reasoning_native.py')):
                raise ValueError('Missing planning or room dependency identity')
            if row['policy'] in ROOM and 'tools/reasoning_room.py' not in sources:
                raise ValueError('Missing completion room source identity')
            if row['policy'] in NATIVE and 'tools/reasoning_native.py' not in sources:
                raise ValueError('Missing native policy source')
            if row['policy'] in MARKERS and 'tools/reasoning_sampling.py' not in sources:
                raise ValueError('Missing marker policy source')
            if row['policy'] in CONTINUATIONS and any(name not in sources for name in
                    ('tools/reasoning_controllers.py', 'tools/reasoning_continuation.py')):
                raise ValueError('Missing continuation source identity')
            for i, attempt in enumerate(raw['bonsai_controller']['attempts']):
                if row['policy'] in IDLE_GATED and i > 0:
                    idle_path = artifact / f'attempt-{i:02d}' / 'before-retry-slots.json'
                    if str(idle_path.relative_to(directory)) not in index['files']:
                        raise ValueError('Missing indexed retry idle observation')
                    idle_state = json.loads(idle_path.read_text())
                    if not idle_state or any(slot.get('is_processing', True) for slot in idle_state):
                        raise ValueError('Retry was not confirmed idle')
                for name in ('request', 'response'):
                    path = artifact / f'attempt-{i:02d}' / (name + '.json')
                    if str(path.relative_to(directory)) not in index['files'] or json.loads(path.read_text()) != attempt[name]:
                        raise ValueError('Controller raw attempt mismatch')
        for name in ('request.json', 'response.json', 'grade.json'):
            if str(Path(row['artifact']) / name) not in index['files']:
                raise ValueError('Unindexed request evidence')
        if row.get('server_timings') != raw.get('timings'):
            raise ValueError('Decode timing mismatch')
        choice = raw['choices'][0]
        message = choice['message']
        normal = choice['finish_reason'] == 'stop' and bool((message.get('content') or '').strip()) and bool((message.get('reasoning_content') or '').strip())
        quality = json.loads((artifact / 'grade.json').read_text())
        if not normal or not row['normal_completion'] or row['passed'] != bool(quality['passed']):
            raise ValueError('Completion or grade mismatch')
        if case['family'] != 'humaneval' and row['passed'] != grade(case, message['content'], artifact, version=grader_version)['passed']:
            raise ValueError('Answer grading mismatch')
        usage = raw['usage']
        for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
            if row[key] != usage[key]:
                raise ValueError('Usage mismatch')
        if row['completion_tokens'] + row['prompt_tokens'] != row['total_tokens']:
            raise ValueError('Usage does not reconcile')
        if row['cached_tokens'] != usage.get('prompt_tokens_details', {}).get('cached_tokens'):
            raise ValueError('Cache counter mismatch')
        if row['reasoning_tokens_source'] in ('server_retokenization_estimate', 'api_and_server_retokenization_estimate'):
            estimate = json.loads((artifact / 'reasoning-tokenize.json').read_text())
            if 'parts' in estimate:
                total = sum(part['count'] for part in estimate['parts'])
                attempts = raw.get('bonsai_controller', {}).get('attempts', [{'response': raw}])
                if len(attempts) != len(estimate['parts']):
                    raise ValueError('Reasoning attempt count mismatch')
                for attempt, part in zip(attempts, estimate['parts']):
                    actual = attempt['response']['usage'].get('completion_tokens_details', {}).get('reasoning_tokens')
                    if actual is not None:
                        if part != {'source': 'api', 'count': actual}:
                            raise ValueError('Changed actual reasoning counter')
                    elif part['source'] != 'server_retokenization_estimate' or part['count'] != len(part['tokenization']['tokens']):
                        raise ValueError('Changed reasoning estimate')
            else:
                total = len(estimate['tokens'])
            if row['reasoning_tokens'] != total:
                raise ValueError('Reasoning estimate mismatch')
        elif row['reasoning_tokens_source'] == 'api':
            if row['reasoning_tokens'] != usage.get('completion_tokens_details', {}).get('reasoning_tokens'):
                raise ValueError('Reasoning counter mismatch')
    calculated = summarize(report['rows'], report['cases_per_policy'])
    # Schema 1's first run preceded the additional decode/draft summaries.
    for policy, total in calculated['totals'].items():
        for optional in ('server_decode_tokens_per_second', 'draft_acceptance_rate'):
            if optional not in report['summary']['totals'][policy]:
                total.pop(optional)
    if report['summary']['comparison'].get('quality_claim') == 'Development screen only; 0.5 percentage point noninferiority is unproven.':
        calculated['comparison']['quality_claim'] = report['summary']['comparison']['quality_claim']
    if calculated != report['summary']:
        raise ValueError('Summary mismatch')
    return {'status': 'passed', 'requests': len(report['rows'])}


def build_plan(cases, warmups, candidate, single_policy=False):
    plan = []
    for warmup, selection in ((True, warmups), (False, cases)):
        for i, case in enumerate(selection):
            policies = (candidate,) if single_policy else (('baseline', candidate) if i % 2 == 0 else (candidate, 'baseline'))
            plan.extend((case, policy, warmup) for policy in policies)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default=os.environ.get('BONSAI_BASE_URL', 'http://127.0.0.1:8080'))
    parser.add_argument('--container', default=os.environ.get('BONSAI_TEST_CONTAINER'))
    parser.add_argument('--candidate', choices=POLICIES[1:] + CONTROLLERS, default='compact')
    parser.add_argument('--single-policy', choices=POLICIES + CONTROLLERS,
                        help='Run one configuration on all 60 tasks within its own 20-minute ceiling')
    parser.add_argument('--observe-confidence', action='store_true',
                        help='Passive top-20 observation; requires --single-policy baseline; never changes stopping')
    parser.add_argument('--cache-prompt', action='store_true',
                        help='Enable native prefix caching consistently for every arm in the cohort')
    parser.add_argument('--budget', type=int, help='Default: 32 for controllers; 512 for request policies')
    parser.add_argument('--split', choices=('dev', 'holdout'), default='dev')
    parser.add_argument('--fixtures', type=Path, default=ROOT / 'tests/reasoning-data/stratified60.json')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--deadline-seconds', type=int, default=1200)
    parser.add_argument('--request-timeout', type=int, default=90)
    parser.add_argument('--max-tokens', type=int, choices=(4096, 8192), default=4096,
                        help='Combined reasoning and visible-answer completion cap')
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    if args.single_policy:
        args.candidate = args.single_policy
    if args.budget is None:
        args.budget = 32 if args.candidate in CONTROLLERS else 512
    if args.audit:
        print(json.dumps(audit(args.audit)))
        return
    if args.observe_confidence and args.single_policy != 'baseline':
        parser.error('--observe-confidence requires --single-policy baseline')
    if not args.container or not args.output:
        parser.error('--container and --output are required for identified measurements')
    if not 60 <= args.deadline_seconds <= 2400 or not 1 <= args.request_timeout <= 240:
        parser.error('Deadline must be 60–2400 seconds; request timeout 1–240 seconds')
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    deadline = started + args.deadline_seconds
    fixture_path = args.fixtures.resolve()
    if not fixture_path.is_relative_to(ROOT):
        parser.error('--fixtures must be inside this repository for source snapshots')
    fixtures = json.loads(fixture_path.read_text())
    cases = [row for row in fixtures['cases'] if row['split'] == args.split]
    warmups = [row for row in fixtures['cases'] if row['split'] == 'warmup']
    validate_fixtures(fixtures, args.split)
    if len(cases) <= 60 and args.deadline_seconds > 1200:
        parser.error('Suites of at most 60 tasks retain the 1200-second ceiling')
    if args.candidate in CONTROLLERS:
        # The ordinary BBH warmup can be a date task and bypass the conservative
        # controller. Explicitly warm the fast boolean route before timings.
        warmups = [CONTROLLER_WARMUP] + warmups
    # AB/BA order alternates by case. All shape-family warmups precede timings.
    plan = build_plan(cases, warmups, args.candidate, bool(args.single_policy))
    report = {'schema_version': 1, 'started_at': utc(), 'status': 'running', 'split': args.split,
              'grader_version': GRADER_VERSION,
              'fixture_source': str(fixture_path.relative_to(ROOT)),
              'controller_priming': args.candidate in CONTROLLERS,
              'controller_priming_version': 2,
              'candidate': args.candidate, 'budget': args.budget, 'max_tokens': args.max_tokens, 'cases_per_policy': len(cases),
              'single_policy': args.single_policy,
              'observe_confidence': args.observe_confidence,
              'expected_requests': len(plan), 'deadline_seconds': args.deadline_seconds,
              'cache_prompt': args.cache_prompt, 'temperature': 0, 'seed': 4711, 'rows': []}
    atomic_json(directory / 'plan.json', [{'case_id': x['id'], 'policy': p, 'warmup': w} for x, p, w in plan])
    source_paths = [Path(__file__), ROOT / 'tools/reasoning_policy.py', fixture_path,
                    ROOT / 'tools/reasoning_confidence.py', ROOT / 'tools/strategic_reasoning.py',
                    ROOT / 'tools/reasoning_variants.py', ROOT / 'tools/reasoning_experiments.py',
                    ROOT / 'tools/reasoning_profiles.py', ROOT / 'tools/reasoning_controllers.py',
                    ROOT / 'tools/reasoning_continuation.py', ROOT / 'tools/reasoning_sampling.py', ROOT / 'tools/reasoning_native.py',
                    ROOT / 'tools/reasoning_planning.py', ROOT / 'tools/reasoning_code_exit.py', ROOT / 'tools/reasoning_room.py',
                    ROOT / 'tools/reasoning_fallback.py',
                    ROOT / 'tests/api_http.py', ROOT / 'tests/coding_runner.py', ROOT / 'tests/benchmark_evidence.py',
                    ROOT / 'tests/run-reasoning-benchmark.sh']
    if args.candidate in CONTROLLERS:
        report['controller_notice'] = ('Independent API cascade; all attempts charged. '
            'Broad experimental policies accept unverified answers and have no calibrated quality guarantee.')
    if args.observe_confidence:
        report['confidence_notice'] = 'Passive uncalibrated observation; no pruning, threshold selection or quality guarantee.'
    if fixtures.get('schema_version') in (2, 3):
        source_paths.extend([ROOT / 'tests/build-reasoning-strata.py', ROOT / 'tests/build-reasoning-cases.py',
                             ROOT / 'tests/reasoning-data/sources.json'])
    if fixtures.get('schema_version') == 3:
        source_paths.extend([ROOT / 'tools/reasoning_suite.py', ROOT / 'tests/build-reasoning-120.py',
                             ROOT / 'tests/reasoning-data/stratified60.json',
                             ROOT / 'tests/run-reasoning-benchmark120.sh'])
    sources = {str(path.relative_to(ROOT)): digest(path) for path in source_paths}
    atomic_json(directory / 'sources.json', sources)
    shutil.copyfile(fixture_path, directory / 'fixtures.json')
    for path in source_paths:
        snapshot = directory / 'source-snapshot' / path.relative_to(ROOT)
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, snapshot)
    samples = []
    stop_telemetry = threading.Event()
    monitor = threading.Thread(target=telemetry, args=(stop_telemetry, samples), daemon=True)
    monitor.start()
    def interrupted(signum, frame):
        raise InterruptedError('Benchmark received signal ' + str(signum))
    signal.signal(signal.SIGTERM, interrupted)
    try:
        initial_slots = slots(args.base_url)
        atomic_json(directory / 'initial-slots.json', initial_slots)
        if not initial_slots or any(slot.get('is_processing', True) for slot in initial_slots):
            raise RuntimeError('Server must be idle before starting a comparison; inspect previous request cleanup')
        # The benchmark must not hide an image pull inside code-grading latency.
        grader_image = subprocess.run(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim',
                                      '--format', '{{.Id}}'], capture_output=True, text=True, timeout=5, check=True)
        atomic_json(directory / 'grader-image.json', {'image_id': grader_image.stdout.strip()})
        capture(directory, args.container, args.base_url.rstrip('/'), directory.name, 1)
        for index, (case, policy, warmup) in enumerate(plan):
            remaining = deadline - time.monotonic()
            if remaining < 30:
                raise TimeoutError('The fixed comparison deadline was reached')
            artifact = directory / f'{index:02d}-{policy}'
            artifact.mkdir()
            request = apply_policy({'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': case['prompt']}],
                                    'reasoning_effort': 'medium', 'max_tokens': args.max_tokens,
                                    'temperature': 0, 'seed': 4711, 'cache_prompt': args.cache_prompt},
                                   'baseline' if policy in CONTROLLERS else policy, args.budget)
            if args.observe_confidence:
                request.update(logprobs=True, top_logprobs=20)
            atomic_json(artifact / 'request.json', request)
            before = time.monotonic()
            try:
                request_deadline = min(deadline - 25, before + args.request_timeout)
                def call(body):
                    available = request_deadline - time.monotonic()
                    if available <= 0:
                        raise TimeoutError('Controller request deadline reached')
                    # Save each request BEFORE issuing it, even if its transport
                    # fails. No fallback is sent following a timed-out attempt.
                    attempt_dir = artifact / f'attempt-{len(list(artifact.glob("attempt-*"))):02d}'
                    attempt_dir.mkdir()
                    if policy in IDLE_GATED and attempt_dir.name != 'attempt-00':
                        state = slots(args.base_url)
                        atomic_json(attempt_dir / 'before-retry-slots.json', state)
                        if not state or any(slot.get('is_processing', True) for slot in state):
                            raise ValueError('Retry refused: server not confirmed idle')
                    atomic_json(attempt_dir / 'request.json', body)
                    attempt_started = time.monotonic()
                    attempt_utc = utc()
                    raw = post(args.base_url.rstrip('/'), '/v1/chat/completions', body, available)
                    atomic_json(attempt_dir / 'response.json', raw)
                    atomic_json(attempt_dir / 'client-timing.json', {
                        'started_at': attempt_utc, 'returned_at': utc(),
                        'seconds': time.monotonic() - attempt_started,
                        'scope': 'nonstreaming HTTP call including transport and response parsing',
                        'time_to_first_token_seconds': None})
                    return raw
                response = (run_controller(request, policy, call, args.budget) if policy in CONTROLLERS else call(request))
            except Exception as error:
                failure = {'case_id': case['id'], 'family': case['family'], 'policy': policy,
                           'warmup': warmup, 'artifact': artifact.name, 'seconds': time.monotonic() - before,
                           'at': utc(), 'normal_completion': False, 'passed': False,
                           'reasoning_tokens_source': 'unavailable', 'reasoning_tokens': None,
                           'prompt_tokens': None, 'completion_tokens': None, 'total_tokens': None,
                           'cached_tokens': None, 'error': f'{type(error).__name__}: {error}'}
                if 'difficulty' in case:
                    failure['difficulty'] = case['difficulty']
                # A fully returned length-limited attempt is a known failure,
                # not an in-flight transport error. Charge every saved attempt
                # and continue the fixed suite only after confirming idle state.
                # The controller still never starts a fallback after truncation.
                retained = [json.loads(path.read_text()) for path in sorted(artifact.glob('attempt-*/response.json'))]
                requests = list(artifact.glob('attempt-*/request.json'))
                recoverable = (isinstance(error, ValueError) and
                    str(error) == 'Incomplete attempt; do not start overlapping fallback' and
                    bool(retained) and len(retained) == len(requests) and
                    retained[-1].get('choices', [{}])[0].get('finish_reason') == 'length' and
                    all(known_usage(raw) for raw in retained))
                if recoverable:
                    state = slots(args.base_url)
                    recoverable = bool(state) and not any(slot.get('is_processing', True) for slot in state)
                if recoverable:
                    for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
                        failure[key] = sum(raw['usage'][key] for raw in retained)
                    failure['failure_cost_source'] = 'all_returned_raw_attempt_usage'
                report['rows'].append(failure)
                atomic_json(artifact / 'error.json', failure)
                if recoverable:
                    atomic_json(directory / 'report.json', report)
                    print(f"{index + 1}/{len(plan)} {case['id']} {policy} truncated; retained cost and continuing", flush=True)
                    continue
                raise
            elapsed = time.monotonic() - before
            atomic_json(artifact / 'response.json', response)
            if args.observe_confidence:
                atomic_json(artifact / 'confidence.json', inspect_windows(response))
            choice = response['choices'][0]
            message = choice['message']
            reasoning = message.get('reasoning_content', '') or ''
            answer = message.get('content', '') or ''
            normal = choice['finish_reason'] == 'stop' and bool(answer.strip()) and bool(reasoning.strip())
            usage = response['usage']
            reasoning_tokens = usage.get('completion_tokens_details', {}).get('reasoning_tokens')
            reasoning_source = 'api' if reasoning_tokens is not None else 'unavailable'
            if reasoning and reasoning_tokens is None and deadline - time.monotonic() > 5:
                attempts = response.get('bonsai_controller', {}).get('attempts')
                raws = [item['response'] for item in attempts] if attempts else [response]
                parts = []
                for raw in raws:
                    actual = raw['usage'].get('completion_tokens_details', {}).get('reasoning_tokens')
                    if actual is not None:
                        parts.append({'source': 'api', 'count': actual})
                    else:
                        text = raw['choices'][0]['message']['reasoning_content']
                        tokens = post(args.base_url.rstrip('/'), '/tokenize', {'content': text, 'add_special': False},
                                      min(5, deadline - time.monotonic()))
                        parts.append({'source': 'server_retokenization_estimate', 'count': len(tokens['tokens']), 'tokenization': tokens})
                tokenized = {'parts': parts}
                atomic_json(artifact / 'reasoning-tokenize.json', tokenized)
                reasoning_tokens = sum(part['count'] for part in parts)
                reasoning_source = ('api_and_server_retokenization_estimate' if any(part['source'] == 'api' for part in parts)
                                    else 'server_retokenization_estimate')
            quality = grade(case, answer, artifact, timeout=max(1, min(15, deadline - time.monotonic() - 20))) if normal else {'passed': False, 'error': 'Incomplete answer or missing reasoning'}
            atomic_json(artifact / 'grade.json', quality)
            row = {'case_id': case['id'], 'family': case['family'], 'policy': policy, 'warmup': warmup,
                   'artifact': artifact.name, 'seconds': elapsed, 'at': utc(), 'normal_completion': normal,
                   'passed': bool(quality['passed']), 'reasoning_tokens': reasoning_tokens,
                   'reasoning_tokens_source': reasoning_source,
                   'cached_tokens': usage.get('prompt_tokens_details', {}).get('cached_tokens'),
                   **{key: usage[key] for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')},
                   'server_timings': response.get('timings')}
            if 'difficulty' in case:
                row['difficulty'] = case['difficulty']
            report['rows'].append(row)
            atomic_json(directory / 'report.json', report)
            print(f"{index + 1}/{len(plan)} {case['id']} {policy} {'warmup' if warmup else 'measured'} "
                  f"pass={row['passed']} tokens={row['completion_tokens']} seconds={elapsed:.2f}", flush=True)
        if any(not row['normal_completion'] for row in report['rows']):
            raise ValueError('At least one answer was truncated or had no reasoning')
        if any(digest(ROOT / name) != expected for name, expected in sources.items()):
            raise ValueError('Benchmark source changed during the run')
        report['status'] = 'completed'
    except (Exception, KeyboardInterrupt) as error:
        report['status'] = 'incomplete'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        stop_telemetry.set()
        monitor.join(timeout=3)
        atomic_json(directory / 'gpu-telemetry.json', samples)
        try:
            final_slots = slots(args.base_url)
            atomic_json(directory / 'final-slots.json', final_slots)
            report['server_idle_after_run'] = bool(final_slots) and not any(slot.get('is_processing', True) for slot in final_slots)
            if report['status'] == 'completed' and not report['server_idle_after_run']:
                report['status'] = 'incomplete'
                report['error'] = 'Server still processing after final response'
        except Exception as error:
            report['server_idle_after_run'] = None
            if report['status'] == 'completed':
                report['status'] = 'incomplete'
                report['error'] = 'Final server-idle check failed: ' + str(error)
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=3)
            (directory / 'server.log').write_bytes(logs.stdout + logs.stderr)
        except subprocess.TimeoutExpired:
            report['status'] = 'incomplete'
            report['error'] = 'Server log capture timed out'
        report['finished_at'] = utc()
        report['elapsed_seconds'] = time.monotonic() - started
        report['summary'] = summarize(report['rows'], len(cases), report['status'])
        atomic_json(directory / 'report.json', report)
        save_index(directory, report['status'])
    print(json.dumps({'status': report['status'], 'summary': report['summary']}, indent=2))
    if report['status'] != 'completed':
        raise SystemExit(1)
    print(json.dumps(audit(directory)))


if __name__ == '__main__':
    main()
