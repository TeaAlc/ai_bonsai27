#!/usr/bin/env -S python3 -B
"""Regression checks for LAN API transport and the real vision CLI."""
import sys
sys.dont_write_bytecode = True
import json
import os
import socket
import socketserver
import struct
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch
import api_http


class TransportTests(unittest.TestCase):
    def test_localhost_uses_published_ipv4_when_ipv6_resets(self):
        ipv6_requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                self.send_response(200 if self.path == '/v1/models' else 404)
                self.end_headers()
                self.wfile.write(b'{"data":[{"id":"bonsai2-27b"}]}')
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"Unicorns"}}]}')
        class Reset(socketserver.BaseRequestHandler):
            def handle(self):
                ipv6_requests.append(True)
                self.request.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
        class IPv6Server(socketserver.ThreadingTCPServer):
            address_family = socket.AF_INET6
            daemon_threads = True
            def server_bind(self):
                self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                super().server_bind()
        ipv4 = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        try:
            try:
                ipv6 = IPv6Server(('::1', ipv4.server_port), Reset)
            except OSError as error:
                self.skipTest(f'IPv6 loopback unavailable: {error}')
            try:
                for server in (ipv4, ipv6):
                    threading.Thread(target=server.serve_forever, daemon=True).start()
                result = subprocess.run([str(Path(__file__).resolve().parents[1] / 'simple_request.sh'),
                                         f'localhost:{ipv4.server_port}'],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)['choices'][0]['message']['content'], 'Unicorns')
                self.assertEqual(ipv6_requests, [])
            finally:
                ipv6.shutdown()
                ipv6.server_close()
                ipv4.shutdown()
        finally:
            ipv4.server_close()

    def test_all_address_errors_are_preserved(self):
        endpoints = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('192.0.2.1', 8080)),
                     (socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('2001:db8::1', 8080, 0, 0))]
        sockets = [Mock(), Mock()]
        sockets[0].connect.side_effect = ConnectionRefusedError(111, 'Connection refused')
        sockets[1].connect.side_effect = OSError(101, 'Network is unreachable')
        with patch.object(socket, 'getaddrinfo', return_value=endpoints), \
                patch.object(socket, 'socket', side_effect=sockets):
            with self.assertRaises(OSError) as failure:
                api_http.connect(('mintai', 8080), 1)
        self.assertIn('Connection refused', str(failure.exception))
        self.assertIn('Network is unreachable', str(failure.exception))
        for connection in sockets:
            connection.close.assert_called_once()

    def test_ipv4_is_preferred_before_accepted_but_broken_ipv6(self):
        endpoints = [(socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('::1', 8080, 0, 0)),
                     (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 8080))]
        sockets = [Mock(), Mock()]
        with patch.object(socket, 'getaddrinfo', return_value=endpoints), \
                patch.object(socket, 'socket', side_effect=sockets):
            self.assertIs(api_http.connect(('host', 8080), 1), sockets[0])
        sockets[0].connect.assert_called_once_with(('127.0.0.1', 8080))
        sockets[0].close.assert_not_called()
        sockets[1].connect.assert_not_called()

    def test_ipv6_fallback_after_ipv4_failure(self):
        endpoints = [(socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('::1', 8080, 0, 0)),
                     (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 8080))]
        sockets = [Mock(), Mock()]
        sockets[0].connect.side_effect = ConnectionRefusedError(111, 'Connection refused')
        with patch.object(socket, 'getaddrinfo', return_value=endpoints), \
                patch.object(socket, 'socket', side_effect=sockets):
            self.assertIs(api_http.connect(('host', 8080), 1), sockets[1])
        sockets[0].close.assert_called_once()
        sockets[1].connect.assert_called_once_with(('::1', 8080, 0, 0))

    def test_vision_cli_ignores_proxy_and_prints_json(self):
        captured = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                self.send_response(200 if self.path == '/v1/models' else 404)
                self.end_headers()
                self.wfile.write(b'{"data":[{"id":"neutrino-2"}]}')
            def do_POST(self):
                captured.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"Unicorns"}}]}')
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            environment = dict(os.environ, http_proxy='http://127.0.0.1:1',
                               HTTP_PROXY='http://127.0.0.1:1', no_proxy='', NO_PROXY='')
            process = subprocess.run([str(Path(__file__).resolve().parents[1] / 'simple_request.sh'),
                                      f'localhost:{server.server_port}'], env=environment,
                                     capture_output=True, text=True, timeout=10)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertIn('\n  "choices"', process.stdout)
            self.assertEqual(json.loads(process.stdout)['choices'][0]['message']['content'], 'Unicorns')
            self.assertEqual(captured[0]['model'], 'neutrino-2')
            self.assertTrue(captured[0]['messages'][0]['content'][1]['image_url']['url'].startswith('data:image/png;base64,'))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
