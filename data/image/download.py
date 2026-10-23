"""Pinned resumable image artifacts with SHA256 checks and owned directory locks."""
import sys
sys.dont_write_bytecode = True
import hashlib
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from settings import Settings
from model_cache import filename

worker = None


def stop(signum, frame):
    if worker is not None:
        worker.send_signal(signum)
    # Unwind Popen.wait before reaping: waiting recursively from a signal
    # handler can deadlock on subprocess's internal waitpid lock.
    raise SystemExit(128 + signum)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(settings):
    global worker
    # Initialization, not just NVML, must work before the first network operation.
    driver = ctypes.CDLL('libcuda.so.1')
    device = ctypes.c_int()
    if driver.cuInit(0) != 0 or driver.cuDeviceGet(ctypes.byref(device), 0) != 0:
        raise RuntimeError('CUDA device 0 initialization failed; no models were downloaded')
    groups = {'native'} if settings.encoder == 'native' else {'native', 'small', 'adapter'}
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, stop)
    for item in json.loads(Path(__file__).with_name('models.json').read_text()):
        if item['group'] not in groups:
            continue
        if settings.encoder == 'small-cpu' and item['path'].startswith('native/text_encoder-hqq-4bit/'):
            continue
        target = settings.model_dir / filename(item)
        target.parent.mkdir(parents=True, exist_ok=True)
        lock = target.with_name(target.name + '.lock.d')
        deadline = time.monotonic() + settings.download_wait_seconds
        owned = False
        try:
            while not owned:
                previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
                try:
                    lock.mkdir()
                    owned = True
                except FileExistsError:
                    pass
                finally:
                    signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)
                if not owned:
                    if time.monotonic() > deadline:
                        raise TimeoutError(f'Image download lock timeout: {lock}; check the owning downloader')
                    time.sleep(1)
            if target.is_file() and target.stat().st_size == item['size'] and digest(target) == item['sha256']:
                continue
            # Reuse the previous nested cache without redownloading weights.
            # Hard-link only verified files on this persistent filesystem.
            for legacy in (settings.model_dir / 'image' / item['path'],
                           settings.model_dir / item['path']):
                if legacy.is_file() and legacy.stat().st_size == item['size'] and digest(legacy) == item['sha256']:
                    try:
                        temporary = target.with_name(target.name + '.reuse')
                        temporary.unlink(missing_ok=True)
                        os.link(legacy, temporary)
                        os.replace(temporary, target)
                    except OSError:
                        # A cross-filesystem legacy mount can still use curl.
                        temporary.unlink(missing_ok=True)
                    break
            if target.is_file() and target.stat().st_size == item['size'] and digest(target) == item['sha256']:
                continue
            partial = target.with_name(target.name + '.part')
            print(f'Preparing verified image artifact: {item["path"]}', file=sys.stderr, flush=True)
            previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
            try:
                worker = subprocess.Popen(['curl', '--fail', '--location', '--retry', '3',
                                           '--connect-timeout', '30', '--max-time', str(settings.download_timeout),
                                           '--continue-at', '-', '--output', str(partial), item['url']],
                                          stdout=sys.stderr, stderr=sys.stderr,
                                          # The worker must receive stop signals, not
                                          # inherit our temporary registration mask.
                                          preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask))
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)
            status = worker.wait()
            worker = None
            if status:
                raise RuntimeError(f'Image artifact download failed: {item["path"]} (exit={status})')
            if partial.stat().st_size != item['size'] or digest(partial) != item['sha256']:
                raise ValueError(f'Image checksum mismatch: {item["path"]}; remove its .part before retrying')
            os.replace(partial, target)
        finally:
            if worker is not None:
                try:
                    worker.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait()
                worker = None
            if owned:
                lock.rmdir()


if __name__ == '__main__':
    prepare(Settings.read())
