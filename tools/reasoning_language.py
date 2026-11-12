"""Prospective first-attempt language/budget combination; original replay."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_room as previous
import reasoning_profiles as profiles
import strategic_reasoning as base
from reasoning_policy import apply_policy

LANGUAGE = ('chinese-bounded',)
CONTROLLERS = previous.CONTROLLERS + LANGUAGE
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
CONTINUATIONS = previous.CONTINUATIONS
MARKERS = previous.MARKERS
NATIVE = previous.NATIVE
PLANNING = previous.PLANNING
ROOM = previous.ROOM
IDLE_GATED = previous.IDLE_GATED + LANGUAGE
VERSION = 1


def plan(request, policy, budget):
    if policy not in LANGUAGE:
        return previous.plan(request, policy, budget)
    first, task, eligible = profiles.plan(request, 'bounded-delimiter', budget)
    # Classify and check the original public task, before adding a system
    # instruction. Ineligible tasks and the original fallback stay unchanged.
    if eligible:
        first = apply_policy(first, 'chinese')
    return first, task, eligible


def run(request, policy, call, budget=32):
    if policy not in LANGUAGE:
        return previous.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    response = call(first)
    profiles.known_return(response)
    attempts = [{'request': first, 'response': response}]
    events = [{'action': 'route', 'eligible': eligible, 'task': task,
               'first_language': 'Chinese' if eligible else 'original'}]
    fallback = False
    if eligible:
        normal = base.normal_response(response)
        flags = base.risk_flags(request, response) if normal else []
        check = base.witness(task, response) if normal else {'status': 'not_checked'}
        capped = response['choices'][0]['finish_reason'] == 'length'
        fallback = capped or (normal and (flags or check['status'] == 'rejected'))
        events.append({'action': 'check', 'normal': normal, 'returned_cap': capped,
                       'witness': check, 'risk_flags': flags})
    if fallback:
        original = copy.deepcopy(request)
        response = call(original)
        profiles.known_return(response)
        attempts.append({'request': original, 'response': response})
        events.append({'action': 'baseline_replay', 'reason': 'known returned cap or observable output risk'})
    else:
        events.append({'action': 'return'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    result['bonsai_controller']['language_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in LANGUAGE:
        return previous.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Language combination request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Language combination transcript or aggregate mismatch')
    return rebuilt
