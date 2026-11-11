#!/usr/bin/env -S python3 -B
"""Audit real top-k coverage before computing an uncalibrated confidence signal."""
import sys
sys.dont_write_bytecode = True
import math


def window_summary(scores, windows=(32, 128, 512)):
    """Descriptive DeepConf-style windows; no thresholds or stopping decision."""
    if any(type(size) is not int or size < 1 for size in windows):
        raise ValueError('Window sizes must be positive integers')
    result = {}
    for size in windows:
        # Only complete overlapping windows qualify. Never silently shorten a
        # 512-token window to a handful of tokens in an easy request.
        means = []
        if len(scores) >= size:
            total = sum(scores[:size])
            means.append(total / size)
            for index in range(size, len(scores)):
                total += scores[index] - scores[index - size]
                means.append(total / size)
        bottom = sorted(means)[:max(1, math.ceil(len(means) / 10))]
        result[str(size)] = {
            'complete_windows': len(means),
            'first_window': means[0] if means else None,
            'last_window': means[-1] if means else None,
            'lowest_window': min(means) if means else None,
            'bottom_ten_percent_mean': sum(bottom) / len(bottom) if bottom else None}
    return result


def inspect_confidence(response, k=20):
    if type(k) is not int or k < 1:
        raise ValueError('k must be a positive integer')
    expected = response.get('usage', {}).get('completion_tokens')
    choices = response.get('choices', [])
    logprobs = choices[0].get('logprobs') if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict) else None
    entries = logprobs.get('content', []) if isinstance(logprobs, dict) else []
    malformed = not isinstance(entries, list)
    entries = entries if isinstance(entries, list) else []
    scores, invalid = [], {}
    for row in entries:
        top = row.get('top_logprobs', []) if isinstance(row, dict) else []
        reason = None
        if not isinstance(top, list) or len(top) < k:
            reason = 'missing_top_k'
        else:
            values = [entry.get('logprob') if isinstance(entry, dict) else None for entry in top[:k]]
            if any(type(value) not in (int, float) or not math.isfinite(value) or value > 0 or value < -1e30 for value in values):
                reason = 'invalid_logprob'
            elif sum(math.exp(value) for value in values) > 1.000001:
                reason = 'impossible_probability_mass'
            elif any(values[index] < values[index + 1] for index in range(k - 1)):
                reason = 'unordered_top_k'
            else:
                # Bonsai includes vocabulary IDs. Decoded token strings can
                # collide (or be empty), so only IDs can establish uniqueness.
                ids = [entry.get('id') for entry in top[:k]]
                if any(type(token) is not int or token < 0 for token in ids):
                    reason = 'missing_top_k_candidate_ids'
                elif len(set(ids)) != k:
                    reason = 'duplicate_top_k_candidate'
        if reason:
            invalid[reason] = invalid.get(reason, 0) + 1
        else:
            scores.append(-sum(values) / k)
    if malformed:
        invalid['malformed_content'] = 1
    complete = not malformed and type(expected) is int and expected > 0 and len(entries) == expected and len(scores) == expected
    return {'k': k, 'api_completion_tokens': expected, 'logprob_entries': len(entries),
            'tokens_with_valid_top_k': len(scores), 'invalid_entries': invalid,
            'coverage_fraction': len(scores) / expected if type(expected) is int and expected > 0 else None,
            'complete_coverage': complete,
            'mean_negative_top_k_logprob': sum(scores) / len(scores) if complete else None,
            'quality_probability': None,
            'note': 'Uncalibrated full-completion statistic; missing coverage disables scoring. Not answer-readiness or correctness probability.'}


def inspect_windows(response, k=20, windows=(32, 128, 512)):
    """Separate reasoning only when raw bytes prove its complete token boundary.

    The pinned Bonsai chat template closes thinking with </think>. Do not infer
    this boundary from re-tokenized reasoning lengths or array proportions.
    Unknown formats and partial tokens disable reasoning-only statistics.
    """
    coverage = inspect_confidence(response, k)
    result = {'coverage': coverage, 'scope': 'passive, uncalibrated; no pruning or early exit',
              'completion_windows': None, 'reasoning_windows': None,
              'reasoning_boundary': 'unavailable', 'quality_probability': None}
    if not coverage['complete_coverage']:
        return result
    choice = response['choices'][0]
    rows = choice['logprobs']['content']
    scores = [-sum(item['logprob'] for item in row['top_logprobs'][:k]) / k for row in rows]
    result['completion_windows'] = window_summary(scores, windows)
    reasoning = choice.get('message', {}).get('reasoning_content')
    pieces = [row.get('bytes') for row in rows]
    if not isinstance(reasoning, str) or not reasoning or any(
            not isinstance(piece, list) or any(type(value) is not int or not 0 <= value <= 255
                                               for value in piece) for piece in pieces):
        return result
    joined = b''.join(bytes(piece) for piece in pieces)
    prefix = reasoning.encode('utf-8')
    if not joined.startswith(prefix + b'</think>'):
        result['reasoning_boundary'] = 'raw_bytes_do_not_match_reasoning_and_bonsai_marker'
        return result
    position = 0
    count = None
    for index, piece in enumerate(pieces):
        position += len(piece)
        if position == len(prefix):
            count = index + 1
            break
        if position > len(prefix):
            break
    if count is None:
        result['reasoning_boundary'] = 'reasoning_ends_inside_token'
        return result
    if any(not piece for piece in pieces[:count]):
        result['reasoning_boundary'] = 'unidentified_empty_token_inside_reasoning'
        return result
    result['reasoning_boundary'] = 'exact_raw_byte_prefix_and_token_edge'
    result['reasoning_tokens'] = count
    result['reasoning_windows'] = window_summary(scores[:count], windows)
    return result


if __name__ == '__main__':
    import json
    json.dump(inspect_windows(json.load(sys.stdin)), sys.stdout, indent=2)
    print()
