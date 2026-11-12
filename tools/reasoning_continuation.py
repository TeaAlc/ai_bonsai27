"""Reconstructed assistant-prefix continuation; never a KV-cache resume."""
import sys
sys.dont_write_bytecode = True
import copy
from reasoning_profiles import known_return

VERSION = 1
DELIMITERS = ('<think>', '</think>', '<|im_start|>', '<|im_end|>')


def content_request(request, returned):
    """Continue only a known capped, already visible text answer.

    The second generation cap preserves the original total generated-token
    allowance. Repeated prefix tokens in the new prompt remain actual costs.
    """
    known_return(returned)
    choice = returned['choices'][0]
    message = choice['message']
    reasoning = message.get('reasoning_content') or ''
    content = message.get('content') or ''
    remaining = request['max_tokens'] - returned['usage']['completion_tokens']
    if (choice['finish_reason'] != 'length' or not reasoning.strip() or not content.strip()
            or remaining <= 0 or any(tag in reasoning + content for tag in DELIMITERS)):
        raise ValueError('No unambiguous already-visible capped answer to continue')
    if (request.get('stream', False) or request.get('n', 1) != 1
            or request.get('reasoning_effort') != 'medium'
            or any(key in request for key in ('tools', 'response_format', 'continue_final_message',
                                               'reasoning_budget_tokens', 'thinking_budget_tokens'))):
        raise ValueError('Unsupported outer continuation contract')
    result = copy.deepcopy(request)
    result['messages'].append({'role': 'assistant', 'reasoning_content': reasoning,
                               'content': content})
    result['continue_final_message'] = 'content'
    result['add_generation_prompt'] = False
    result['max_tokens'] = remaining
    return result
