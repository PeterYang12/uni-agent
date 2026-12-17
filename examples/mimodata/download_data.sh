#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${DATA_DIR:-${SCRIPT_DIR}/data}"

if ! command -v hf >/dev/null 2>&1; then
  echo "hf CLI not found; install with: pip install 'huggingface_hub[cli]'" >&2
  exit 2
fi

mkdir -p "${DATA_DIR}/filtered"

hf download AAANND/MIMO-CYBER-FILTERED \
  harbor_tasks_mimo_cyber_861.parquet \
  --repo-type dataset \
  --local-dir "${DATA_DIR}/filtered"

hf download AAANND/MIMO-SWE-TERMINAL \
  harbor_tasks_mimo_code_clean_2712.parquet \
  --repo-type dataset \
  --local-dir "${DATA_DIR}/filtered"

if [ "${FILTERED_ONLY:-0}" != "1" ]; then
  mkdir -p "${DATA_DIR}/tasks/cyber" "${DATA_DIR}/tasks/code"

  hf download FineEnvs/MiMo-V2.6-RL-harbor-cyber \
    --repo-type dataset \
    --revision ec955722d3c104e2a5b87dc49c75cebc23e8737d \
    --local-dir "${DATA_DIR}/tasks/cyber"

  hf download dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor \
    --repo-type dataset \
    --revision 5c2daf06daf877894547b49ad06203dfa0e0be64 \
    --local-dir "${DATA_DIR}/tasks/code"
fi

echo "Downloaded data under ${DATA_DIR}"
