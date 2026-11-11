"""Build explicit assistant-reasoning continuation requests for the pinned server.

This does not snapshot, fork or restore a KV cache. Every new request's actual
prompt/completion usage must be charged by the caller. Experimental text only.
"""
import sys
sys.dont_write_bytecode = True
import copy

NOTE_HEADER = '\n\n[Unverified reviewer note; may be mistaken]\n'


def append_note(prefix, note=None):
    if not isinstance(prefix, str) or not prefix.strip():
        raise ValueError('A nonempty reasoning prefix is required')
    # A completed reasoning span cannot be continued as an open reasoning span.
    # Reject instead of deleting delimiters or silently rewriting the trace.
    if any(delimiter in prefix for delimiter in ('<think>', '</think>', '<|im_end|>', '<|im_start|>')):
        raise ValueError('Prefix contains a structural delimiter')
    if note is None:
        return prefix
    if not isinstance(note, str) or not note.strip() or len(note.split()) > 15:
        raise ValueError('A reviewer note must contain one to fifteen words')
    if any(delimiter in note for delimiter in ('<think>', '</think>', '<|im_end|>', '<|im_start|>')):
        raise ValueError('Note contains a structural delimiter')
    return prefix + NOTE_HEADER + note


def continue_request(request, prefix, note=None):
    messages = request.get('messages')
    if (not isinstance(messages, list) or not messages or messages[-1].get('role') != 'user'
            or any(message.get('role') not in ('system','user','assistant')
                   or not isinstance(message.get('content'), str) for message in messages)
            or request.get('stream', False) or request.get('n', 1) != 1
            or any(key in request for key in ('tools','response_format','continue_final_message',
                                              'reasoning_budget_tokens','thinking_budget_tokens'))):
        raise ValueError('Requires one nonstreamed text completion ending in a user message without tools, schema or budget')
    if request.get('reasoning_effort') != 'medium':
        raise ValueError('This prototype requires explicit medium reasoning')
    if request.get('chat_template_kwargs', {}).get('enable_thinking', True) is not True:
        raise ValueError('Reasoning continuation requires thinking enabled')
    result = copy.deepcopy(request)
    result['messages'].append({'role':'assistant', 'content':'',
                               'reasoning_content':append_note(prefix,note)})
    result['continue_final_message'] = 'reasoning_content'
    result['add_generation_prompt'] = False
    return result
