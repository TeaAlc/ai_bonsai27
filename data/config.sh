#!/usr/bin/env bash
# Runtime defaults shared by host scripts and the container. Empty values use
# the same fallback as unset values; validation happens before arithmetic.
BONSAI_DEFAULT_CTX_SIZE=32000
BONSAI_DEFAULT_REASONING_EFFORT=medium
BONSAI_DEFAULT_DOWNLOAD_WAIT_SECONDS=600
BONSAI_DEFAULT_DOWNLOAD_TIMEOUT=3600
BONSAI_DEFAULT_LLM_MODEL=bonsai2-27b
