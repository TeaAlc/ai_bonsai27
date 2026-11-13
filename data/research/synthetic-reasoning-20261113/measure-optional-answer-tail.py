"""Measure descriptive suffix opportunity only after both candidate runs finish."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
from reasoning_benchmark import post, slots, utc, urlopen
from synthetic_reasoning_benchmark import audit


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def runtime_identity(platform, base, cohort):
    expected = json.loads((cohort / 'baseline/identity.json').read_text())
    container = expected['container_id']
    command = ['podman', 'inspect', container]
    if platform == 'sm89':
        command = ['ssh', '-T', '-o', 'ConnectTimeout=10', '-o',
                   'UserKnownHostsFile=/tmp/bonsai27/ssh-known-hosts', '-o',
                   'ControlPath=/tmp/bonsai27/mintai-ssh.sock', 'codex@mintai',
                   'podman', 'inspect', container]
    inspected = json.loads(subprocess.check_output(command, timeout=30))[0]
    with urlopen(base + '/props', timeout=10) as response:
        props = json.load(response)
    if (inspected['Id'] != container or
            inspected['Image'].removeprefix('sha256:') != expected['image_id'].removeprefix('sha256:') or
            inspected['State']['StartedAt'] != expected['container']['State']['StartedAt']):
        raise ValueError('Container image or process lifetime differs from baseline')
    fields = ('model_alias', 'model_ftype', 'model_path', 'chat_template',
              'bos_token', 'eos_token', 'build_info')
    if any(props.get(key) != expected['props'].get(key) for key in fields):
        raise ValueError('Live API model/tokenizer/backend properties differ from baseline')
    return {'container': inspected, 'props': props,
            'baseline_identity_sha256': sha(cohort / 'baseline/identity.json'),
            'verified_static_props': list(fields)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wsl-url', default='http://127.0.0.1:8090')
    parser.add_argument('--sm89-url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    review = ROOT / 'results/synthetic-completion-tail-audit-20261113'
    inputs = {name: review / name for name in ('plan.json', 'packet.json', 'annotations.json')}
    freeze_path = ROOT / 'data/research/synthetic-reasoning-20261113/optional-answer-tail-character-audit.json'
    freeze = json.loads(freeze_path.read_text())
    if any(sha(path) != freeze['sources'][name] for name, path in inputs.items()):
        raise ValueError('Changed frozen suffix annotation inputs')
    cohorts = {
        'wsl': ROOT / 'results/synthetic-reasoning-20261113',
        'sm89': ROOT / 'results/ada-reasoning-sm89-20261113/remote-cohort/synthetic-reference-cohort'
    }
    urls = {'wsl': args.wsl_url.rstrip('/'), 'sm89': args.sm89_url.rstrip('/')}
    sources = {str(path.relative_to(ROOT)): sha(path) for path in inputs.values()}
    sources[str(freeze_path.relative_to(ROOT))] = sha(freeze_path)
    for cohort in cohorts.values():
        audit(cohort / 'baseline')
        audit(cohort / 'bounded-punctuation-grace')
        for arm in ('baseline', 'bounded-punctuation-grace'):
            path = cohort / arm / 'evidence-index.json'
            sources[str(path.relative_to(ROOT))] = sha(path)
    # No tokenization on either machine until both retained cohorts are complete
    # and both live servers are currently idle.
    initial = {platform: slots(base) for platform, base in urls.items()}
    if any(not state or any(row.get('is_processing', True) for row in state)
           for state in initial.values()):
        raise ValueError('Both inference servers must be idle')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    save(output / 'initial-slots.json', initial)
    identities = {platform: runtime_identity(platform, urls[platform], cohort)
                  for platform, cohort in cohorts.items()}
    save(output / 'live-runtime-identities.json', identities)
    save(output / 'sources.json', sources)
    packet = {row['audit_id']: row for row in json.loads(inputs['packet.json'].read_text())}
    fixture = json.loads((ROOT / 'tests/reasoning-data/synthetic60.json').read_text())
    domains = {row['prompt']: row['domain'] for row in fixture['cases']}
    annotations = json.loads(inputs['annotations.json'].read_text())
    if len(packet) != 80 or len(annotations) != 80 or len({row['audit_id'] for row in annotations}) != 80:
        raise ValueError('Requires all80 annotations')
    rows = []
    for annotation in annotations:
        case = packet[annotation['audit_id']]
        answer, keep = case['answer'], annotation['keep_characters']
        if (type(keep) is not int or not 0 <= keep <= len(answer) or
                hashlib.sha256(answer.encode()).hexdigest() != annotation['answer_sha256']):
            raise ValueError('Invalid annotation identity or Unicode boundary')
        lengths = []
        for phase, text in (('full', answer), ('retained', answer[:keep])):
            request = {'content': text, 'add_special': False}
            response = post(urls[case['platform']], '/tokenize', request, 30)
            tokens = response.get('tokens')
            if not isinstance(tokens, list) or any(type(token) is not int for token in tokens):
                raise ValueError('Missing actual runtime tokenizer IDs')
            save(output / (case['audit_id'] + '-' + phase + '.json'),
                 {'request': request, 'response': response})
            lengths.append(len(tokens))
        rows.append({'audit_id': case['audit_id'], 'platform': case['platform'],
                     'domain': domains[case['prompt']],
                     'answer_sha256': annotation['answer_sha256'],
                     'full_retokenized': lengths[0], 'retained_retokenized': lengths[1],
                     'signed_difference': lengths[0] - lengths[1],
                     'nonnegative_opportunity_estimate': max(0, lengths[0] - lengths[1])})
    summary = {}
    for platform, cohort in cohorts.items():
        report = json.loads((cohort / 'baseline/report.json').read_text())
        measured = [row for row in report['rows'] if not row['warmup']]
        if any(type(row.get('completion_tokens')) is not int for row in measured):
            raise ValueError('Unknown baseline generated usage')
        denominator = sum(row['completion_tokens'] for row in measured)
        selected = [row for row in rows if row['platform'] == platform]
        opportunity = sum(row['nonnegative_opportunity_estimate'] for row in selected)
        signed = sum(row['signed_difference'] for row in selected)
        largest = max(row['nonnegative_opportunity_estimate'] for row in selected)
        summary[platform] = {'baseline_all60_generated_tokens': denominator,
            'estimated_optional_suffix_tokens': opportunity,
            'signed_retokenization_difference': signed,
            'positive_part_fraction_of_all60_generated': opportunity / denominator,
            'signed_fraction_of_all60_generated': signed / denominator,
            'largest_single_tail_estimate': largest,
            'signed_fraction_with_largest_tail_set_to_zero': (signed - largest) / denominator,
            'by_domain': {domain: {
                'audited_answers': sum(row['domain'] == domain for row in selected),
                'estimated_optional_suffix_tokens': sum(row['nonnegative_opportunity_estimate']
                    for row in selected if row['domain'] == domain),
                'signed_retokenization_difference': sum(row['signed_difference']
                    for row in selected if row['domain'] == domain)} for domain in ('proof', 'philosophy')},
            'component_activation_gate_met': signed / denominator >= .05 and (signed - largest) / denominator >= .03}
    final = {platform: slots(base) for platform, base in urls.items()}
    if any(not state or any(row.get('is_processing', True) for row in state)
           for state in final.values()):
        raise ValueError('Unexpected concurrent inference during descriptive tokenization')
    save(output / 'final-slots.json', final)
    result = {'kind': 'descriptive-retokenized-tail-opportunity-not-live-savings',
        'completed_at': utc(), 'platforms': summary, 'rows': rows,
        'activate_component': all(row['component_activation_gate_met'] for row in summary.values()),
        'notice': 'Retokenization differences can include boundary-merge effects. All original generated work remains charged; no answer was edited or regraded. This does not certify retained prefix correctness or achievable online stopping.'}
    save(output / 'summary.json', result)
    (output / 'executed-script.py').write_bytes(Path(__file__).read_bytes())
    files = {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob('*')) if path.is_file()}
    save(output / 'evidence-index.json', {'status': 'completed', 'files': files})
    print(json.dumps({key: value for key, value in result.items() if key != 'rows'}, indent=2))


if __name__ == '__main__':
    main()
