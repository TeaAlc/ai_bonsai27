"""Retokenize complete component traces for diagnosis, never for billing or grading."""
import sys
sys.dont_write_bytecode = True
import argparse
import importlib.util
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import atomic_json, digest
from reasoning_benchmark import post, slots, urlopen, utc
spec = importlib.util.spec_from_file_location('component', HERE / 'run-final-concision-component.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--platform', choices=('wsl', 'sm89'), required=True)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    directories = {'baseline': args.baseline, 'final-concision': args.candidate}
    for directory in directories.values():
        runner.audit(directory)
    expected = json.loads((args.baseline / 'identity.json').read_text())
    candidate = json.loads((args.candidate / 'identity.json').read_text())
    for key in ('container_id', 'image_id', 'argv', 'models'):
        if expected[key] != candidate[key]:
            raise ValueError('Different paired runtime: ' + key)
    command = ['podman', 'inspect', expected['container_id']]
    if args.platform == 'sm89':
        command = ['ssh', '-T', '-o', 'ConnectTimeout=10', '-o',
                   'UserKnownHostsFile=/tmp/bonsai27/ssh-known-hosts', '-o',
                   'ControlPath=/tmp/bonsai27/mintai-ssh.sock', 'codex@mintai'] + command
    inspected = json.loads(subprocess.check_output(command, timeout=30))[0]
    base = args.base_url.rstrip('/')
    with urlopen(base + '/props', timeout=10) as response:
        props = json.load(response)
    if (inspected['Id'] != expected['container_id'] or
            inspected['Image'].removeprefix('sha256:') != expected['image_id'].removeprefix('sha256:') or
            inspected['State']['StartedAt'] != expected['container']['State']['StartedAt']):
        raise ValueError('Changed live runtime identity')
    fields = ('model_alias', 'model_ftype', 'model_path', 'chat_template', 'bos_token', 'eos_token', 'build_info')
    if any(props.get(key) != expected['props'].get(key) for key in fields):
        raise ValueError('Changed live model/tokenizer properties')
    initial = slots(base)
    if not initial or any(row.get('is_processing', True) for row in initial):
        raise ValueError('Tokenization requires idle inference')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    atomic_json(output / 'initial-slots.json', initial)
    atomic_json(output / 'live-identity.json', {'container': inspected, 'props': props})
    bindings = {str(directory / 'evidence-index.json'): digest(directory / 'evidence-index.json') for directory in directories.values()}
    rows = []
    for arm, directory in directories.items():
        report = json.loads((directory / 'report.json').read_text())
        for row in report['rows']:
            if row['warmup']:
                continue
            raw_path = directory / row['artifact'] / 'response.json'
            raw = json.loads(raw_path.read_text())
            message = raw['choices'][0]['message']
            estimates = {}
            for phase, field in (('reasoning', 'reasoning_content'), ('visible', 'content')):
                request = {'content': message.get(field) or '', 'add_special': False, 'parse_special': False}
                response = post(base, '/tokenize', request, 30)
                tokens = response.get('tokens')
                if not isinstance(tokens, list) or any(type(token) is not int for token in tokens):
                    raise ValueError('Missing tokenizer IDs')
                estimates[phase] = len(tokens)
                atomic_json(output / f'{arm}-{row["artifact"]}-{phase}.json', {'request': request, 'response': response})
            rows.append({'arm': arm, 'case_id': row['case_id'], 'finish': row['terminal_finish_reason'],
                         'actual_all_generated_tokens': row['completion_tokens'],
                         'retokenized_estimates': estimates,
                         'actual_minus_phase_estimates': row['completion_tokens'] - sum(estimates.values()),
                         'raw_sha256': digest(raw_path)})
    final = slots(base)
    if not final or any(row.get('is_processing', True) for row in final):
        raise ValueError('Concurrent inference during tokenization')
    summary = {}
    for arm in directories:
        selected = [row for row in rows if row['arm'] == arm]
        summary[arm] = {'tasks': len(selected), 'actual_all_generated_tokens': sum(row['actual_all_generated_tokens'] for row in selected),
                        'estimated_reasoning_tokens': sum(row['retokenized_estimates']['reasoning'] for row in selected),
                        'estimated_visible_tokens': sum(row['retokenized_estimates']['visible'] for row in selected),
                        'actual_minus_phase_estimates': sum(row['actual_minus_phase_estimates'] for row in selected)}
    atomic_json(output / 'final-slots.json', final)
    atomic_json(output / 'summary.json', {'completed_at': utc(), 'platform': args.platform, 'source_bindings': bindings,
                'notice': 'Phase counts are separate-text retokenization estimates with boundary/special-token residuals. Actual API completion usage alone counts all generated work; do not add estimates to it. Diagnostic only, no grade changes.',
                'arms': summary, 'rows': rows})
    (output / 'executed-script.py').write_bytes(Path(__file__).read_bytes())
    atomic_json(output / 'evidence-index.json', {'status': 'completed', 'files': {
        str(path.relative_to(output)): digest(path) for path in sorted(output.rglob('*')) if path.is_file()}})
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
