"""Own both services, forward stops to their groups and preserve failure status."""
import sys
sys.dont_write_bytecode = True
import os
import signal
import subprocess
import time
from settings import Settings


def main():
    settings = Settings.read()
    children = []
    stopping = 0

    def signal_child(child, signum):
        if child.poll() is None:
            try:
                os.killpg(child.pid, signum)
            except ProcessLookupError:
                pass

    def spawn(arguments, **kwargs):
        previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
        try:
            # This launcher has no threads. Register each process before a
            # pending stop can run; unblock signals in the exec'd child.
            child = subprocess.Popen(arguments, start_new_session=True,
                preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask), **kwargs)
            children.append(child)
            return child
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)

    def stop(signum, frame):
        nonlocal stopping
        stopping = 128 + signum
        for child in children:
            signal_child(child, signum)

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, stop)
    try:
        # Finish image preparation before letting the LLM consume GPU memory.
        if settings.enabled:
            child = spawn([sys.executable, '-B', '/opt/bonsai/image/download.py'])
            status = child.wait()
            if status or stopping:
                return stopping or (status if status > 0 else 128 - status)
            children.remove(child)
        if settings.mcp_enabled and not stopping:
            spawn([sys.executable, '-B', '/opt/bonsai/image/api.py'])
            spawn([sys.executable, '-B', '/opt/bonsai/image/server.py'])
        if settings.llm_enabled and not stopping:
            environment = dict(os.environ, BONSAI_IMAGE_SUPERVISED='1',
                               BONSAI_IMAGE_INTERNAL_LLM_PORT=str(settings.llm_port),
                               BONSAI_IMAGE_INTERNAL_LLM_HOST='127.0.0.1')
            spawn(['/usr/local/bin/bonsai-server', *sys.argv[1:]], env=environment)
        while children:
            for child in children:
                status = child.poll()
                if status is not None:
                    return stopping or (status if status > 0 else 128 - status if status < 0 else 1)
            time.sleep(0.2)
    finally:
        for child in children:
            signal_child(child, signal.SIGTERM)
        deadline = time.monotonic() + 15
        for child in children:
            try:
                child.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except ValueError as error:
        print(f'Image configuration error: {error}', file=sys.stderr)
        raise SystemExit(2)
