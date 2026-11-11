#!/usr/bin/env -S python3 -B
"""Three-arm synthetic append-only repair diagnostic; not a production policy."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import subprocess
import time
from pathlib import Path
import reasoning_benchmark as bench
import reasoning_repair as repair
from reasoning_trace import continue_request
from reasoning_diagnostics import usage_counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native-prefill', action='store_true',
                        help='Use pinned reasoning_content assistant continuation instead of user-JSON replay')
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    before = time.monotonic()
    deadline = before + 1180
    rows, sources = [], {}
    report = {'kind':'Synthetic three-arm replay repair; all costs charged; no benchmark grading',
              'started_at':bench.utc(), 'status':'running', 'rows':rows}

    def continuation(case, arm, note=None):
        if not args.native_prefill:
            return repair.continuation_request(case,arm,note)
        body = repair.continuation_request(case,'unchanged')
        body['messages'][-1]['content'] = case['task']
        selected_note = repair.GENERIC if arm == 'generic' else note if arm == 'specific' else None
        return continue_request(body,case['prefix'],selected_note)

    def call(case, warmup, stage, body):
        artifact = directory / f'{len(rows):03d}'
        bench.atomic_json(artifact / 'request.json', body)
        available = min(60, deadline-time.monotonic()-15)
        if available <= 0:
            raise TimeoutError('Repair diagnostic deadline reached')
        start = time.monotonic()
        raw = bench.post(args.base_url, '/v1/chat/completions', body, available)
        seconds = time.monotonic()-start
        bench.atomic_json(artifact / 'response.json', raw)
        row = {'artifact':artifact.name, 'case_id':case['id'], 'warmup':warmup,
               'stage':stage, 'seconds':seconds, 'usage':usage_counts(raw)}
        # Only join independently generated labels after preserving the response.
        row.update(kind=case['kind'], contains_error=case['contains_error'])
        if stage == 'judge':
            row.update(repair.judge_parse(raw))
        elif stage == 'critique':
            row.update(repair.critique_parse(raw))
        else:
            row.update(repair.grade(case, raw))
        rows.append(row)
        bench.atomic_json(directory / 'report.json', report)
        print(f"{len(rows)} {case['id']} {stage} passed={row.get('passed')} total={row['usage']['total_tokens']}", flush=True)
        return row

    try:
        state = bench.slots(args.base_url)
        bench.atomic_json(directory / 'initial-slots.json', state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Requires idle server')
        bench.capture(directory, args.container, args.base_url, directory.name, 1)
        paths = [Path(__file__), bench.ROOT / 'tools/reasoning_repair.py', bench.ROOT / 'tools/reasoning_trace.py',
                 bench.ROOT / 'tools/reasoning_judge.py', bench.ROOT / 'tools/reasoning_diagnostics.py',
                 bench.ROOT / 'tests/reasoning_benchmark.py', bench.ROOT / 'tests/api_http.py',
                 bench.ROOT / 'tests/benchmark_evidence.py', bench.ROOT / 'tests/coding_runner.py',
                 bench.ROOT / 'tools/reasoning_variants.py', bench.ROOT / 'tools/reasoning_experiments.py', bench.ROOT / 'tools/strategic_reasoning.py',
                 bench.ROOT / 'tools/reasoning_policy.py', bench.ROOT / 'tools/reasoning_confidence.py']
        sources = {str(path.relative_to(bench.ROOT)):bench.digest(path) for path in paths}
        bench.atomic_json(directory / 'sources.json', sources)
        for path in paths:
            target = directory / 'source-snapshot' / path.relative_to(bench.ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
        cases = repair.cases()
        warmups = [next(case for case in repair.cases(7491306) if case['kind'] == kind)
                   for kind in ('arithmetic', 'logic', 'constraint', 'tentative')]
        plan = []
        for warmup, group in ((True,warmups), (False,cases)):
            for index, case in enumerate(group):
                offset = index % 3
                order = repair.ARMS[offset:]+repair.ARMS[:offset]
                plan.append({'case':case, 'warmup':warmup, 'order':order,
                             'judge_request':repair.judge_request(case),
                             'conditional_critique_request':repair.critique_request(case),
                             'continuation_without_note':{arm:continuation(case,arm) for arm in order}})
        bench.atomic_json(directory / 'fixtures.json', {'seed':7491305,'cases':cases})
        bench.atomic_json(directory / 'plan.json', {'items':plan,
            'native_prefill':args.native_prefill,
            'conditional_rule':'Excluded warmups always exercise the critic. For measured cases, if valid judge score is 1, issue one critique. Only valid non-NONE critique is appended to specific arm. No retries. All arms always run.'})
        for item in plan:
            case, warmup = item['case'], item['warmup']
            judge = call(case,warmup,'judge',item['judge_request'])
            note = None
            # Warm every critic shape even if the excluded warmup judge rejects it.
            if warmup or (judge['valid'] and judge['score'] == 1):
                critique = call(case,warmup,'critique',item['conditional_critique_request'])
                note = critique['note'] if critique['valid'] else None
            for arm in item['order']:
                body = continuation(case,arm,note)
                call(case,warmup,arm,body)
        measured = [row for row in rows if not row['warmup']]
        report['summary'] = {}
        for arm in repair.ARMS:
            selected = [row for row in measured if row['stage'] == arm]
            charged = [row for row in measured if row['stage'] in
                       ((arm,'judge','critique') if arm == 'specific' else (arm,))]
            report['summary'][arm] = {'tasks':len(selected),
                'correct':sum(row['passed'] for row in selected),
                'normal':sum(row['normal'] for row in selected),
                'answer_contract_met':sum(row['answer_contract_met'] for row in selected),
                'charged_request_seconds':sum(row['seconds'] for row in charged),
                'charged_usage':{key:sum(row['usage'][key] for row in charged)
                    for key in ('prompt_tokens','completion_tokens','total_tokens')}}
        report['paired'] = {}
        controls = {row['case_id']:row for row in measured if row['stage']=='unchanged'}
        for arm in ('generic','specific'):
            selected = [row for row in measured if row['stage']==arm]
            report['paired'][arm] = {'improved':sum(row['passed'] and not controls[row['case_id']]['passed'] for row in selected),
                'damaged':sum(not row['passed'] and controls[row['case_id']]['passed'] for row in selected),
                'by_prefix_state':{state:{
                    'tasks':sum((('tentative' if row['kind']=='tentative' else 'wrong' if row['contains_error'] else 'correct')==state) for row in selected),
                    'improved':sum(row['passed'] and not controls[row['case_id']]['passed'] for row in selected if ('tentative' if row['kind']=='tentative' else 'wrong' if row['contains_error'] else 'correct')==state),
                    'damaged':sum(not row['passed'] and controls[row['case_id']]['passed'] for row in selected if ('tentative' if row['kind']=='tentative' else 'wrong' if row['contains_error'] else 'correct')==state)}
                    for state in ('wrong','correct','tentative')},
                'by_prefix_kind':{kind:{'tasks':sum(row['kind']==kind for row in selected),
                    'correct':sum(row['passed'] for row in selected if row['kind']==kind)}
                    for kind in ('arithmetic','logic','constraint','tentative')}}
        report['judge'] = {'flagged':sum(row['valid'] and row['score']==1 for row in measured if row['stage']=='judge'),
            'invalid':sum(not row['valid'] for row in measured if row['stage']=='judge'),
            'false_alarms':sum(row['valid'] and row['score']==1 and not row['contains_error'] for row in measured if row['stage']=='judge')}
        report['critique'] = {'calls':sum(row['stage']=='critique' for row in measured),
            'format_valid_nonempty_notes':sum(row['valid'] and bool(row['note']) for row in measured if row['stage']=='critique'),
            'invalid':sum(not row['valid'] for row in measured if row['stage']=='critique')}
        report['usage_including_excluded_warmups'] = {key:sum(row['usage'][key] for row in rows)
            for key in ('prompt_tokens','completion_tokens','total_tokens')}
        report['limitations'] = [
            'Six matched correct/wrong pairs plus three tentative cases, not 15 independent problems or population quality evidence.',
            'All arms share a verification-oriented replay prompt; unchanged is not unperturbed native continuation.',
            'All continuations use manually authored prefixes; assistant-prefill mode is not live KV resumption. Prefix generation cost is not measured.',
            'Specific policy cost includes detector and conditional critic; total experiment cost also includes control arms.',
            'A local error may self-correct. Correct and tentative prefixes are included to detect intervention harm.',
            'Fewshot detector was selected using preceding synthetic development results; this is not blind validation.',
            'Sequential warmed request times do not establish production speedup.']
        report['status'] = 'completed'
    except Exception as error:
        report.update(status='incomplete', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        try:
            state = bench.slots(args.base_url)
            bench.atomic_json(directory / 'final-slots.json', state)
        except Exception as error:
            state = None
            report['final_state_error'] = f'{type(error).__name__}: {error}'
        report['server_idle_after_run'] = bool(state) and not any(slot.get('is_processing', True) for slot in state)
        if not report['server_idle_after_run']:
            report['status'] = 'incomplete'
        if any(bench.digest(bench.ROOT / name) != expected for name, expected in sources.items()):
            report.update(status='incomplete', source_changed=True)
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=5)
            (directory / 'server.log').write_bytes(logs.stdout + logs.stderr)
            if logs.returncode:
                report.update(status='incomplete', server_log_error=logs.returncode)
        except Exception as error:
            report.update(status='incomplete', server_log_error=f'{type(error).__name__}: {error}')
        issued = {str(path.parent.relative_to(directory)) for path in directory.glob('*/request.json')}
        accounted = {row['artifact'] for row in rows}
        report['unaccounted_issued_requests'] = sorted(issued - accounted)
        if issued - accounted:
            report.update(status='incomplete', total_usage_known=False)
        else:
            report['total_usage_known'] = True
        report.update(finished_at=bench.utc(), elapsed_seconds=time.monotonic() - before)
        bench.atomic_json(directory / 'report.json', report)
        bench.save_index(directory, report['status'])
    print(json.dumps({key:value for key,value in report.items() if key != 'rows'}, indent=2))
    if report['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
