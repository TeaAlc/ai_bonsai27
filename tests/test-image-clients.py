#!/usr/bin/env -S python3 -B
"""Exercise both public scripts over real HTTP and inspect warmup ordering/files."""
import sys
sys.dont_write_bytecode = True
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII='


class Clients(unittest.TestCase):
    def test_public_scripts_and_warmed_protocol(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200); self.end_headers()
                self.wfile.write(b'{"engine":"fixture"}')

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                requests.append(body)
                self.send_response(200); self.end_headers()
                self.wfile.write(json.dumps({'created': 1, 'data': [{'b64_json':PNG} for _ in range(body.get('n', 1))],
                    'bonsai':[{'success':True, 'cuda_peak_allocated_bytes':123, 'cuda_peak_reserved_bytes':456,
                               'process_peak_rss_bytes':789, 'process_rss_bytes':700}]}).encode())

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        try:
            with tempfile.TemporaryDirectory(dir='/tmp/bonsai27') as directory:
                directory = Path(directory)
                env = dict(os.environ, BONSAI_BASE_URL=f'http://127.0.0.1:{server.server_port}/v1',
                           BONSAI_IMAGE_HOST_OUTPUT_DIR=str(directory/'outputs'),
                           BONSAI_IMAGE_BENCHMARK_RESULT=str(directory/'report.json'))
                for script in ('simple_image_request.sh', 'simple_image_benchmark.sh'):
                    run = subprocess.run([str(ROOT/script)], cwd=directory, env=env,
                                         capture_output=True, text=True, timeout=30)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertIsInstance(json.loads(run.stdout), dict)
                self.assertEqual(len(requests), 15)
                self.assertEqual([x['size'] for x in requests[1:]], ['512x512']*9+['1024x1024']*5)
                report = json.loads((directory/'report.json').read_text())
                self.assertEqual(len(report['warmups']), 4)
                self.assertEqual(len(report['records']), 6)
                self.assertEqual(len(report['quality_records']), 4)
                self.assertEqual(report['summary']['1024']['completed'], 3)
                self.assertEqual(len(list((directory/'outputs').rglob('*.png'))), 15)
                self.assertFalse((directory/'models').exists())
        finally:
            server.shutdown(); server.server_close(); thread.join()


if __name__ == '__main__':
    unittest.main()
