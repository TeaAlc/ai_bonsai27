"""Frozen bounded-first experiments with native controls on fallback only."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_room as previous
import reasoning_profiles as profiles
import strategic_reasoning as base

FALLBACK = ('bounded-fallback-margin12', 'bounded-fallback-margin12-64',
            'bounded-fallback-margin12-128')
LIVE = ('bounded-live-continuation',)
CONTROLLERS = previous.CONTROLLERS + FALLBACK + LIVE
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
CONTINUATIONS = previous.CONTINUATIONS
MARKERS = previous.MARKERS
NATIVE = previous.NATIVE
PLANNING = previous.PLANNING
ROOM = previous.ROOM
IDLE_GATED = previous.IDLE_GATED + FALLBACK + LIVE
VERSION = 1


def plan(request, policy, budget):
    if policy not in FALLBACK + LIVE:
        return previous.plan(request, policy, budget)
    if any(key.startswith('reasoning_end_') for key in request):
        raise ValueError('Fallback experiment requires an unmodified outer request')
    first, task, eligible = profiles.plan(request, 'bounded-delimiter', budget)
    if policy in LIVE and eligible:
        first['max_tokens'] = request['max_tokens']
        first['completion_soft_checkpoint'] = 512
    return first, task, eligible


def run(request, policy, call, budget=32):
    if policy not in FALLBACK + LIVE:
        return previous.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    response = call(first)
    profiles.known_return(response)
    if policy in LIVE and eligible:
        checkpoint = response.get('completion_checkpoint_stats')
        if not isinstance(checkpoint, dict) or checkpoint.get('threshold') != 512:
            raise ValueError('Live checkpoint diagnostics missing; no additional retry')
        tokens = response['usage']['completion_tokens']
        if (type(checkpoint.get('generated_before_or_at_checkpoint')) is not int or
                type(checkpoint.get('generated_after_checkpoint')) is not int or
                checkpoint['generated_before_or_at_checkpoint'] != min(tokens, 512) or
                checkpoint['generated_after_checkpoint'] != max(tokens - 512, 0) or
                checkpoint.get('reached') is not (tokens >= 512) or
                checkpoint.get('continued') is not (tokens > 512)):
            raise ValueError('Live checkpoint usage does not reconcile')
    attempts = [{'request': first, 'response': response}]
    events = [{'action': 'route', 'eligible': eligible, 'task': task}]
    fallback = False
    if eligible:
        normal = base.normal_response(response)
        flags = base.risk_flags(request, response) if normal else []
        check = base.witness(task, response) if normal else {'status': 'not_checked'}
        capped = response['choices'][0]['finish_reason'] == 'length'
        fallback = (capped and policy not in LIVE) or (normal and (flags or check['status'] == 'rejected'))
        events.append({'action': 'check', 'normal': normal, 'returned_cap': capped,
                       'witness': check, 'risk_flags': flags})
    if fallback:
        second = copy.deepcopy(request)
        if policy in FALLBACK:
            second.update(reasoning_end_margin=12.0, reasoning_end_min_tokens=64)
            if policy != FALLBACK[0]:
                second['reasoning_end_check_interval'] = int(policy.rsplit('-', 1)[1])
        response = call(second)
        profiles.known_return(response)
        if policy in FALLBACK and not isinstance(response.get('reasoning_control_stats'), dict):
            raise ValueError('Native fallback diagnostics missing; no additional retry')
        attempts.append({'request': second, 'response': response})
        events.append({'action': 'native_fallback' if policy in FALLBACK else 'baseline_replay', 'settings': {
            key: value for key, value in second.items() if key.startswith('reasoning_end_')}})
    else:
        events.append({'action': 'return'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    result['bonsai_controller']['fallback_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in FALLBACK + LIVE:
        return previous.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Fallback attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Fallback transcript or aggregate mismatch')
    return rebuilt
