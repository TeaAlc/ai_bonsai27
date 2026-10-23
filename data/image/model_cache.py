"""Flat persistent artifacts and a temporary upstream-compatible symlink view."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path
import tempfile


def filename(item):
    return 'Bonsai-Image-4B-' + item['path'].replace('/', '--')


def manifest():
    return json.loads(Path(__file__).with_name('models.json').read_text())


def model_view(cache):
    # Keep upstream model code unchanged. Symlinks do not duplicate weights or
    # put model files inside the image's ephemeral container filesystem.
    parent = Path('/tmp/bonsai27')
    parent.mkdir(parents=True, exist_ok=True)
    view = tempfile.TemporaryDirectory(prefix='image-models.', dir=parent)
    for item in manifest():
        source = cache / filename(item)
        if source.is_file():
            target = Path(view.name) / item['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(source.resolve())
    return view
