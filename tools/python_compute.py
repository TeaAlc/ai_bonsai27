"""Bounded research-only Python tool in the existing restricted container image."""
import sys
sys.dont_write_bytecode = True
import json
import selectors
import subprocess
import time
import uuid
from pathlib import Path

IMAGE = 'docker.io/library/python:3.12-slim'
OUTPUT_LIMIT = 4096
TIMEOUT_SECONDS = 2


def execute(arguments, directory, *, separate_streams=False):
    """Run only model-supplied source; no assertions, references or host secrets."""
    if (not isinstance(arguments, dict) or set(arguments) != {'code'}
            or not isinstance(arguments['code'], str)
            or not 1 <= len(arguments['code'].encode('utf-8')) <= 16384):
        return {'ok': False, 'error': 'Expected code string of 1 through 16384 UTF-8 bytes'}
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    source = directory / 'program.py'
    source.write_text(arguments['code'], encoding='utf-8')
    source.chmod(0o644)
    name = 'bonsai-compute-' + uuid.uuid4().hex
    command = ['podman', 'run', '--rm', '--pull=never', '--name', name,
               '--network', 'none', '--read-only', '--memory', '128m', '--cpus', '1',
               '--pids-limit', '32', '--cap-drop', 'all',
               '--security-opt', 'no-new-privileges', '--user', '65534:65534',
               '-v', str(source.resolve()) + ':/program.py:ro', IMAGE,
               'python', '-I', '-B', '/program.py']
    started = time.monotonic()
    output = bytearray()
    streams = {'stdout': bytearray(), 'stderr': bytearray()}
    error = None
    process = None
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE if separate_streams else subprocess.STDOUT)
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ, 'stdout')
            if separate_streams:
                selector.register(process.stderr, selectors.EVENT_READ, 'stderr')
            while selector.get_map():
                remaining = TIMEOUT_SECONDS - (time.monotonic() - started)
                if remaining <= 0:
                    error = 'Execution exceeded two seconds including container startup'
                    break
                for key, _ in selector.select(min(remaining, 0.1)):
                    chunk = key.fileobj.read1(4096)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    available = OUTPUT_LIMIT - len(output)
                    output.extend(chunk[:available])
                    streams[key.data].extend(chunk[:available])
                    if len(chunk) > available:
                        error = 'Combined output exceeded 4096 bytes'
                        break
                if error:
                    break
        if error:
            process.kill()
        code = process.wait(timeout=3)
        if separate_streams:
            decoded_streams = {}
            for stream_name, stream_bytes in streams.items():
                try:
                    decoded_streams[stream_name] = stream_bytes.decode('utf-8')
                except UnicodeDecodeError:
                    decoded_streams[stream_name] = stream_bytes.decode('utf-8', errors='replace')
                    error = error or 'A stream was not complete valid UTF-8'
            # Diagnostic read-order chunks are not a chronological merged stream.
            decoded = output.decode('utf-8', errors='replace')
        else:
            try:
                decoded = output.decode('utf-8')
            except UnicodeDecodeError:
                decoded = output.decode('utf-8', errors='replace')
                error = error or 'Output was not complete valid UTF-8'
        result = dict(ok=error is None and code == 0, exit_code=code, output=decoded)
        if separate_streams:
            result.update(stdout=decoded_streams['stdout'], stderr=decoded_streams['stderr'],
                          output_order='Diagnostic selector read order; not chronological')
        if error:
            result['error'] = error
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=3)
            process.stdout.close()
            if separate_streams:
                process.stderr.close()
        cleanup = subprocess.run(['podman', 'rm', '--force', '--time', '0', name], capture_output=True, timeout=15)
        if cleanup.returncode and b'no container with name or ID' not in cleanup.stderr:
            # Check absence rather than interpreting a failed cleanup as success.
            absent = subprocess.run(['podman', 'container', 'exists', name], capture_output=True, timeout=10)
            if absent.returncode != 1:
                raise RuntimeError('Unable to confirm compute container cleanup')
    result['seconds'] = time.monotonic() - started
    (directory / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result
