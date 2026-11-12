#!/usr/bin/env -S python3 -B
"""Opt-in, training-free request policies; runtime defaults are unchanged."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import json

COMPACT = (
    'Reason efficiently. Use short intermediate notes and only the checks needed '
    'for a reliable answer. Once the result is established, answer directly; do '
    'not restart the derivation or repeatedly polish drafts. Preserve the '
    'requested answer format. Approximate length requests do not require '
    'counting individual words.'
)
DRAFT = (
    'Use concise reasoning notes, aiming for at most five words per intermediate '
    'step when practical. Keep necessary calculations and verification. Once '
    'solved, give the requested final answer without revisiting settled steps. '
    'Approximate length requests do not require counting individual words.'
)
CONCISE = 'Think concisely. Avoid redundant checks. Stop once solved. Preserve the requested answer format.'
CAVEMAN = (
    'Think like a smart caveman in your internal reasoning only: short reasoning '
    'fragments, no filler or repeated '
    'narration. Keep exact quantities, negation, assumptions, necessary '
    'calculations and checks. If a step is wrong, correct it briefly and '
    'continue. Do not invent abbreviations. Write the final answer normally, '
    'preserving code, requested explanations, and the requested format.'
)
CHINESE = (
    'Use Chinese for reasoning. Preserve mathematical notation, code identifiers, '
    'and quoted text exactly. Give the final answer in the language and format '
    'requested by the user.'
)
POLICIES = ('baseline', 'compact', 'draft', 'compact-budget', 'budget', 'concise', 'checked-budget', 'caveman', 'chinese')


def apply_policy(request, policy, budget=512):
    """Copy the request; keep existing instructions, answer cap and effort."""
    if policy not in POLICIES:
        raise ValueError('Unknown reasoning policy')
    result = copy.deepcopy(request)
    if policy == 'baseline':
        return result
    messages = result.get('messages')
    if not isinstance(messages, list) or not messages:
        raise ValueError('A nonempty messages array is required')
    instruction = (CHINESE if policy == 'chinese' else CAVEMAN if policy == 'caveman' else DRAFT if policy == 'draft'
                   else CONCISE if policy == 'concise' else COMPACT)
    # Append to an existing system message without changing its position or role.
    if policy in ('budget', 'checked-budget'):
        pass  # Native transition alone: no prompt-token overhead.
    elif messages[0].get('role') == 'system':
        if not isinstance(messages[0].get('content'), str):
            raise ValueError('The first system message must have text content')
        messages[0]['content'] += '\n\n' + instruction
    else:
        messages.insert(0, {'role': 'system', 'content': instruction})
    if policy in ('compact-budget', 'budget', 'checked-budget'):
        if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= 4096:
            raise ValueError('Budget must be an integer from 1 to 4096')
        # This is a reasoning transition, not a truncated visible completion.
        # Supported by the pinned Prism server-common.cpp; quality must be tested.
        result['reasoning_budget_tokens'] = budget
        result['reasoning_budget_message'] = (
            '\nUse the work above to give the best supported final answer now.\n'
        )
        if policy == 'checked-budget':
            result['reasoning_budget_message'] = (
                '\nVerify the result, then answer concisely in the requested format.\n'
            )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', choices=POLICIES, default='compact')
    parser.add_argument('--budget', type=int, default=512)
    args = parser.parse_args()
    json.dump(apply_policy(json.load(sys.stdin), args.policy, args.budget), sys.stdout, indent=2)
    print()


if __name__ == '__main__':
    main()
