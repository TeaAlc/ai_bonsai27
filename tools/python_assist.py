"""One compute delegation round, medium thinking, all actual API costs charged."""
import sys
sys.dont_write_bytecode = True
import copy
import json
from calculator_assist import validate
from strategic_reasoning import aggregate

TOOL = {'type': 'function', 'function': {
    'name': 'python', 'description': 'Run Python standard-library code once. Print the result. Two seconds, 4096 output bytes, no network or writable host files.',
    'parameters': {'type': 'object', 'properties': {'code': {'type': 'string'}},
                   'required': ['code'], 'additionalProperties': False}}}
INSTRUCTION = ('For calculation-heavy numeric, counting or simulation tasks, express the calculation directly as Python and call python before computing it manually. '
               'For other tasks, including code requests, answer directly. One tool call is available. Preserve the requested answer format.')


def run(request, call, execute):
    if (request.get('reasoning_effort') != 'medium' or request.get('max_tokens') != 8192
            or request.get('stream') or request.get('n', 1) != 1
            or any(k in request for k in ('tools', 'response_format', 'continue_final_message', 'reasoning_budget_tokens'))):
        raise ValueError('Expected one nonstreamed medium text request capped at 8192')
    first = copy.deepcopy(request)
    first['messages'].insert(0, dict(role='system', content=INSTRUCTION))
    first.update(tools=[copy.deepcopy(TOOL)], tool_choice='auto', parallel_tool_calls=False,
                 max_tokens=512, reasoning_budget_tokens=128)
    response = call(first)
    validate(response)
    attempts = [dict(request=first, response=response)]
    events = []
    choice = response['choices'][0]
    if choice['finish_reason'] == 'stop' and (choice['message'].get('content') or '').strip():
        return aggregate(attempts, 0, events, 'python-once', None)
    following = copy.deepcopy(request)
    following['max_tokens'] -= response['usage']['completion_tokens']
    if following['max_tokens'] <= 0:
        raise ValueError('No remaining generated-token budget')
    if choice['finish_reason'] == 'tool_calls':
        calls = choice['message'].get('tool_calls', [])
        if (len(calls) != 1 or calls[0].get('type') != 'function'
                or not calls[0].get('id') or calls[0].get('function', {}).get('name') != 'python'):
            raise ValueError('Expected one identified Python tool call')
        try:
            arguments = json.loads(calls[0]['function'].get('arguments', ''))
        except (ValueError, TypeError, RecursionError):
            result = dict(ok=False, error='Invalid JSON arguments')
        else:
            result = execute(arguments)
        following['messages'] = copy.deepcopy(first['messages'])
        following['messages'].append(copy.deepcopy(choice['message']))
        # Runtime telemetry stays in the raw event, not the model's context.
        public_result = {key: value for key, value in result.items() if key != 'seconds'}
        following['messages'].append(dict(role='tool', tool_call_id=calls[0]['id'],
            content=json.dumps(public_result, ensure_ascii=False)))
        events.append(dict(action='python', result=result))
    else:
        events.append(dict(action='original_replay', reason='known returned cap or empty answer'))
    final = call(following)
    validate(final)
    if final['choices'][0]['finish_reason'] == 'tool_calls':
        raise ValueError('Unexpected second tool call')
    attempts.append(dict(request=following, response=final))
    return aggregate(attempts, 1, events, 'python-once', None)
