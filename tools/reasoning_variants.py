"""Isolated training-free ablations; preserve the original controller source."""
import sys
sys.dont_write_bytecode = True
import copy
import strategic_reasoning as base

VARIANTS = ('routed-delimiter', 'uniform-delimiter')
CONTROLLERS = base.CONTROLLERS + VARIANTS
VERSION = 1


def plan(request, policy, budget):
    if policy not in VARIANTS:
        return base.plan(request, policy, budget)
    underlying = 'routed-short' if policy == 'routed-delimiter' else 'experimental-adaptive'
    first, task, eligible = base.plan(request, underlying, budget)
    if eligible:
        # Empty means only the pinned backend's native end delimiter. Do not
        # omit this field: omission selects the backend's default prose.
        first['reasoning_budget_message'] = ''
    return first, task, eligible


def run(request, policy, call, budget=32):
    if policy not in VARIANTS:
        return base.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    attempts = []
    events = [{'action': 'route', 'eligible': eligible, 'task': task}]
    response = call(first)
    attempts.append({'request': first, 'response': response})
    if not base.normal_response(response):
        raise ValueError('Incomplete attempt; do not start overlapping fallback')
    check = base.witness(task, response)
    flags = base.risk_flags(request, response) if eligible else []
    events.append({'action': 'check', 'witness': check, 'risk_flags': flags})
    if eligible and (check['status'] == 'rejected' or flags):
        original = copy.deepcopy(request)
        response = call(original)
        attempts.append({'request': original, 'response': response})
        if not base.normal_response(response):
            raise ValueError('Incomplete baseline replay')
        events.append({'action': 'baseline_replay', 'reason': 'rejected witness or observable output risk'})
    else:
        events.append({'action': 'return', 'gate': 'witness' if check['status'] == 'verified' else
                       'experimental_unverified' if eligible else 'baseline'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    result['bonsai_controller']['variant_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in VARIANTS:
        return base.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Controller attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Controller transcript or aggregate mismatch')
    return rebuilt
