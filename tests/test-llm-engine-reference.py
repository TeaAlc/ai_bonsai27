#!/usr/bin/env python3
"""Check the reference workload and native and SSE measurement boundaries."""
import sys
sys.dont_write_bytecode = True

import importlib.util
import io
import json
import tempfile
import unittest
from collections import Counter
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from llm_engine_reference import PROTOCOL, case, phase_metrics, probe, read_plan, sse_events

ROOT = Path(__file__).resolve().parents[1]


class ReferenceTest(unittest.TestCase):
    def test_native_decode_excludes_the_prefill_token(self):
        phases = phase_metrics({'prompt_n': 4000, 'prompt_ms': 8000,
                                'predicted_n': 192, 'predicted_ms': 4000})
        self.assertEqual(phases['prefill'], {'tokens': 4000, 'seconds': 8.0, 'tokens_per_second': 500.0})
        self.assertEqual(phases['decode'], {'tokens': 191, 'seconds': 4.0, 'tokens_per_second': 47.75})
        self.assertIsNone(phase_metrics({'predicted_n': 1, 'predicted_ms': 0.001})['decode'])

    def test_event_boundary_joins_data_lines_and_ignores_comments(self):
        wire = io.BytesIO(b': heartbeat\r\n\r\ndata: {\r\ndata: "x": 1}\r\n\r\ndata: truncated')
        self.assertEqual(list(sse_events(wire, lambda: 5)), [(5, '{\n"x": 1}')])

    def test_probe_uses_final_usage_and_ignores_role_chunk_for_ttft(self):
        frames = [
            {'choices': [{'delta': {'role': 'assistant'}}]},
            {'choices': [{'delta': {'reasoning_content': 'reasoning'}}]},
            {'choices': [{'delta': {'content': ' K111 K222 K333'}}]},
            {'choices': [{'delta': {}, 'finish_reason': 'stop'}]},
            {'choices': [], 'usage': {'prompt_tokens': 4096, 'completion_tokens': 5, 'total_tokens': 4101},
             'timings': {'cache_n': 0, 'prompt_n': 4096, 'prompt_ms': 1000,
                         'predicted_n': 5, 'predicted_ms': 500}},
        ]
        wire = ''.join(f'data: {json.dumps(frame)}\n\n' for frame in frames) + 'data: [DONE]\n\n'
        response = io.BytesIO(wire.encode())
        response.headers = Message()
        response.headers['Content-Type'] = 'text/event-stream; charset=utf-8'
        item = case('a', 'prefill-4096', 'Archive', 384, codes=['K111', 'K222', 'K333'])
        with tempfile.TemporaryDirectory() as work, patch('llm_engine_reference.urlopen', return_value=response):
            result = probe('http://127.0.0.1:8080', item, Path(work) / 'a', 'llama.cpp')
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['phases']['decode']['tokens_per_second'], 8)
        markers = result['markers_seconds']
        self.assertLessEqual(markers['first_generated_delta'], markers['first_visible_delta'])
        self.assertLessEqual(markers['first_visible_delta'], markers['done'])

    def test_frozen_plan_counts_and_primes(self):
        plan = read_plan(ROOT / 'data/research/llm-engine-reference-v1/plan.json.gz')
        self.assertEqual(plan['protocol'], PROTOCOL)
        measured = [row['group'] for row in plan['cases'] if not row['warmup']]
        self.assertEqual([measured.count(label) for label in ('decode', 'prefill-4096', 'prefill-30400', 'cache-hit')],
                         [6, 3, 3, 3])
        self.assertEqual([row['group'] for row in plan['qualification']], ['retrieval-16000', 'retrieval-31400'])
        cache = [row for row in plan['cases'] if row['payload']['cache_prompt']]
        self.assertEqual(len(cache), 10)
        for prime, hit in zip(cache[::2], cache[1::2]):
            self.assertTrue(prime['warmup'])
            self.assertEqual((prime['group'], hit['group']), ('cache-prime', 'cache-hit'))
            self.assertEqual(prime['payload'], hit['payload'])

    def test_vision_pair_changes_only_the_image_and_answer(self):
        plan = read_plan(ROOT / 'data/research/llm-engine-reference-v1/vision-plan.json.gz')
        rows = plan['cases']
        self.assertEqual(Counter((row['vision_answer'], row['warmup']) for row in rows),
                         {('red square', True): 2, ('red square', False): 3,
                          ('blue circle', True): 2, ('blue circle', False): 3})
        first, second = [row['payload'] for row in rows[:2]]
        first_content, second_content = [body['messages'][0]['content'] for body in (first, second)]
        self.assertNotEqual(first_content[0], second_content[0])
        first_content[0] = second_content[0]
        self.assertEqual(first, second)

    def test_selected_reference_requires_both_evidence_indexes_and_image(self):
        spec = importlib.util.spec_from_file_location(
            'bonsai_comparison', ROOT / 'tests/compare-bonsai-inference.py')
        comparison = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(comparison)
        selection = read_plan(comparison.SELECTED_REFERENCE)
        indexes = [selection[track]['evidence_index_sha256'] for track in ('text', 'vision')]
        identity = [selection['image_id']]
        comparison.verify_selected({'evidence_sha256': indexes, 'identity': identity}, selection)
        changes = [(['wrong', indexes[1]], identity), ([indexes[0], 'wrong'], identity),
                   (indexes, ['sha256:wrong'])]
        for evidence, image in changes:
            with self.subTest(evidence=evidence, image=image):
                with self.assertRaisesRegex(ValueError, 'differs from the selected'):
                    comparison.verify_selected({'evidence_sha256': evidence, 'identity': image}, selection)


if __name__ == '__main__':
    unittest.main()
