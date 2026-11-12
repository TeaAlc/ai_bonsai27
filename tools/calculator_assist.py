"""Single bounded calculator tool round; no benchmark-aware routing or code execution."""
import sys
sys.dont_write_bytecode = True
import copy
import json
from exact_calculator import invoke
from strategic_reasoning import aggregate

TOOL = {'type': 'function', 'function': {
    'name': 'calculate',
    'description': 'Evaluate an exact arithmetic tree. Leaves are integers; other nodes have op and args. Binary ops: add, sub, mul, div, mod, pow, gcd, choose. Unary op: neg. mod, gcd and choose require integer arguments; mod requires a positive modulus. pow requires an integer exponent from 0 through 1024; choose requires 0 <= k <= n <= 1000. Maximum 64 nodes and depth 12. No variables or executable code.',
    'parameters': {'type': 'object', 'properties': {'tree': {}}, 'required': ['tree'], 'additionalProperties': False}}}
INSTRUCTION = ('Use calculate when exact arithmetic would otherwise require lengthy manual calculation. '
               'Build the expression directly from the task rather than calculating it yourself first. '
               'At most one tool call is available. Otherwise answer normally. Preserve the requested final format.')


def validate(response):
    choices = response.get('choices', [])
    usage = response.get('usage', {})
    if (len(choices) != 1 or choices[0].get('finish_reason') not in ('stop', 'length', 'tool_calls')
            or any(type(usage.get(key)) is not int or usage[key] < 0 for key in
                   ('prompt_tokens', 'completion_tokens', 'total_tokens'))
            or usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']):
        raise ValueError('Unknown terminal state or usage; do not retry')


def run(request, call):
    if (request.get('reasoning_effort') != 'medium' or request.get('max_tokens') != 8192
            or request.get('stream') or request.get('n', 1) != 1
            or any(k in request for k in ('tools', 'response_format', 'continue_final_message'))):
        raise ValueError('Expected one nonstreamed medium text request capped at 8192')
    first = copy.deepcopy(request)
    first['messages'].insert(0, {'role': 'system', 'content': INSTRUCTION})
    first.update(tools=[copy.deepcopy(TOOL)], tool_choice='auto', parallel_tool_calls=False, max_tokens=2048)
    response = call(first)
    validate(response)
    attempts = [{'request': first, 'response': response}]
    events = []
    choice = response['choices'][0]
    finish = choice['finish_reason']
    if finish == 'stop' and (choice['message'].get('content') or '').strip():
        return aggregate(attempts, 0, events, 'calculator-once', None)
    following = copy.deepcopy(request)
    following['max_tokens'] = request['max_tokens'] - response['usage']['completion_tokens']
    if following['max_tokens'] <= 0:
        raise ValueError('No remaining completion budget')
    if finish == 'tool_calls':
        calls = choice['message'].get('tool_calls', [])
        if len(calls) != 1 or calls[0].get('type') != 'function' or not calls[0].get('id'):
            raise ValueError('Expected exactly one identified function call')
        function = calls[0].get('function', {})
        if function.get('name') != 'calculate':
            raise ValueError('Unexpected tool name')
        try:
            arguments = json.loads(function.get('arguments', ''))
            result = invoke(arguments)
        except (ValueError, TypeError, RecursionError):
            result = {'ok': False, 'error': 'Invalid JSON arguments'}
        following['messages'] = copy.deepcopy(first['messages'])
        following['messages'].append(copy.deepcopy(choice['message']))
        following['messages'].append({'role': 'tool', 'tool_call_id': calls[0]['id'],
                                      'content': json.dumps(result, ensure_ascii=False)})
        events.append({'action': 'calculate', 'result': result})
    else:
        events.append({'action': 'original_replay', 'reason': 'returned_cap_or_empty_answer'})
    # No tools are offered on the second call; no repair loop or third call.
    final = call(following)
    validate(final)
    if final['choices'][0]['finish_reason'] == 'tool_calls':
        raise ValueError('Unexpected second tool call')
    attempts.append({'request': following, 'response': final})
    result = aggregate(attempts, 1, events, 'calculator-once', None)
    result['bonsai_controller']['execution'] = 'At most two API requests, one bounded exact calculator call; all usage charged'
    return result
