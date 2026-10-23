# Documentation and maintenance

[Back to README](../README.md). Run commands from the repository root.

## Documentation website

Open the [documentation website](https://teaalc.github.io/ai_bonsai27/) for the
browser game and the documentation index.
**[DWARF BUSTER](https://teaalc.github.io/ai_bonsai27/game/) is a playable demo built by the
model running in the container.** It is a self-contained HTML5 Canvas survival
game with procedural graphics and synthesized sound.
Documents are rendered as HTML, with links to their Markdown sources.
The site works without external services or JavaScript dependencies; the
reader uses a small local script to select the requested document.

To serve the complete site locally from the repository root:

```bash
python3 -B -m http.server 8888 --bind 127.0.0.1
```

Visit `http://127.0.0.1:8888/docs/`. You can also open `docs/index.html` directly.
When hosting, serve the repository root so the root README, research overview,
and referenced assets remain available. The game requires a desktop keyboard
and mouse. After editing Markdown documents, regenerate the bundled reader:

```bash
node tools/build-docs.mjs
```

The generator uses the included MIT-licensed marked 18.0.11 renderer; no package
installation is needed. Add new document links to `docs/index.html` as needed.
## Maintenance and repository conventions

The Ubuntu base digest, model revisions, backend archives, and source/compiler
inputs are pinned. Apt package versions are recorded at build time; builds are
auditable but not promised to be bit-for-bit reproducible. Refresh pins
intentionally, retain licenses, rebuild, inspect the inventory, and rerun live
checks. Never alter verified upstream bundles to make a check pass. Driver
compatibility notes and upstream references are in [RECHERCHE.md](../RECHERCHE.md).

See [AGENTS.md](../AGENTS.md) for project rules and [completed optimization plan](history/optimization-plan-20261002.md) for
the detailed optimization plan and acceptance checklist. The original
[September 30 audit](history/repository-audit-20260930.md) is archived.
Documentation and script messages are English;
project configuration uses `BONSAI_`. Keep local test evidence in `results/`,
temporary work in `/tmp/bonsai27/`, and downloaded models/binaries out of Git.
Run Python with `python3 -B`; do not create bytecode caches. Completed changes
use English Conventional Commits ending with `(by Codex)`.

Local PTQ1 optimization experiments are archived under `experimental/`. This
ignored directory is excluded from Git and regular image builds.

## Documentation ownership

Keep full environment-variable tables in [configuration](configuration.md).
The README contains only essential startup settings and links to detailed guides.
Place current build/test procedures in their guides, dated observations under
`docs/history/`, and research under `docs/research/` with links from its
[decision index](research/README.md). Runtime startup is explained in
[architecture](architecture.md). Preserve evidence and compatibility links when
relocating historical reports.

## Host startup script structure

`run.sh` keeps its startup sequence in `main`: prepare the caller-relative model
cache, validate settings, select/confirm the image, configure GPU access,
prepare optional mounts and start the container. The `podman run` command lists
each forwarded environment variable explicitly, including an empty or numeric
fallback. There is no prefix-based discovery or argument-array assembly. Three
optional Podman mount/port options use quoted conditional expansions; empty
values omit the individual option. Additional server arguments are
forwarded unchanged after the image reference. `tests/test-run-image.sh` checks
selection/pull failures, service modes, bind addresses, argument boundaries,
caller-relative paths and propagation of container-engine failures.
