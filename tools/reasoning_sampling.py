"""Frozen single-call marker-penalty ablation above archived controllers."""
import sys
sys.dont_write_bytecode = True
import copy
import reasoning_controllers as previous
import reasoning_profiles as profiles
import strategic_reasoning as base

MARKERS = ('marker-penalty',)
CONTROLLERS = previous.CONTROLLERS + MARKERS
VARIANTS = previous.VARIANTS
EXPERIMENTS = previous.EXPERIMENTS
PROFILES = previous.PROFILES
CONTINUATIONS = previous.CONTINUATIONS
IDLE_GATED = previous.IDLE_GATED
VERSION = 1
# Bonsai2 tokenizer: independently verified exact single-token lexical variants.
# Full requests, pieces, exclusions and model identity are in marker-preflight.
TOKEN_IDS = (3655, 8106, 11158, 13428, 13784, 18200, 30442,
             37201, 63068, 66073, 77264, 84485, 85152, 88842)
PENALTY = -0.5


def plan(request, policy, budget):
    if policy not in MARKERS:
        return previous.plan(request, policy, budget)
    _, task, _ = previous.plan(request, 'official-sampling', budget)
    if request.get('model') != 'bonsai2-27b' or 'logit_bias' in request:
        raise ValueError('Marker IDs require the verified Bonsai model and no outer bias')
    first = copy.deepcopy(request)
    first['logit_bias'] = [[token, PENALTY] for token in TOKEN_IDS]
    return first, task, True


def run(request, policy, call, budget=32):
    if policy not in MARKERS:
        return previous.run(request, policy, call, budget)
    first, task, _ = plan(request, policy, budget)
    response = call(first)
    profiles.known_return(response)
    result = base.aggregate([{'request': first, 'response': response}], 0,
        [{'action': 'single_call', 'penalty': PENALTY,
          'scope': 'API logit bias affects reasoning and final output'}], policy, task)
    result['bonsai_controller']['marker_version'] = VERSION
    return result


def replay(request, policy, response, budget=32):
    if policy not in MARKERS:
        return previous.replay(request, policy, response, budget)
    attempts = iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt = next(attempts)
        if attempt['request'] != expected:
            raise ValueError('Marker attempt request mismatch')
        return attempt['response']
    rebuilt = run(request, policy, call, budget)
    if next(attempts, None) is not None or rebuilt != response:
        raise ValueError('Marker transcript or aggregate mismatch')
    return rebuilt
