"""Retained SSE transport and deterministic replay for native event exits."""
import sys
sys.dont_write_bytecode = True
import json
import time
import urllib.request
from reasoning_event_exit import detect_loop

VERSION = 1


def collect(lines, enabled, force):
    """Assemble one text completion. Force receives only observed stream state."""
    reasoning, answer = '', ''
    ids, finishes, usages = set(), [], []
    first, timings, trigger_record = None, None, None
    done = False
    number = 0
    for line in lines:
        if not line.startswith(b'data: '):
            continue
        payload = line[6:].strip()
        if payload == b'[DONE]':
            done = True
            break
        event = json.loads(payload.decode('utf-8'))
        number += 1
        if event.get('error'):
            raise ValueError('Native stream error event; usage may be unknown')
        if first is None:
            first = event
        if event.get('id'):
            ids.add(event['id'])
        if len(ids) > 1:
            raise ValueError('Multiple completion IDs in one stream')
        if event.get('usage'):
            usages.append(event['usage'])
        if event.get('timings'):
            timings = event['timings']
        for choice in event.get('choices', []):
            if choice.get('index') != 0:
                raise ValueError('Unexpected streamed choice index')
            delta = choice.get('delta', {})
            if delta.get('tool_calls') or delta.get('function_call'):
                raise ValueError('Native text stream cannot contain tool calls')
            reasoning += delta.get('reasoning_content') or ''
            answer += delta.get('content') or ''
            if choice.get('finish_reason'):
                finishes.append(choice['finish_reason'])
        if enabled and trigger_record is None:
            trigger = detect_loop(reasoning, answer)
            if trigger is not None:
                if len(ids) != 1:
                    raise ValueError('Cannot control an unidentified completion')
                request = {'id': next(iter(ids)), 'action': 'reasoning_end'}
                record = force(request, trigger, number)
                trigger_record = {'event_number': number, 'trigger': trigger,
                                  'request': request, 'control': record}
    if not done or len(ids) != 1 or len(usages) != 1 or len(finishes) != 1:
        raise ValueError('Incomplete native SSE identity, usage, finish or DONE')
    usage = usages[0]
    keys = ('prompt_tokens', 'completion_tokens', 'total_tokens')
    if (any(type(usage.get(key)) is not int or usage[key] < 0 for key in keys)
            or usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']):
        raise ValueError('Missing or inconsistent actual stream usage')
    response = {'id': next(iter(ids)), 'object': 'chat.completion',
                'created': first.get('created'), 'model': first.get('model'),
                'choices': [{'index': 0, 'finish_reason': finishes[0],
                             'message': {'role': 'assistant', 'content': answer,
                                         'reasoning_content': reasoning}}],
                'usage': usage, 'bonsai_native_stream': {
                    'version': VERSION, 'event_exit_enabled': enabled,
                    'trigger': trigger_record}}
    if timings is not None:
        response['timings'] = timings
    return response


def stream_chat(base, body, directory, timeout, opener, post, save, enabled):
    """No retry; partial raw SSE is retained if delivery or generation fails."""
    deadline = time.monotonic() + timeout
    request = urllib.request.Request(base + '/v1/chat/completions',
        json.dumps(body, ensure_ascii=False).encode('utf-8'),
        {'Content-Type': 'application/json'})

    def force(control_request, trigger, number):
        save(directory / 'control-request.json', {
            'request': control_request, 'trigger': trigger, 'event_number': number})
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Native control deadline reached; no retry')
        before = time.monotonic()
        result = post(base, '/v1/chat/completions/control', control_request, min(5, remaining))
        record = {'response': result, 'seconds': time.monotonic() - before}
        save(directory / 'control-response.json', record)
        # A late/rejected control still costs time. Continue this same stream
        # to retain final usage; never replay the generation or issue a judge.
        return record

    with (directory / 'stream.sse').open('wb') as saved:
        with opener(request, timeout=timeout) as upstream:
            def retained_lines():
                for line in upstream:
                    saved.write(line)
                    saved.flush()
                    if time.monotonic() > deadline:
                        raise TimeoutError('Native stream request deadline reached; no retry')
                    yield line
            return collect(retained_lines(), enabled, force)


def audit_stream(directory, expected, enabled, read):
    """The caller must checksum-audit every file before invoking this replay."""
    fired = False

    def force(request, trigger, number):
        nonlocal fired
        fired = True
        recorded_request = read(directory / 'control-request.json')
        if recorded_request != {'request': request, 'trigger': trigger, 'event_number': number}:
            raise ValueError('Native control was not based on the retained observed prefix')
        record = read(directory / 'control-response.json')
        if type(record.get('seconds')) not in (int, float) or record['seconds'] < 0:
            raise ValueError('Invalid native control duration')
        return record

    with (directory / 'stream.sse').open('rb') as lines:
        rebuilt = collect(lines, enabled, force)
    if not fired and any((directory / name).exists() for name in
                         ('control-request.json', 'control-response.json')):
        raise ValueError('Unexplained native control without a retained trigger')
    if rebuilt != expected:
        raise ValueError('Reconstructed SSE response differs from retained response')
    return rebuilt
