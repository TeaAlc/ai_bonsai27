"""Restricted code checks with bounded host output; independent of frozen runs."""
import sys
sys.dont_write_bytecode = True
import os
import selectors
import subprocess
import time
import uuid
from pathlib import Path


def capture(command, timeout, output_limit=65536):
    """Drain both pipes, terminating on a combined byte limit or deadline."""
    before = time.monotonic()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    streams = {'stdout': bytearray(), 'stderr': bytearray()}
    failure = None
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ, 'stdout')
            selector.register(process.stderr, selectors.EVENT_READ, 'stderr')
            while selector.get_map():
                remaining = timeout - (time.monotonic() - before)
                if remaining <= 0:
                    failure = 'timeout'
                    break
                for key, _ in selector.select(min(remaining, 0.1)):
                    data = os.read(key.fileobj.fileno(), 8192)
                    if not data:
                        selector.unregister(key.fileobj)
                        continue
                    available = output_limit - sum(map(len, streams.values()))
                    streams[key.data].extend(data[:available])
                    if len(data) > available:
                        failure = 'output_limit'
                        break
                if failure:
                    break
            if not failure:
                remaining = timeout - (time.monotonic() - before)
                try:
                    process.wait(timeout=max(0, remaining))
                except subprocess.TimeoutExpired:
                    failure = 'timeout'
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdout.close()
        process.stderr.close()
    return {'returncode': process.returncode, 'failure': failure,
            **{name: bytes(value).decode('utf-8', errors='replace') for name, value in streams.items()}}


def run_generated(code, assertions, source, timeout=8):
    source = Path(source)
    source.write_text(code + '\n')
    container = 'bonsai-public-check-' + uuid.uuid4().hex
    marker = 'BONSAI_ASSERTIONS_COMPLETED_' + uuid.uuid4().hex
    harness = source.with_suffix('.harness.py')
    harness.write_text('import runpy\nnamespace = runpy.run_path("/generated.py")\n'
                       + 'exec(' + repr(assertions) + ', namespace)\nprint(' + repr(marker) + ')\n')
    command = ['podman', 'run', '--rm', '--name', container, '--network', 'none',
               '--read-only', '--memory', '128m', '--cpus', '1', '--pids-limit', '32',
               '--cap-drop', 'all', '--security-opt', 'no-new-privileges',
               '-v', str(source.resolve()) + ':/generated.py:ro',
               '-v', str(harness.resolve()) + ':/harness.py:ro',
               'docker.io/library/python:3.12-slim', 'python', '-I', '-B', '/harness.py']
    try:
        result = capture(command, timeout)
        return {'passed': (result['failure'] is None and result['returncode'] == 0
                           and marker in result['stdout'].splitlines()), **result}
    finally:
        cleanup = capture(['podman', 'rm', '--force', '--ignore', container], 15)
        if cleanup['failure'] or cleanup['returncode']:
            raise RuntimeError('Restricted public-check container cleanup failed')
