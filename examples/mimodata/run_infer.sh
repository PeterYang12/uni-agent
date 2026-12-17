#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}"

: "${DATA_PATH:?Set DATA_PATH to the runtime parquet produced by python -m uni_agent.tasks.harbor.preprocess}"
: "${TASK_CONFIG:?Set TASK_CONFIG to examples/mimodata/task_config_*.yaml}"

MODEL_BASE_URL="${MODEL_BASE_URL:-http://unused.invalid/v1}"
MODEL_NAME="${MODEL_NAME:-}"
CONCURRENCY="${CONCURRENCY:-10}"
NUM_WORKERS="${NUM_WORKERS:-1}"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
OUTPUT_DIR="${OUTPUT_DIR:-${SCRIPT_DIR}/results/${RUN_ID}}"
PYTHON_BIN="${PYTHON:-python}"

if [ -z "${E2B_API_KEY:-}" ] && [ -r "${HOME}/.config/e2b/api-key" ]; then
  IFS= read -r E2B_API_KEY < "${HOME}/.config/e2b/api-key" || true
  export E2B_API_KEY
fi
: "${E2B_API_KEY:?Set E2B_API_KEY or provide ~/.config/e2b/api-key}"
export E2B_DOMAIN="${E2B_DOMAIN:-e2b.dev}"

if [ -z "${API_KEY:-}" ] && [ -n "${MODEL_API_KEY:-}" ]; then
  export API_KEY="${MODEL_API_KEY}"
elif [ -z "${API_KEY:-}" ] && [ -n "${MODEL_API_KEY_FILE:-}" ] && [ -r "${MODEL_API_KEY_FILE}" ]; then
  IFS= read -r API_KEY < "${MODEL_API_KEY_FILE}" || true
  export API_KEY
fi

unset RAY_ADDRESS || true
export RAY_ENABLE_UV_RUN_RUNTIME_ENV=0
export RAY_ACCEL_ENV_VAR_OVERRIDE_ON_ZERO=0
export NUM_WORKERS
export RAY_USAGE_STATS_ENABLED=0
export RAY_TMPDIR="${RAY_TMPDIR:-$(mktemp -d /tmp/uni-agent-ray.XXXXXX)}"

mkdir -p "${OUTPUT_DIR}/logs"
echo "data: ${DATA_PATH}; task config: ${TASK_CONFIG}; model: ${MODEL_NAME:-<nop>}; concurrency: ${CONCURRENCY}; output: ${OUTPUT_DIR}"

ARGS=(
  --data-path "${DATA_PATH}"
  --task-config "${TASK_CONFIG}"
  --base-url "${MODEL_BASE_URL}"
  --concurrency "${CONCURRENCY}"
  --log-dir "${OUTPUT_DIR}/logs"
  --result-path "${OUTPUT_DIR}/results.json"
)
if [ -n "${MODEL_NAME}" ]; then
  ARGS+=(--model "${MODEL_NAME}")
fi
if [ -n "${LIMIT:-}" ]; then
  ARGS+=(--limit "${LIMIT}")
fi
if [ -n "${N:-}" ]; then
  ARGS+=(--n "${N}")
fi

"${PYTHON_BIN}" -u examples/inference/parallel_infer_api.py "${ARGS[@]}"
