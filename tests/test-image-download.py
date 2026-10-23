#!/usr/bin/env -S python3 -B
"""Image cache verification, driver-first downloads and owned-lock cancellation."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

PROJECT = Path(__file__).resolve().parents[1]
DRIVER = '''
import sys
sys.dont_write_bytecode=True
import os
sys.path.insert(0,sys.argv[1])
import download
class Driver:
    def cuInit(self, value):
        return int(os.environ.get('FIXTURE_DRIVER_ERROR','0'))
    def cuDeviceGet(self, pointer, index):
        return 0
download.ctypes.CDLL=lambda name:Driver()
download.prepare(download.Settings.read())
'''
CURL = '''#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode=True
import os,signal,time
from pathlib import Path
Path(os.environ['FIXTURE_PID']).write_text(str(os.getpid()))
output=Path(sys.argv[sys.argv.index('--output')+1])
output.write_bytes(b'partial')
if os.environ.get('FIXTURE_SLOW')=='1':
    signal.signal(signal.SIGTERM,lambda s,f:sys.exit(143))
    while True:time.sleep(.1)
output.write_bytes(b'wrong' if os.environ.get('FIXTURE_BAD')=='1' else b'model')
'''


class ImageDownloads(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir='/tmp/bonsai27',prefix='image-download-test.')
        self.root = Path(self.temporary.name)
        for name in ('download.py','settings.py','model_cache.py'):
            shutil.copy2(PROJECT/'data/image'/name,self.root/name)
        pins=[{'group':'native','path':'native/model.bin','url':'https://fixture.invalid/model',
               'size':5,'sha256':hashlib.sha256(b'model').hexdigest()}]
        (self.root/'models.json').write_text(json.dumps(pins))
        binary=self.root/'bin';binary.mkdir()
        (binary/'curl').write_text(CURL);(binary/'curl').chmod(0o755)
        self.env=dict(os.environ,PATH=str(binary)+':'+os.environ['PATH'],
                      BONSAI_IMAGE_ENABLED='1',BONSAI_IMAGE_LLM_ENABLED='0',
                      BONSAI_IMAGE_PROFILE='staged',BONSAI_IMAGE_ENCODER='native',
                      BONSAI_IMAGE_MODEL_DIR=str(self.root/'cache'),
                      BONSAI_IMAGE_DOWNLOAD_WAIT_SECONDS='1',
                      BONSAI_IMAGE_DOWNLOAD_TIMEOUT='2',FIXTURE_PID=str(self.root/'worker.pid'))
        self.command=[sys.executable,'-B','-c',DRIVER,str(self.root)]
        self.target=self.root/'cache/Bonsai-Image-4B-native--model.bin'
        self.lock=self.target.with_name(self.target.name+'.lock.d')

    def tearDown(self):
        self.temporary.cleanup()

    def run_download(self, **overrides):
        return subprocess.run(self.command,env=dict(self.env,**overrides),capture_output=True,text=True,timeout=10)

    def test_verified_reuse_and_repair(self):
        self.assertEqual(self.run_download().returncode,0)
        self.assertEqual(self.target.read_bytes(),b'model')
        (self.root/'worker.pid').unlink()
        self.assertEqual(self.run_download().returncode,0)
        self.assertFalse((self.root/'worker.pid').exists())
        self.target.write_bytes(b'other')
        self.assertEqual(self.run_download().returncode,0)
        self.assertEqual(self.target.read_bytes(),b'model')
        self.assertFalse(self.lock.exists())

    def test_flat_cache_reuses_verified_legacy_and_builds_view(self):
        legacy = self.root/'cache/image/native/model.bin'
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes(b'model')
        self.assertEqual(self.run_download().returncode, 0)
        self.assertFalse((self.root/'worker.pid').exists())
        self.assertEqual(self.target.stat().st_ino, legacy.stat().st_ino)
        code = ('from model_cache import model_view; from pathlib import Path; '
                'v=model_view(Path(' + repr(str(self.root/'cache')) + ')); '
                'assert (Path(v.name)/"native/model.bin").read_bytes()==b"model"; '
                'v.cleanup()')
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=self.root,
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_driver_failure_precedes_network(self):
        result=self.run_download(FIXTURE_DRIVER_ERROR='100')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('no models were downloaded',result.stderr)
        self.assertFalse((self.root/'worker.pid').exists())
        self.assertFalse((self.root/'cache').exists())

    def test_checksum_failure_preserves_existing_file(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(b'previous')
        result=self.run_download(FIXTURE_BAD='1')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(self.target.read_bytes(),b'previous')
        self.assertFalse(self.lock.exists())

    def test_foreign_lock_is_not_removed(self):
        self.lock.mkdir(parents=True)
        self.assertNotEqual(self.run_download().returncode,0)
        self.assertTrue(self.lock.exists())
        self.assertFalse((self.root/'worker.pid').exists())

    def test_stop_reaches_worker_and_releases_only_owned_lock(self):
        foreign=self.root/'foreign.lock.d';foreign.mkdir()
        process=subprocess.Popen(self.command,env=dict(self.env,FIXTURE_SLOW='1'),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        worker=None
        try:
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                marker=self.root/'worker.pid'
                if marker.exists():
                    worker=int(marker.read_text());break
                time.sleep(.02)
            self.assertIsNotNone(worker)
            process.send_signal(signal.SIGTERM)
            self.assertEqual(process.wait(timeout=5),143)
            self.assertFalse(self.lock.exists())
            self.assertTrue(foreign.exists())
            self.assertTrue(self.target.with_name(self.target.name+'.part').exists())
            with self.assertRaises(ProcessLookupError):os.kill(worker,0)
        finally:
            if process.poll() is None:
                process.kill();process.wait()
            if worker is not None:
                try:os.kill(worker,signal.SIGKILL)
                except ProcessLookupError:pass


if __name__=='__main__':
    unittest.main()
