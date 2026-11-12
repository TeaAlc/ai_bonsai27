"""Versioned prefix-continuation ablation above archived profile policies."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_profiles as previous
import strategic_reasoning as base
from reasoning_continuation import content_request

CONTINUATIONS = ('bounded-continuation',)
CONTROLLERS = previous.CONTROLLERS + CONTINUATIONS
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
IDLE_GATED = PROFILES + CONTINUATIONS
VERSION = 1


def plan(request, policy, budget):
    if policy not in CONTINUATIONS:
        return previous.plan(request, policy, budget)
    return previous.plan(request, 'bounded-delimiter', budget)


def run(request, policy, call, budget=32):
    if policy not in CONTINUATIONS:
        return previous.run(request, policy, call, budget)
    first, task, eligible = plan(request, policy, budget)
    response = call(first)
    previous.known_return(response)
    attempts = [{'request': first, 'response': response}]
    events = [{'action': 'route', 'eligible': eligible, 'task': task}]
    fallback, continued = False, False
    if eligible:
        normal = base.normal_response(response)
        flags = base.risk_flags(request, response) if normal else []
        check = base.witness(task, response) if normal else {'status': 'not_checked'}
        capped = response['choices'][0]['finish_reason'] == 'length'
        fallback = capped or (normal and (flags or check['status'] == 'rejected'))
        events.append({'action': 'check', 'normal': normal, 'returned_cap': capped,
                       'witness': check, 'risk_flags': flags})
        if capped:
            try:
                second = content_request(request, response)
                continued = True
            except ValueError as error:
                events.append({'action': 'continuation_ineligible', 'reason': str(error)})
    if fallback:
        if not continued:
            second = copy.deepcopy(request)
        response = call(second)
        previous.known_return(response)
        attempts.append({'request': second, 'response': response})
        events.append({'action': 'content_continuation' if continued else 'baseline_replay',
                       'reason': 'known returned cap or observable output risk'})
    else:
        events.append({'action': 'return'})
    result = base.aggregate(attempts, len(attempts) - 1, events, policy, task)
    metadata = result['bonsai_controller']
    metadata['continuation_version'] = VERSION
    if continued:
        first_message = attempts[0]['response']['choices'][0]['message']
        message = result['choices'][0]['message']
        prefix = first_message['content']
        if not (message.get('content') or '').startswith(prefix):
            raise ValueError('Continued response violates established full-prefix contract')
        # Some parsers omit already supplied reasoning during content-phase
        # continuation. Retain the actual first reasoning text for the answer
        # contract; actual token costs always come from both raw API usages.
        if not (message.get('reasoning_content') or '').strip():
            message['reasoning_content'] = first_message['reasoning_content']
            metadata['retained_first_reasoning'] = True
        else:
            metadata['retained_first_reasoning'] = False
        metadata['execution'] = ('Reconstructed assistant reasoning/content prefix; '
                                 'independent API prefill, no live KV checkpoint resume')
    return result


def replay(request, policy, response, budget=32):
    if policy not in CONTINUATIONS:
        return previous.replay(request, policy, response, budget)
    pending = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(pending)
        if attempt['request'] != expected:
            raise ValueError('Continuation attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(pending, None) is not None or rebuilt != response:
        raise ValueError('Continuation transcript or aggregate mismatch')
    return rebuilt
