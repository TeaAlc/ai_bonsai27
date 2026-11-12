"""Prospective sampler and bounded-first experiments; no benchmark labels."""
import sys
sys.dont_write_bytecode = True
import copy
import re
import strategic_reasoning as base
import reasoning_experiments as previous

PROFILES = ('official-sampling', 'dry-greedy', 'bounded-delimiter',
            'bounded-format', 'official-delimiter')
CONTROLLERS = previous.CONTROLLERS + PROFILES
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
VERSION = 1
OFFICIAL = dict(temperature=1.0, top_p=0.95, top_k=20, min_p=0.05,
                presence_penalty=0.0, repeat_penalty=1.0)
DRY = dict(dry_multiplier=0.8, dry_base=1.75, dry_allowed_length=4,
           dry_penalty_last_n=1024,
           dry_sequence_breakers=['\n', ':', '"', '*'])


def plan(request, policy, budget):
    if policy not in PROFILES:
        return previous.plan(request, policy, budget)
    # Validate the original outer contract through the archived controller.
    first, task, eligible = previous.plan(request, 'routed-delimiter', budget)
    if policy in ('official-sampling', 'dry-greedy'):
        first = copy.deepcopy(request)
        eligible = True
    if policy in ('official-sampling', 'official-delimiter'):
        first.update(OFFICIAL)
    if policy == 'dry-greedy':
        first.update(DRY)
    if policy in ('bounded-delimiter', 'bounded-format') and eligible:
        first['max_tokens'] = 512
    return first, task, eligible


def known_return(response):
    choices = response.get('choices', [])
    if len(choices) != 1 or choices[0].get('finish_reason') not in ('stop', 'length'):
        raise ValueError('Unexpected terminal response; no fallback permitted')
    usage = response.get('usage', {})
    if any(type(usage.get(k)) is not int or usage[k] < 0 for k in
           ('prompt_tokens', 'completion_tokens', 'total_tokens')):
        raise ValueError('Unknown attempt usage; no fallback permitted')
    if usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']:
        raise ValueError('Inconsistent attempt usage; no fallback permitted')


def format_flags(request, response):
    prompt = request['messages'][-1]['content']
    answer = response['choices'][0]['message'].get('content') or ''
    # Check the explicit public format contract only. Never repair extraction
    # or change the original benchmark grader after observing a response.
    if 'Return the complete implementation in one Python code block.' in prompt:
        blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
        if len(blocks) != 1 or answer.count('```') != 2:
            return ['explicit_single_python_block_contract']
    return []


def run(request, policy, call, budget=32):
    if policy not in PROFILES:
        return previous.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    response = call(first)
    known_return(response)
    attempts = [{'request': first, 'response': response}]
    events = [{'action': 'route', 'eligible': eligible, 'task': task}]
    # Sampling-only arms issue exactly one request, even after a returned cap.
    # Bounded arms may retry a fully returned cap. The benchmark transport must
    # separately confirm and retain idle state before issuing that retry.
    bounded = policy in ('bounded-delimiter', 'bounded-format')
    fallback = False
    if policy not in ('official-sampling', 'dry-greedy') and eligible:
        normal = base.normal_response(response)
        flags = base.risk_flags(request, response) if normal else []
        check = base.witness(task, response) if normal else {'status': 'not_checked'}
        if policy == 'bounded-format' and normal:
            flags += format_flags(request, response)
        capped = response['choices'][0]['finish_reason'] == 'length'
        fallback = (bounded and capped) or (normal and (flags or check['status'] == 'rejected'))
        events.append({'action': 'check', 'normal': normal, 'returned_cap': capped,
                       'witness': check, 'risk_flags': flags})
    if fallback:
        response = call(copy.deepcopy(request))
        known_return(response)
        attempts.append({'request': copy.deepcopy(request), 'response': response})
        events.append({'action': 'baseline_replay', 'reason': 'known returned cap or observable output risk'})
    else:
        events.append({'action': 'return'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    result['bonsai_controller']['profile_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in PROFILES:
        return previous.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Profile attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Profile transcript or aggregate mismatch')
    return rebuilt
