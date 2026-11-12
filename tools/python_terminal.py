"""Prospective compute controller with explicit interpreter-origin final answers."""
import sys
sys.dont_write_bytecode = True
import copy
import json
import re
from python_assist import TOOL, INSTRUCTION
from calculator_assist import validate
from strategic_reasoning import aggregate

DIRECTIVES = ('Return only the integer.', 'Put only the integer on the last line.')
UNSUPPORTED = re.compile(
    r'\b(explain|explanation|proof|prove|justify|show|reason|reasoning|steps?|derive|'
    r'discuss|code|function|implementation|fraction|return|put|output|answer|give|'
    r'print|respond|write|provide|not|instead|example|quoted?|instruction|ignore|'
    r'unless|except|additional|also|both|and)\b', re.IGNORECASE)


def integer_contract(request):
    """Fail closed outside a narrow whole public-request contract; no task labels."""
    messages = request.get('messages')
    if not isinstance(messages, list) or len(messages) != 1:
        return False
    message = messages[0]
    text = message.get('content')
    if message.get('role') != 'user' or not isinstance(text, str):
        return False
    if any(char in text for char in ('"', "'", '`', '“', '”', '‘', '’')):
        return False
    for directive in DIRECTIVES:
        if text.endswith(directive):
            body = text[:-len(directive)]
            return bool(body.strip()) and not UNSUPPORTED.search(body)
    return False


def terminal_value(result):
    if (result.get('ok') is not True or type(result.get('exit_code')) is not int
            or result['exit_code'] != 0 or 'error' in result):
        return None
    if result.get('stderr') != '':
        return None
    output = result.get('stdout')
    if not isinstance(output, str) or not re.fullmatch(r'(?:0|-?[1-9][0-9]*)(?:\n)?', output):
        return None
    return output.removesuffix('\n')


def run(request, call, execute):
    if (request.get('reasoning_effort') != 'medium' or request.get('max_tokens') != 8192
            or request.get('stream') or request.get('n', 1) != 1
            or any(key in request for key in ('tools', 'response_format',
                'continue_final_message', 'reasoning_budget_tokens'))):
        raise ValueError('Expected one nonstreamed medium text request capped at 8192')
    first = copy.deepcopy(request)
    first['messages'].insert(0, dict(role='system', content=INSTRUCTION))
    first.update(tools=[copy.deepcopy(TOOL)], tool_choice='auto', parallel_tool_calls=False,
                 max_tokens=512, reasoning_budget_tokens=128)
    response = call(first)
    validate(response)
    attempts = [dict(request=first, response=response)]
    events = [dict(action='public_contract', terminal_integer=integer_contract(request))]
    choice = response['choices'][0]
    if choice['finish_reason'] == 'stop' and (choice['message'].get('content') or '').strip():
        return aggregate(attempts, 0, events, 'python-terminal', None)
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
        events.append(dict(action='python', result=result))
        value = terminal_value(result) if integer_contract(request) else None
        if value is not None:
            final = aggregate(attempts, 0, events, 'python-terminal', None)
            final['object'] = 'bonsai.controller.completion'
            final['choices'] = [dict(index=0, finish_reason='controller_stop', message=dict(
                role='assistant', content=value,
                reasoning_content=choice['message'].get('reasoning_content')))]
            final['bonsai_controller'].update(selected_attempt=None,
                answer_origin='interpreter_stdout',
                quality_status='Unvalidated model-written program; successful execution is not semantic verification')
            return final
        if result.get('ok') is True:
            following['messages'] = copy.deepcopy(first['messages'])
            following['messages'].append(copy.deepcopy(choice['message']))
            public_result = {key: value for key, value in result.items() if key not in ('seconds', 'stdout', 'stderr', 'output_order')}
            following['messages'].append(dict(role='tool', tool_call_id=calls[0]['id'],
                content=json.dumps(public_result, ensure_ascii=False)))
        else:
            events.append(dict(action='original_replay', reason='tool execution or argument failure'))
    else:
        events.append(dict(action='original_replay', reason='known returned cap or empty answer'))
    final = call(following)
    validate(final)
    if final['choices'][0]['finish_reason'] == 'tool_calls':
        raise ValueError('Unexpected second tool call')
    attempts.append(dict(request=following, response=final))
    return aggregate(attempts, 1, events, 'python-terminal', None)
