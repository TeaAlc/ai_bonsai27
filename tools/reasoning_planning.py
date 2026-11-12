"""Prospective public-code planning intervention above frozen native policies."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_native as previous
import reasoning_profiles as profiles
import strategic_reasoning as base
from reasoning_code_exit import code_contract

PLANNING = ('algorithm-only', 'bounded-algorithm')
CONTROLLERS = previous.CONTROLLERS + PLANNING
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
CONTINUATIONS = previous.CONTINUATIONS
MARKERS = previous.MARKERS
NATIVE = previous.NATIVE
IDLE_GATED = previous.IDLE_GATED + ('bounded-algorithm',)
VERSION = 1
INSTRUCTION = ('In reasoning, plan the algorithm, edge cases, and necessary checks; revise '
               'the plan when needed. Avoid drafting the full Python implementation there. '
               'Put the complete implementation in the requested final-answer format.')


def plan(request, policy, budget):
    if policy not in PLANNING:
        return previous.plan(request, policy, budget)
    first, task, eligible = previous.plan(request, 'bounded-delimiter', budget)
    contract = code_contract(request)
    if policy == 'algorithm-only':
        first = copy.deepcopy(request)
    if contract is not None:
        first['messages'].insert(0, {'role': 'system', 'content': INSTRUCTION})
    return first, task, eligible


def run(request, policy, call, budget=32):
    if policy not in PLANNING:
        return previous.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    response = call(first)
    profiles.known_return(response)
    attempts = [{'request': first, 'response': response}]
    events = [{'action': 'plan', 'public_code_contract': code_contract(request),
               'instruction_active': code_contract(request) is not None,
               'bounded': policy == 'bounded-algorithm', 'bounded_policy_eligible': eligible}]
    fallback = False
    if policy == 'bounded-algorithm' and eligible:
        normal = base.normal_response(response)
        flags = base.risk_flags(request, response) if normal else []
        check = base.witness(task, response) if normal else {'status': 'not_checked'}
        capped = response['choices'][0]['finish_reason'] == 'length'
        fallback = capped or (normal and (flags or check['status'] == 'rejected'))
        events.append({'action': 'check', 'normal': normal, 'returned_cap': capped,
                       'witness': check, 'risk_flags': flags})
    if fallback:
        response = call(copy.deepcopy(request))
        profiles.known_return(response)
        attempts.append({'request': copy.deepcopy(request), 'response': response})
        events.append({'action': 'baseline_replay', 'reason': 'known returned cap or observable output risk'})
    else:
        events.append({'action': 'return'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    result['bonsai_controller']['planning_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in PLANNING:
        return previous.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Planning attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Planning transcript or aggregate mismatch')
    return rebuilt
