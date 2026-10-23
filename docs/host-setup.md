# GPU requirements and host setup

[Back to README](../README.md). Run commands from the repository root.

## GPU requirements and host setup

Use x86-64 Linux or WSL2, Bash, rootless Podman, Git, `curl`, `tar`, and
`sha256sum`. Python 3.11 or newer is needed for build and evidence tooling, request scripts,
and tests. Local build tooling uses `flock`; model-cache locks do not.

| GPU family | Compute capability | Image backend |
| --- | --- | --- |
| Ampere, e.g. RTX 30 series | 8.6 | Pinned Ampere/Ada bundle |
| Ada, e.g. RTX 40 series | 8.9 | Pinned Ampere/Ada bundle; optional optimized Ada build |
| Blackwell, e.g. RTX 50 series | 12.0 | Native SM120 Prism build when included; pinned Blackwell bundle otherwise |

Other compute capabilities are rejected before model downloads. These support
limits do not include every GPU marketed under those architecture names.
All three supported capabilities remain available in an image containing both
specialized backends: Ada source is selected only on 8.9, Blackwell source
only on 12.0, and Ampere 8.6 keeps its published bundle.

Enough VRAM is required for the entire LLM and context state: memory pressure
fails startup rather than automatically offloading to CPU. A 32,000-token allocation and medium-reasoning benchmark passed on a 12 GB
RTX 5070 Ti Laptop GPU, with 9,516 MiB peak total GPU memory. Earlier 16k
setups were tested on that GPU and a 16 GB RTX 4070 Ti SUPER.
Larger context windows need additional memory; support limits do not guarantee
that a requested window fits your GPU.

- **Native Linux:** working NVIDIA host drivers and NVIDIA Container Toolkit/CDI.
  Podman uses `--device nvidia.com/gpu=all`.
- **WSL2:** working NVIDIA Windows drivers, `/dev/dxg`, and `/usr/lib/wsl`.
  `run.sh` mounts the driver directory read-only. Do not install a separate
  Linux NVIDIA driver for this WSL2 route.
- **Desktop engines:** GPU access must exist in the selected engine/VM.
  Stock Podman Desktop Hyper-V does not provide the documented NVIDIA GPU
  route. An independently GPU-provisioned Linux guest is conditional and
  untested. See [Desktop and direct-engine setup](desktop.md).

### Native Linux setup and diagnostics

Use one installer for NVIDIA drivers, Podman, and Toolkit/CDI on Linux Mint,
Ubuntu, or Debian. Run it as your normal user; package/configuration changes
prompt through `sudo`, and APT retains its confirmation prompts:

```bash
./install_nvidia.sh
./install_nvidia.sh --check --verify-container
./run.sh
```

The default mode keeps a working NVIDIA driver and existing Podman. If the
host driver is missing or broken, Mint/Ubuntu use the distribution-recommended
package; Debian uses `nvidia-driver` and requires administrator-enabled
contrib/non-free/non-free-firmware sources. A driver install exits with status
3: reboot, complete Secure Boot/MOK enrollment if requested, and rerun. The
script never reboots automatically. WSL and other distributions are rejected.

For rootless Podman, the installer uses NVIDIA's signed production APT
repository and `nvidia-container-toolkit-base` (CDI CLI/hooks). No host CUDA
SDK/development toolkit is needed: the image provides CUDA runtime libraries,
while the host supplies the driver. See [NVIDIA's toolkit requirements](https://github.com/NVIDIA/nvidia-container-toolkit)
and [CDI support](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html).
Docker daemon configuration is outside this Podman installer.

```bash
./install_nvidia.sh --check                  # diagnostics; no host changes
./install_nvidia.sh --repair-cdi             # refresh CDI, no package downloads
./install_nvidia.sh --check --image localhost/bonsai2-27b:latest
./install_nvidia.sh --check --log /tmp/nvidia-diagnostics.log
```

Logs are private files under `results/nvidia-setup/`, or the selected new
`--log` path. They capture OS/kernel, NVIDIA PCI devices, Secure Boot/module
status, GPU/driver/VRAM/capability, installed packages, actual Podman/rootless
runtime, Toolkit version, CDI paths/permissions/checksums, refresh-service
status/recent journal, image identity, and CUDA verification errors. Commands
and credentials are not dumped. `--check` writes its log and may run temporary
probe containers, but does not modify host packages or configuration.

With a cached project image, checks run its actual CUDA probe and dependency
validator through CDI, without networking, model mounts, or inference. No image
is pulled implicitly. Without that image, ordinary checks explicitly report
container CUDA as unverified; `--verify-container` requires verification and
fails if the image is missing. Root execution tests root's Podman store rather
than the normal user's rootless setup, so prefer running as your normal user.

CDI regeneration backs up an existing spec and avoids conflicting copies in
`/etc/cdi` and `/var/run/cdi`. For Podman 4, the supported
`no-additional-gids-for-device-nodes` compatibility flag is persisted for the
CDI refresh service. It omits supplementary device groups: if your host relies
on those permissions, upgrade Podman. Existing conflicting refresh flags or
duplicate CDI specs stop setup for manual review. All setup logic lives in
`install_nvidia.sh`; the previous installer scripts have been removed.
