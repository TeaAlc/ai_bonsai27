# Persistent model cache

[Back to README](../README.md). Run commands from the repository root.

## Model cache

`BONSAI_MODEL_DIR` is a writable persistent host directory, defaulting to the
caller's `./models` directory and mounted at `/models`. Relative paths resolve
against the invoking directory. Reuse the same directory for downloads and runs:

```bash
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./download_models.sh
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./download_models.sh --verify
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./download_models.sh --repair
```

The shared host/container downloader uses these pinned files:

- `Ternary-Bonsai-2-27B-PTQ1_0-mtp-lean.gguf`
- `Ternary-Bonsai-2-27B-mmproj-BF16.gguf`

Existing nonempty readable files are reused without automatic checksum checks.
`--verify` explicitly checks pinned cache contents; `--repair` replaces damaged
pinned files after a verified download. Custom paths are not checked against
those pins automatically.

Downloads resume `.part` files and rename them after checksum verification.
Atomic `.lock.d` directory locks support shared filesystems without `flock`.
Each attempt has a 30-second connection timeout, a stalled-transfer limit, and
the configurable HTTP timeout. Handled stop signals cancel the download worker
and release its owned lock. After a forced shutdown, remove a stale lock and
its temporary status file only after all downloads sharing the cache have
stopped. Keep `.part` files for resumption. Old `.lock` files are unused; stop
old flock-based containers before sharing their cache with this downloader.
## Moving to another computer

Transfer the image and both GGUF files for offline startup, or pull/build and
allow pinned downloads on the target:

```bash
podman save -o bonsai2-27b.tar localhost/bonsai2-27b:latest
# On the target system:
podman load -i bonsai2-27b.tar
BONSAI_MODEL_DIR=/path/to/models ./run.sh
```

The target needs a supported GPU and working NVIDIA access. Host driver setup
is separate from the image. For direct-engine volumes and remote engines, see
[Desktop and direct-engine setup](desktop.md).

## Image-model artifacts

When image generation is enabled, missing image weights, tokenizer files,
configuration and licenses are downloaded automatically into the same cache
using unique flat filenames. Image-only mode does not download LLM weights.
See [image model storage](image-generation.md#models-and-generated-files) for
verification, legacy cache reuse and output-directory separation.
