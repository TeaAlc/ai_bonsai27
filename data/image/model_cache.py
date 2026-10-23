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


def selected_artifacts(encoder):
    if encoder not in ('native', 'small-cpu'):
        raise ValueError('BONSAI_IMAGE_ENCODER must be native or small-cpu')
    groups = {'native'} if encoder == 'native' else {'native', 'small', 'adapter'}
    return [item for item in manifest() if item['group'] in groups
            and not (encoder == 'small-cpu'
                     and item['path'].startswith('native/text_encoder-hqq-4bit/'))]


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


if __name__ == '__main__':
    # The host downloader consumes the same filenames and pins as the runtime.
    for item in selected_artifacts(sys.argv[1] if len(sys.argv) > 1 else 'native'):
        print(filename(item), item['sha256'], item['url'], sep='\t')
