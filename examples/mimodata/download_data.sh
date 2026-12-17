#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${DATA_DIR:-${SCRIPT_DIR}/data}"

if ! command -v hf >/dev/null 2>&1; then
  echo "hf CLI not found; install with: pip install 'huggingface_hub[cli]'" >&2
  exit 2
fi

mkdir -p "${DATA_DIR}"

# Each dataset repo contains both the filtered parquet and tasks/<task_id>/ directories.
hf download AAANND/MIMO-CYBER-FILTERED \
  --repo-type dataset \
  --local-dir "${DATA_DIR}/cyber"

hf download AAANND/MIMO-SWE-TERMINAL \
  --repo-type dataset \
  --local-dir "${DATA_DIR}/code"

echo "Downloaded data under ${DATA_DIR}"
echo "Next, build runtime parquets with the official preprocessor:"
echo "  python -m uni_agent.tasks.harbor.preprocess --task-root ${DATA_DIR}/cyber --local-save-dir ${DATA_DIR}/runtime"
echo "  python -m uni_agent.tasks.harbor.preprocess --task-root ${DATA_DIR}/code --local-save-dir ${DATA_DIR}/runtime"
