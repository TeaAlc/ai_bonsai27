"""Prospective completion-headroom ablation above frozen reasoning policies."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_planning as previous
import reasoning_profiles as profiles
import strategic_reasoning as base

ROOM = ('bounded-room1024',)
CONTROLLERS = previous.CONTROLLERS + ROOM
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
CONTINUATIONS = previous.CONTINUATIONS
MARKERS = previous.MARKERS
NATIVE = previous.NATIVE
PLANNING = previous.PLANNING
IDLE_GATED = previous.IDLE_GATED + ROOM
VERSION = 1


def plan(request, policy, budget):
    if policy not in ROOM:
        return previous.plan(request, policy, budget)
    first, task, eligible = profiles.plan(request, 'bounded-delimiter', budget)
    if eligible:
        first['max_tokens'] = 1024
    return first, task, eligible


def run(request, policy, call, budget=32):
    if policy not in ROOM:
        return previous.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    response = call(first)
    profiles.known_return(response)
    attempts = [{'request': first, 'response': response}]
    events = [{'action': 'route', 'eligible': eligible, 'first_completion_cap': first['max_tokens']}]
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
        response = call(copy.deepcopy(request))
        profiles.known_return(response)
        attempts.append({'request': copy.deepcopy(request), 'response': response})
        events.append({'action': 'baseline_replay', 'reason': 'known returned cap or observable output risk'})
    else:
        events.append({'action': 'return'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    result['bonsai_controller']['completion_room_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in ROOM:
        return previous.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Completion room attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Completion room transcript or aggregate mismatch')
    return rebuilt
