#!/usr/bin/env -S python3 -B
"""Real process-group cleanup on sibling failure and direct supervisor SIGTERM."""
import sys
sys.dont_write_bytecode = True
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
driver = '''
import sys
sys.dont_write_bytecode=True
import os, subprocess
sys.path.insert(0, sys.argv[1])
import launcher
real=subprocess.Popen
counter=0
output=sys.argv[2]
mode=sys.argv[3]
def start(args, **kwargs):
    global counter
    counter+=1
    if counter==1:
        code='pass'
    elif counter==4 and mode=='fail':
        code='import time; time.sleep(0.5); raise SystemExit(42)'
    else:
        code='import time; time.sleep(120)'
    child=real([sys.executable,'-B','-c',code],**kwargs)
    with open(output+'/pids','a') as stream:
        stream.write(str(child.pid)+'\\n')
    return child
launcher.subprocess.Popen=start
raise SystemExit(launcher.main())
'''
for mode in ('fail','stop'):
    with tempfile.TemporaryDirectory(dir='/tmp/bonsai27',prefix='image-supervisor-test.') as directory:
        env=dict(os.environ,BONSAI_IMAGE_ENABLED='1',BONSAI_IMAGE_LLM_ENABLED='1')
        process=subprocess.Popen([sys.executable,'-B','-c',driver,str(root/'data/image'),directory,mode],env=env)
        try:
            if mode=='stop':
                deadline=time.monotonic()+10
                while time.monotonic()<deadline:
                    file=Path(directory)/'pids'
                    if file.exists() and len(file.read_text().splitlines())==4:
                        break
                    time.sleep(.05)
                else:
                    raise AssertionError('Supervisor did not start both services')
                process.send_signal(signal.SIGTERM)
            status=process.wait(timeout=20)
            assert status==(42 if mode=='fail' else 143),(mode,status)
            for value in (Path(directory)/'pids').read_text().splitlines():
                try:
                    os.kill(int(value),0)
                except ProcessLookupError:
                    pass
                else:
                    raise AssertionError('Leaked child '+value)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        print('Passed image supervisor',mode,status)
