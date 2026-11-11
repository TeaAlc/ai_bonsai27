#!/usr/bin/env -S python3 -B
"""Opt-in API cascade: checked early answers, charged replay, no KV branching."""
import sys
sys.dont_write_bytecode = True
import ast
import copy
import json
import re

VERSION = 1
CONTROLLERS = ('verified-adaptive', 'experimental-adaptive', 'routed-adaptive', 'routed-short')
FINAL_LINE_INSTRUCTION = 'Put only the final answer (number, choice label, or True/False) on the last line.'
TRANSITION = '\nGive the requested final answer now. Omit unrequested explanation.\n'
REQUEST_KEYS = {'model', 'messages', 'reasoning_effort', 'max_tokens', 'temperature',
                'seed', 'cache_prompt', 'top_p', 'top_k', 'min_p', 'repeat_penalty',
                'presence_penalty', 'frequency_penalty', 'stream', 'n'}


def formal_task(request):
    """Recognize the entire task, never a convenient expression within prose.

    Restrict optimization to one plain user turn. System instructions and
    conversations can change the answer contract, so they bypass this checker.
    The benchmark suffix is an output instruction, never a task-family signal.
    """
    messages = request.get('messages', [])
    if len(messages) != 1 or messages[0].get('role') != 'user':
        return None
    text = messages[0].get('content')
    if not isinstance(text, str) or len(text) > 4096:
        return None
    text = text.strip()
    if text.endswith('\n' + FINAL_LINE_INSTRUCTION):
        text = text[:-(len(FINAL_LINE_INSTRUCTION) + 1)].strip()
    boolean = re.fullmatch(r'([TrueFalsenotadr()\s]+?)\s+is', text)
    if not boolean:
        boolean = re.fullmatch(r'Evaluate:\s*([TrueFalsenotadr()\s]+)', text)
    if boolean:
        expression = boolean[1].strip()
        if not re.fullmatch(r'(?:True|False|not|and|or|[()\s])+', expression):
            return None
        try:
            tree = ast.parse(expression, mode='eval')
            result = evaluate_boolean(tree.body)
        except (ValueError, SyntaxError, RecursionError):
            return None
        return {'kind': 'boolean', 'expression': expression, 'answer': str(result)}
    return None


def evaluate_boolean(node):
    # Do not eval model output, user code, names, calls, or numeric truthiness.
    if isinstance(node, ast.Constant) and type(node.value) is bool:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not evaluate_boolean(node.operand)
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        values = [evaluate_boolean(value) for value in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    raise ValueError('Unsupported boolean expression')


def normal_response(response):
    choices = response.get('choices', [])
    if len(choices) != 1:
        return False
    choice = choices[0]
    message = choice.get('message', {})
    return (choice.get('finish_reason') == 'stop' and
            bool((message.get('content') or '').strip()) and
            bool((message.get('reasoning_content') or '').strip()))


def witness(task, response):
    """Only a full-task checker can certify the requested claim."""
    if task is None:
        return {'status': 'unavailable'}
    answer = response['choices'][0]['message'].get('content') or ''
    actual = answer.strip()
    # An incorrect explanation followed by the right final line is not a
    # verified response. Accept only the complete canonical boolean answer.
    return {'status': 'verified' if actual == task['answer'] else 'rejected',
            'expected': task['answer'], 'actual': actual, 'kind': task['kind']}


def risk_flags(request, response):
    """Cheap routing signals, explicitly NOT calibrated correctness estimates."""
    message = response['choices'][0]['message']
    answer = message.get('content') or ''
    flags = []
    if re.search(r'\b(?:cannot determine|not enough information|unsure|uncertain|might be wrong)\b', answer, re.I):
        flags.append('visible_uncertainty')
    if answer.count('```') % 2:
        flags.append('unclosed_code_fence')
    prompt = request['messages'][-1].get('content', '')
    if isinstance(prompt, str) and prompt.rstrip().endswith(FINAL_LINE_INSTRUCTION):
        last = answer.strip().splitlines()[-1].strip().strip('(). ')
        if not re.fullmatch(r'(?:True|False|[A-Z]|\$?-?[\d,]+(?:\.\d+)?%?)', last):
            flags.append('final_line_contract')
    return flags


def plan(request, policy, budget):
    if policy not in CONTROLLERS:
        raise ValueError('Unknown controller')
    if type(budget) is not int or not 1 <= budget <= 4096:
        raise ValueError('Budget must be an integer from 1 to 4096')
    # Keep this prototype's narrow contract explicit. No silent rewriting of
    # tool calls, multimodal/streaming requests, or an existing reasoning budget.
    if (not isinstance(request, dict) or set(request) - REQUEST_KEYS or
            request.get('stream') or request.get('n', 1) != 1 or
            request.get('reasoning_effort') != 'medium' or type(request.get('max_tokens')) is not int or request.get('max_tokens') not in (4096, 8192) or
            any(key in request for key in ('reasoning_budget_tokens', 'thinking_budget_tokens', 'response_format'))):
        raise ValueError('Controller requires one nonstreamed medium text completion capped at 4096 or 8192 tokens without tools or an existing budget')
    messages = request.get('messages')
    if not isinstance(messages, list) or not messages or any(
            not isinstance(m, dict) or set(m) != {'role', 'content'} or
            m['role'] not in ('system', 'user', 'assistant') or not isinstance(m['content'], str) for m in messages):
        raise ValueError('Controller requires text messages')
    task = formal_task(request)
    eligible = task is not None or policy != 'verified-adaptive'
    text = messages[-1]['content']
    # Development-calibrated input rules, never benchmark IDs or gold labels.
    # Calendar options were unreliable with short budgets. Code retains twice
    # the base reasoning budget; neither rule certifies general correctness.
    if policy in ('routed-adaptive', 'routed-short') and len(re.findall(r'\b\d{2}/\d{2}/\d{4}\b', text)) >= 2:
        eligible = False
    first = copy.deepcopy(request)
    if eligible:
        code_contract = bool(re.search(r'\bdef\s+[A-Za-z_]\w*\s*\(', text))
        first['reasoning_budget_tokens'] = min(4096, budget * 2) if policy == 'routed-adaptive' and code_contract else budget
        first['reasoning_budget_message'] = '\nAnswer as requested.\n' if policy == 'routed-short' else TRANSITION
    return first, task, eligible


def aggregate(attempts, selected, events, policy, task):
    """Preserve raw attempts; aggregate API usage including discarded work."""
    response = copy.deepcopy(attempts[selected]['response'])
    usage = {}
    for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
        values = [item['response'].get('usage', {}).get(key) for item in attempts]
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError('Missing actual API usage; comparison must remain incomplete')
        usage[key] = sum(values)
    for item in attempts:
        counts = item['response']['usage']
        if counts['prompt_tokens'] + counts['completion_tokens'] != counts['total_tokens']:
            raise ValueError('Inconsistent API usage')
    for detail, name in (('prompt_tokens_details', 'cached_tokens'), ('completion_tokens_details', 'reasoning_tokens')):
        values = [item['response']['usage'].get(detail, {}).get(name) for item in attempts]
        usage[detail] = {name: sum(values) if all(type(value) is int and value >= 0 for value in values) else None}
    response['usage'] = usage
    # Per-attempt timings remain raw. One selected trajectory's decode rate is
    # not the cascade's decode rate, so do not silently reuse that field.
    response.pop('timings', None)
    response['bonsai_controller'] = {'version': VERSION, 'policy': policy, 'task': task,
        'selected_attempt': selected, 'events': events, 'attempts': attempts,
        'execution': 'independent API requests; no live KV checkpoint or continuation',
        'quality_status': 'unvalidated broad acceptance' if policy != 'verified-adaptive' else 'canonical boolean answer verified, or original baseline'}
    return response


def run(request, policy, call, budget=32):
    """One early attempt and at most one original baseline replay.

    call(request) must return an ordinary raw response. Transport errors and
    truncation abort: never overlap a timed-out attempt with a fallback.
    No labels, benchmark IDs, hidden tests, or learned parameters enter this API.
    """
    first, task, eligible = plan(request, policy, budget)
    attempts, events = [], [{'action': 'route', 'eligible': eligible, 'task': task}]
    response = call(first)
    attempts.append({'request': first, 'response': response})
    if not normal_response(response):
        raise ValueError('Incomplete attempt; do not start overlapping fallback')
    check = witness(task, response)
    flags = risk_flags(request, response) if eligible else []
    events.append({'action': 'check', 'witness': check, 'risk_flags': flags})
    fallback = eligible and (check['status'] == 'rejected' or bool(flags))
    if fallback:
        original = copy.deepcopy(request)
        response = call(original)
        attempts.append({'request': original, 'response': response})
        if not normal_response(response):
            raise ValueError('Incomplete baseline replay')
        events.append({'action': 'baseline_replay', 'reason': 'rejected witness or observable output risk'})
    else:
        events.append({'action': 'return', 'gate': 'witness' if check['status'] == 'verified' else
                       'experimental_unverified' if eligible else 'baseline'})
    return aggregate(attempts, len(attempts) - 1, events, policy, task)


def replay(request, policy, response, budget=32):
    """Recompute routing and every ledger entry from the saved raw attempts."""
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


def main():
    import argparse
    import time
    import urllib.request
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8080')
    parser.add_argument('--policy', choices=CONTROLLERS, default='verified-adaptive')
    parser.add_argument('--budget', type=int, default=32)
    parser.add_argument('--timeout', type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 600:
        parser.error('--timeout must be 1–600 seconds (cooperative socket deadline)')
    request = json.load(sys.stdin)
    deadline = time.monotonic() + args.timeout
    # Share the project's IPv4-preferred/IPv6-fallback HTTP behavior.
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))
    from api_http import urlopen
    def call(body):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Controller request deadline reached')
        http = urllib.request.Request(args.base_url.rstrip('/') + '/v1/chat/completions',
            json.dumps(body).encode(), {'Content-Type': 'application/json'})
        with urlopen(http, timeout=remaining) as result:
            return json.load(result)
    json.dump(run(request, args.policy, call, args.budget), sys.stdout, indent=2)
    print()


if __name__ == '__main__':
    main()
