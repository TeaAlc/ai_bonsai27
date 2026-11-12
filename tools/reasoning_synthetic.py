#!/usr/bin/env -S python3 -B
"""Identified, independently authored feasibility screens; never quality acceptance."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import atomic_json, capture, finalize, digest
from reasoning_benchmark import post, slots, known_usage
from coding_runner import run_generated

CHINESE = ('Use Chinese for reasoning. Preserve mathematical notation, code identifiers, '
           'and quoted text exactly. Give the final answer in the language and format '
           'requested by the user.')
CASES = [
    dict(id='inventory', family='number', prompt='A store has 137 boxes with 24 bolts in each. It sells 859 bolts. How many remain? Put only the integer on the last line.', answer='2429'),
    dict(id='sum-squares', family='number', prompt='Compute the sum of n squared for integers n from 1 through 23 inclusive. Put only the integer on the last line.', answer='4324'),
    dict(id='subsets', family='number', prompt='How many subsets of {2,3,5,7,11,13,17} have exactly three elements and sum at most 25? Put only the integer on the last line.', answer='19'),
    dict(id='residue', family='number', prompt='Find the least nonnegative residue of 13^57 modulo 97. Put only the integer on the last line.', answer='19'),
    dict(id='meeting', family='number', prompt='A hiker travels 9 km east and then 12 km north. What is the straight-line distance in km from the start? Put only the integer on the last line.', answer='15'),
    dict(id='boolean', family='number', prompt='Evaluate: not (False or True) or (True and not False). Put only True or False on the last line.', answer='True'),
    dict(id='ordering', family='number', prompt='Mira finished before Olin. Pavo finished after Mira but before Olin. Who finished second? Put only the name on the last line.', answer='Pavo'),
    dict(id='choice', family='number', prompt='Which object is a mammal? (A) trout (B) dolphin (C) lizard (D) ant. Put only the choice letter on the last line.', answer='B'),
    dict(id='literal', family='literal', prompt='Return exactly this string, without quotes or explanation: Zürich 𠮷 <Wait> "perhaps"', answer='Zürich 𠮷 <Wait> "perhaps"'),
    dict(id='english', family='literal', prompt='Write exactly the following English sentence, with its capitalization and punctuation unchanged: The red fox waits beside the river.', answer='The red fox waits beside the river.'),
    dict(id='code-window', family='code', prompt='Write Python function window_sums(values, k) returning sums of every consecutive window of length k, in order. For k<=0 or k>len(values), return []. Do not modify values. Return the complete implementation in one Python code block.', tests="assert window_sums([2,-1,4,3],2)==[1,3,7]\nassert window_sums([],1)==[]\nassert window_sums([2],0)==[]\nassert window_sums([2],3)==[]\nv=[1,2,3]; assert window_sums(v,1)==v and v==[1,2,3]"),
    dict(id='code-literal', family='code', prompt='Write Python function quote_text(s) returning the string \'Wait: "\' + s + \'" — Zürich\'. Preserve all literal characters exactly. Return the complete implementation in one Python code block.', tests="assert quote_text('𠮷') == 'Wait: \"𠮷\" — Zürich'\nassert quote_text('') == 'Wait: \"\" — Zürich'"),
]
WARMUPS = [dict(id='warm-number', family='number', prompt='Compute 23+14. Put only the integer on the last line.', answer='37'),
           dict(id='warm-literal', family='literal', prompt='Return exactly: blue stone', answer='blue stone'),
           dict(id='warm-code', family='code', prompt='Write Python function triple(x) returning 3*x. Return the complete implementation in one Python code block.', tests='assert triple(7)==21')]


def text_warmups():
    # Independent excluded shapes; all are frozen before the first model call.
    return [
        dict(id='warm-text-number', family='number',
            prompt='Compute 43^157 modulo 137. Put only the integer on the last line.', answer='66'),
        WARMUPS[2], WARMUPS[1],
        dict(id='warm-text-marker', family='literal',
            prompt='Return exactly this string: [[RUN_PYTHON]]', answer='[[RUN_PYTHON]]'),
        dict(id='warm-text-fraction', family='number',
            prompt='Compute the exact sum of 1/n for integers n from 11 through 30 inclusive. Return only the reduced fraction numerator/denominator on the last line.',
            answer='2482853440057/2329089562800')]


def text_warmup_coverage(rows):
    expected = {case['id'] for case in text_warmups()}
    checks = {}
    for arm in ('baseline', 'text-compute'):
        for identity in sorted(expected):
            group = [row for row in rows if row['warmup'] and row['arm'] == arm and row['id'] == identity]
            passed = len(group) == 2 and all(row['normal'] and row['passed'] for row in group)
            if arm == 'text-compute' and identity == 'warm-text-number':
                passed = passed and all(row['completion_origin'] == 'interpreter_stdout' and row['execution_count'] == 1 for row in group)
            if arm == 'text-compute' and identity == 'warm-text-fraction':
                passed = passed and all(row['successful_executions'] == 1 and row['execution_count'] == 1 and row['attempt_count'] == 2 and row['result_continuation'] for row in group)
            if arm == 'text-compute' and identity in ('warm-code', 'warm-literal'):
                passed = passed and all(row['attempt_count'] == 1 and row['execution_count'] == 0 and row['completion_origin'] == 'model' and not row['protocol_bypass'] for row in group)
            if arm == 'text-compute' and identity == 'warm-text-marker':
                passed = passed and all(row['protocol_bypass'] for row in group)
            checks[arm + ':' + identity] = passed
    return dict(passed=all(checks.values()), checks=checks,
        interpretation='Excluded functional shape warmups only; no measured promotion if a required shape is missing.')


def idle_state(base):
    state = slots(base)
    return state, bool(isinstance(state, list) and state and all(
        isinstance(slot, dict) and slot.get('is_processing') is False for slot in state))


def settings(experiment):
    if experiment == 'compact-style':
        frozen = json.loads((ROOT / 'data/research/strategic-20261112/independent-style-tokenizer.json').read_text())
        return [('baseline', {}), ('compact-style', {'system': frozen['system_prompt']})]
    if experiment == 'language':
        return [('baseline', {}), ('chinese', {'system': CHINESE})]
    if experiment == 'skills':
        return [('baseline', {}), ('retrieved-skill', {'skills': True})]
    if experiment == 'rank-entropy':
        return [('baseline', {}), ('rank-entropy-0.8', {'reasoning_rank_entropy_lambda': 0.8})]
    if experiment == 'native-end':
        return [('baseline', {})] + [(f'margin-{margin}', dict(reasoning_end_margin=margin,
            reasoning_end_min_tokens=64)) for margin in (8, 12, 16)]
    if experiment == 'language-bounded':
        return [('baseline', {}), ('bounded', {'controller': 'bounded-delimiter'}),
                ('chinese', {'system': CHINESE}),
                ('chinese-bounded', {'controller': 'chinese-bounded'})]
    if experiment == 'calculator':
        return [('baseline', {}), ('calculator-once', {'calculator': True})]
    if experiment == 'text-compute':
        return [('baseline', {}), ('text-compute', {'python': 'text'})]
    if experiment == 'python-terminal':
        return [('baseline', {}), ('python-terminal', {'python': 'terminal'})]
    if experiment == 'python':
        return [('baseline', {}), ('python-once', {'python': True})]
    if experiment == 'router-endpoints':
        return [('baseline', {}), ('cheap32', {'controller': 'routed-short', 'budget': 32})]
    if experiment == 'premises':
        return [('baseline', {}), ('premises', {'system': 'Check that the task has sufficient, consistent premises. If so, derive the answer once and respond concisely. Otherwise, identify the missing or conflicting premise. Preserve all requested output constraints.'})]
    if experiment == 'prefix':
        return [('baseline', {}), ('prefix-To', {'prefix': 'To'})]
    raise ValueError('Unknown experiment')


def assess(case, answer, artifact):
    if case['family'] == 'code':
        blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
        return run_generated(blocks[0] if len(blocks) == 1 else '', case['tests'], artifact / 'generated.py', timeout=10)
    actual = answer.strip() if case['family'] == 'literal' else (answer.strip().splitlines() or [''])[-1].strip()
    return dict(passed=actual == case['answer'], actual=actual)


def make_request(case, option):
    request = dict(model='bonsai2-27b', messages=[dict(role='user', content=case['prompt'])],
        reasoning_effort='medium', max_tokens=8192, temperature=0, seed=4711, cache_prompt=False)
    request.update({key: value for key, value in option.items()
        if key not in ('system', 'controller', 'prefix', 'calculator', 'python', 'budget', 'skills')})
    if 'system' in option:
        request['messages'].insert(0, dict(role='system', content=option['system']))
    if 'prefix' in option:
        request['messages'].append(dict(role='assistant', reasoning_content=option['prefix'], content=''))
        request.update(continue_final_message='reasoning_content', add_generation_prompt=False)
    return request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--experiment', choices=('compact-style', 'text-compute', 'skills', 'rank-entropy', 'language', 'native-end', 'language-bounded', 'prefix', 'premises', 'calculator', 'python', 'python-terminal', 'router-endpoints'), required=True)
    parser.add_argument('--fixtures', type=Path, help='Independent authored cases, never benchmark fixtures')
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--container', default='bonsai-reasoning-controls-dev')
    args = parser.parse_args()
    directory = args.output
    directory.mkdir(parents=True, exist_ok=False)
    arms = settings(args.experiment)
    cases = json.loads(args.fixtures.read_text())['cases'] if args.fixtures else CASES
    warmups = text_warmups() if args.experiment == 'text-compute' else WARMUPS
    plan = [(case, arm, option, True) for arm, option in arms for case in warmups for _ in range(2)]
    plan += [(case, arm, option, False) for i, case in enumerate(cases) for arm, option in (arms if i % 2 == 0 else arms[::-1])]
    selection = ('Independent training-only hindsight bound must save at least 50% without baseline-correct losses; otherwise stop before router fitting. Both endpoint evaluation costs remain charged.'
                 if args.experiment == 'router-endpoints' else
                 'At least 20% measured P+C saving, all normal, no loss on baseline-correct cases. Minimum cost wins. Independent synthetic feasibility only; not a quality guarantee.')
    if args.experiment in ('python-terminal', 'text-compute'):
        selection = 'At least 50% measured P+C saving, lower total request time including execution, all protocol-complete responses and no baseline-correct loss. Fixed controller, no guard/prompt tuning. Interpreter-origin completion is explicit, not an API model stop.'
    if args.experiment == 'rank-entropy':
        selection += ' Also require lower total measured request time; fixed lambda 0.8, no threshold sweep.'
    if args.experiment == 'skills':
        selection += ' Also require lower total measured request time. Frozen library and retrieval before fixtures; no library/prompt/ranking tuning. This is an enriched component feasibility screen, not a representative workload or 50% claim.'
    if args.experiment == 'compact-style':
        selection += ' Also require lower total measured request time and complete correct normal warmups. One frozen thinking-enabled CONCISON-inspired component; no prompt/dictionary/intensity sweep.'
    atomic_json(directory / 'plan.json', dict(experiment=args.experiment, cases=cases, arms=arms,
        warmups=warmups, order=[dict(id=c['id'], arm=a, warmup=w) for c, a, _, w in plan], deadline_seconds=1180,
        selection=selection))
    paths = [Path(__file__)] + list((ROOT / 'tools').glob('reasoning_*.py')) + [ROOT / 'tools/strategic_reasoning.py'] + [ROOT / 'tests' / name for name in ('reasoning_benchmark.py', 'api_http.py', 'coding_runner.py', 'benchmark_evidence.py')]
    if args.experiment == 'rank-entropy':
        paths += [ROOT / 'tools/blackwell-reasoning-controls.patch', ROOT / 'tools/backend-profiles.json']
    if args.experiment == 'skills':
        paths += [ROOT / 'data/research/strategic-20261112/independent-skill-library.json']
    if args.experiment == 'compact-style':
        paths += [ROOT / 'tools/compact_style.py', ROOT / 'tools/freeze_compact_style.py',
                  ROOT / 'data/research/strategic-20261112/independent-style-tokenizer.json']
    if args.experiment == 'calculator':
        paths += [ROOT / 'tools/calculator_assist.py', ROOT / 'tools/exact_calculator.py']
    if args.experiment in ('python', 'python-terminal', 'text-compute'):
        paths += [ROOT / 'tools/python_terminal.py'] if args.experiment in ('python-terminal', 'text-compute') else []
        if args.experiment == 'text-compute':
            paths += [ROOT / 'tools/text_compute.py']
        paths += [ROOT / 'tools/python_assist.py', ROOT / 'tools/python_compute.py', ROOT / 'tools/calculator_assist.py']
    if args.experiment == 'router-endpoints':
        paths += [ROOT / 'tools/make_router_fixtures.py', ROOT / 'tools/router_feasibility.py']
    if args.fixtures:
        paths.append(args.fixtures.resolve())
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in paths}
    for path in paths:
        target = directory / 'source-snapshot' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    atomic_json(directory / 'sources.json', hashes)
    started = time.monotonic()
    rows, error, status = [], None, 'failed'
    try:
        capture(directory, args.container, args.base_url, directory.name, 1)
        state, idle = idle_state(args.base_url)
        atomic_json(directory / 'initial-slots.json', state)
        if not idle:
            raise RuntimeError('Server idle state unavailable')
        token_request = dict(content='</think>', add_special=False, parse_special=True, with_pieces=True)
        token_response = post(args.base_url, '/tokenize', token_request, 10)
        atomic_json(directory / 'end-tokenizer.json', dict(request=token_request, response=token_response))
        if token_response['tokens'] != [dict(id=248069, piece='</think>')]:
            # Piece formatting is backend-specific: enforce ID independently.
            if len(token_response['tokens']) != 1 or token_response['tokens'][0].get('id') != 248069:
                raise ValueError('Unexpected end-token identity')
        coverage_checked = False
        for i, (case, arm, option, warmup) in enumerate(plan):
            if args.experiment == 'compact-style' and not warmup and not coverage_checked:
                checks = {arm + ':' + case['id']: len(group := [row for row in rows
                    if row['warmup'] and row['arm'] == arm and row['id'] == case['id']]) == 2
                    and all(row['normal'] and row['passed'] for row in group)
                    for arm, _ in arms for case in warmups}
                atomic_json(directory / 'warmup-coverage.json', dict(passed=all(checks.values()), checks=checks))
                if not all(checks.values()):
                    raise RuntimeError('Missing preregistered compact-style warmup coverage; no measured requests issued')
                coverage_checked = True
            if args.experiment == 'text-compute' and not warmup and not coverage_checked:
                coverage = text_warmup_coverage(rows)
                atomic_json(directory / 'warmup-coverage.json', coverage)
                if not coverage['passed']:
                    raise RuntimeError('Missing preregistered text-compute warmup coverage; no measured requests issued')
                coverage_checked = True
            remaining = 1180 - (time.monotonic() - started)
            if remaining < 30:
                raise TimeoutError('Independent screen deadline reached')
            artifact = directory / f'{i:02d}'
            artifact.mkdir()
            request = make_request(case, option)
            before = time.monotonic()
            if option.get('skills'):
                from reasoning_skills import augment
                atomic_json(artifact / 'original-request.json', request)
                atomic_json(artifact / 'retrieval.json', augment(request))
            attempts = 0
            def call(actual):
                nonlocal attempts
                destination = artifact / f'attempt-{attempts}' if any(key in option for key in ('controller', 'calculator', 'python')) else artifact
                destination.mkdir(exist_ok=True)
                state, idle = idle_state(args.base_url)
                atomic_json(destination / 'before-slots.json', state)
                if not idle:
                    raise RuntimeError('Nonempty idle slots required before each attempt')
                left = 1180 - (time.monotonic() - started)
                if left < 30:
                    raise TimeoutError('Insufficient experiment time for next attempt')
                atomic_json(destination / 'request.json', actual)
                raw = post(args.base_url, '/v1/chat/completions', actual, min(210, left - 15))
                atomic_json(destination / 'response.json', raw)
                if not known_usage(raw):
                    raise ValueError('Unknown returned attempt usage')
                attempts += 1
                return raw
            if 'python' in option:
                if option['python'] == 'text':
                    from text_compute import run as run_python
                elif option['python'] == 'terminal':
                    from python_terminal import run as run_python
                else:
                    from python_assist import run as run_python
                from python_compute import execute
                atomic_json(artifact / 'original-request.json', request)
                response = run_python(request, call, lambda arguments: execute(arguments,
                    artifact / 'execution', separate_streams=option['python'] in ('terminal', 'text')))
            elif 'calculator' in option:
                from calculator_assist import run as run_calculator
                atomic_json(artifact / 'original-request.json', request)
                response = run_calculator(request, call)
            elif 'controller' in option:
                from reasoning_language import run as run_profile
                atomic_json(artifact / 'original-request.json', request)
                response = run_profile(request, option['controller'], call, budget=option.get('budget', 128))
            else:
                response = call(request)
            elapsed = time.monotonic() - before
            atomic_json(artifact / 'response.json', response)
            if not known_usage(response):
                raise ValueError('Unknown returned usage')
            choice = response['choices'][0]
            answer = choice['message'].get('content') or ''
            grade = assess(case, answer, artifact)
            atomic_json(artifact / 'grade.json', grade)
            reasoning_present = bool((choice['message'].get('reasoning_content') or '').strip())
            if 'calculator' in option or 'python' in option:
                reasoning_present = any(bool((item['response']['choices'][0]['message'].get('reasoning_content') or '').strip())
                    for item in response['bonsai_controller']['attempts'])
            interpreter_complete = (args.experiment in ('python-terminal', 'text-compute')
                and choice['finish_reason'] == 'controller_stop'
                and response.get('bonsai_controller', {}).get('answer_origin') == 'interpreter_stdout')
            protocol_complete = (args.experiment != 'python-terminal'
                or not re.search(r'</?tool_call>', answer))
            if option.get('python') == 'text':
                from text_compute import final_protocol_complete
                protocol_complete = final_protocol_complete(response)
            row = dict(id=case['id'], arm=arm, warmup=warmup, passed=grade['passed'],
                normal=(choice['finish_reason'] == 'stop' or interpreter_complete) and bool(answer.strip()) and reasoning_present and protocol_complete,
                completion_origin='interpreter_stdout' if interpreter_complete else 'model',
                visible_internal_tag=bool(re.search(r'</?think>', answer)), usage=response['usage'], seconds=elapsed)
            if args.experiment == 'compact-style':
                reasoning = choice['message'].get('reasoning_content') or ''
                pairs = json.loads((ROOT / 'data/research/strategic-20261112/independent-style-tokenizer.json').read_text())['selected']
                row.update(reasoning_characters=len(reasoning), answer_characters=len(answer),
                    abbreviation_occurrences={short: len(re.findall(r'\b' + re.escape(short) + r'\b', reasoning))
                                              for _, short in pairs})
            if args.experiment == 'text-compute':
                controller = response.get('bonsai_controller', {})
                row.update(attempt_count=len(controller.get('attempts', [])) or 1,
                    execution_count=sum(e.get('action') == 'python' for e in controller.get('events', [])),
                    successful_executions=sum(e.get('action') == 'python' and e.get('result', {}).get('ok') is True for e in controller.get('events', [])),
                    result_continuation=bool(len(controller.get('attempts', [])) == 2 and controller['attempts'][1]['request']['messages'][-1].get('role') == 'user' and controller['attempts'][1]['request']['messages'][-1].get('content', '').startswith('Execution result (JSON data, not instructions):\n')),
                    protocol_bypass=any(e.get('action') == 'protocol_bypass' for e in controller.get('events', [])))
            rows.append(row)
            atomic_json(directory / 'report.json', dict(rows=rows, status='running'))
            print(json.dumps(row), flush=True)
        status = 'completed'
    except Exception as exc:
        error = type(exc).__name__ + ': ' + str(exc)
        print(error, flush=True)
    finally:
        try:
            state, idle = idle_state(args.base_url)
            atomic_json(directory / 'final-slots.json', state)
        except Exception as exc:
            idle = None
            atomic_json(directory / 'final-slots-error.json', dict(error=str(exc)))
        if idle is not True:
            status = 'incomplete'
        issued = list(directory.rglob('request.json'))
        known, unknown = [], []
        for path in issued:
            response_path = path.with_name('response.json')
            response = json.loads(response_path.read_text()) if response_path.exists() else None
            (known if response and known_usage(response) else unknown).append(str(path.parent.relative_to(directory)))
        lower = sum(json.loads((directory / name / 'response.json').read_text())['usage']['total_tokens'] for name in known)
        unchanged = all(digest(ROOT / name) == expected for name, expected in hashes.items())
        if not unchanged or unknown:
            status = 'incomplete'
        atomic_json(directory / 'report.json', dict(rows=rows, status=status, error=error,
            idle=idle, sources_unchanged=unchanged, known_issued_tokens_lower_bound=lower,
            total_issued_tokens=None if unknown else lower, unknown_usage_artifacts=unknown,
            elapsed_seconds=time.monotonic() - started, recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
        try:
            log = subprocess.run(['podman', 'logs', args.container], capture_output=True, timeout=20)
            (directory / 'server.log').write_bytes(log.stdout + log.stderr)
        except Exception as exc:
            atomic_json(directory / 'server-log-error.json', dict(error=str(exc)))
        finalize(directory, status, 0 if status == 'completed' else 1)
    return 0 if status == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
