"""Frozen single-call policies for the optional native reasoning controls."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_sampling as previous
import reasoning_profiles as profiles
import strategic_reasoning as base

NATIVE = ('native-margin', 'native-markers', 'native-combined')
CONTROLLERS = previous.CONTROLLERS + NATIVE
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
CONTINUATIONS = previous.CONTINUATIONS
MARKERS = previous.MARKERS
IDLE_GATED = previous.IDLE_GATED
VERSION = 1
SETTINGS = {
    'native-margin': {'reasoning_end_margin': 0.1, 'reasoning_end_min_tokens': 64},
    'native-markers': {'reasoning_marker_penalty': 0.5},
    'native-combined': {'reasoning_end_margin': 0.1, 'reasoning_end_min_tokens': 64,
                        'reasoning_marker_penalty': 0.5},
}


def plan(request, policy, budget):
    if policy not in NATIVE:
        return previous.plan(request, policy, budget)
    _, task, _ = previous.plan(request, 'official-sampling', budget)
    if request.get('model') != 'bonsai2-27b' or any(key in request for key in
            ('reasoning_end_margin', 'reasoning_end_min_tokens',
             'reasoning_marker_penalty', 'logit_bias')):
        raise ValueError('Native policy requires the original Bonsai request')
    first = copy.deepcopy(request)
    first.update(SETTINGS[policy])
    return first, task, True


def run(request, policy, call, budget=32):
    if policy not in NATIVE:
        return previous.run(request, policy, call, budget)
    first, task, _ = plan(request, policy, budget)
    response = call(first)
    profiles.known_return(response)
    stats = response.get('reasoning_control_stats')
    if not isinstance(stats, dict) or any(type(stats.get(key)) is not int or stats[key] < 0
            for key in ('accepted_reasoning_tokens_including_prefill',
                        'boundary_positions', 'accepted_marker_tokens')):
        raise ValueError('Native response lacks control diagnostics; no retry')
    result = base.aggregate([{'request': first, 'response': response}], 0,
        [{'action': 'single_call', 'settings': SETTINGS[policy],
          'notice': 'Native diagnostics include prefix prefill; not saved-token counts'}],
        policy, task)
    result['bonsai_controller']['native_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in NATIVE:
        return previous.replay(request, policy, response, budget)
    attempts = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(attempts)
        if attempt['request'] != expected:
            raise ValueError('Native attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(attempts, None) is not None or rebuilt != response:
        raise ValueError('Native transcript or aggregate mismatch')
    return rebuilt
