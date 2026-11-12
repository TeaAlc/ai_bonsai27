#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_stream import collect, audit_stream


def wire(events, done=True):
    return [b'data: ' + json.dumps(event, ensure_ascii=False).encode('utf-8') + b'\n\n'
            for event in events] + ([b'data: [DONE]\n\n'] if done else [])


def event(delta=None, finish=None, usage=None):
    item = {'id': 'synthetic-completion', 'model': 'synthetic-model', 'created': 17,
            'choices': [{'index': 0, 'delta': delta or {}, 'finish_reason': finish}]}
    if usage is not None:
        item['usage'] = usage
    return item


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.usage = {'prompt_tokens': 7, 'completion_tokens': 11, 'total_tokens': 18}
        self.events = [event({'reasoning_content': 'Zürich 𠮷 🦊.'}),
                       event({'content': 'The result.'}), event(finish='stop'),
                       dict(event(usage=self.usage), choices=[])]

    def test_unicode_and_actual_usage_and_length_are_preserved(self):
        result = collect(wire(self.events), False, lambda *args: self.fail('Unexpected control'))
        self.assertEqual(result['choices'][0]['message']['reasoning_content'], 'Zürich 𠮷 🦊.')
        self.assertEqual(result['usage'], self.usage)
        self.events[2]['choices'][0]['finish_reason'] = 'length'
        self.assertEqual(collect(wire(self.events), False, None)['choices'][0]['finish_reason'], 'length')

    def test_incomplete_error_or_ambiguous_usage_is_rejected(self):
        variants = [wire(self.events, False), wire(self.events[:-1]),
                    wire(self.events + [self.events[-1]]),
                    wire([{'error': {'message': 'synthetic failure'}}])]
        broken = copy.deepcopy(self.events)
        broken[-1]['usage']['total_tokens'] = 99
        variants.append(wire(broken))
        for lines in variants:
            with self.assertRaises(ValueError):
                collect(lines, False, None)

    def test_native_loop_fires_once_and_audits_observed_prefix(self):
        paragraph = 'A synthetic repeated derivation preserves the exact symbols and constraints. ' * 2
        reasoning = 'An independent setup line. ' * 35 + '\n\n' + (paragraph + '\n\n') * 6
        events = [event({'reasoning_content': reasoning[:i + 113][i:]})
                  for i in range(0, len(reasoning), 113)] + self.events[1:]
        calls = []
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            def force(request, trigger, number):
                calls.append(request)
                (directory / 'control-request.json').write_text(json.dumps({
                    'request': request, 'trigger': trigger, 'event_number': number}))
                record = {'response': {'success': True}, 'seconds': .01}
                (directory / 'control-response.json').write_text(json.dumps(record))
                return record
            lines = wire(events)
            result = collect(lines, True, force)
            self.assertEqual(len(calls), 1)
            (directory / 'stream.sse').write_bytes(b''.join(lines))
            read = lambda path: json.loads(path.read_text())
            self.assertEqual(audit_stream(directory, result, True, read), result)
            recorded = read(directory / 'control-request.json')
            recorded['event_number'] += 1
            (directory / 'control-request.json').write_text(json.dumps(recorded))
            with self.assertRaises(ValueError):
                audit_stream(directory, result, True, read)
            control = collect(lines, False, lambda *args: self.fail('Armed control must not fire'))
            self.assertIsNone(control['bonsai_native_stream']['trigger'])


if __name__ == '__main__':
    unittest.main()
