#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
cd "${REPO_ROOT}"

: "${DATA_PATH:?Set DATA_PATH to the Parquet built by prepare_data.py}"
: "${TASK_CONFIG:?Set TASK_CONFIG (task_config.yaml or task_config_claude_code.yaml)}"
: "${MODEL_BASE_URL:?Set MODEL_BASE_URL to the model endpoint root}"

MODEL_NAME="${MODEL_NAME:-openai/Qwen4-35B-A3B}"
CONCURRENCY="${CONCURRENCY:-10}"
NUM_WORKERS="${NUM_WORKERS:-1}"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
OUTPUT_DIR="${OUTPUT_DIR:-${SCRIPT_DIR}/results/${RUN_ID}}"

if [[ -z "${E2B_API_KEY:-}" && -r "${HOME}/.config/e2b/api-key" ]]; then
  IFS= read -r E2B_API_KEY < "${HOME}/.config/e2b/api-key" || true
  export E2B_API_KEY
fi
: "${E2B_API_KEY:?Set E2B_API_KEY or provide ~/.config/e2b/api-key}"
export E2B_DOMAIN="${E2B_DOMAIN:-e2b.dev}"

if [[ -z "${MODEL_API_KEY:-}" && -n "${MODEL_API_KEY_FILE:-}" && -r "${MODEL_API_KEY_FILE}" ]]; then
  IFS= read -r MODEL_API_KEY < "${MODEL_API_KEY_FILE}" || true
fi

export RAY_ENABLE_UV_RUN_RUNTIME_ENV=0
export RAY_ACCEL_ENV_VAR_OVERRIDE_ON_ZERO=0
export NUM_WORKERS
export RAY_TMPDIR="${RAY_TMPDIR:-$(mktemp -d /tmp/uaray.XXXXXX)}"

mkdir -p "${OUTPUT_DIR}/logs"
echo "Endpoint: ${MODEL_BASE_URL}; model: ${MODEL_NAME}; concurrency: ${CONCURRENCY}; run dir: ${OUTPUT_DIR}"

ARGS=(
  --data-path "${DATA_PATH}"
  --task-config "${TASK_CONFIG}"
  --base-url "${MODEL_BASE_URL}"
  --model "${MODEL_NAME}"
  --concurrency "${CONCURRENCY}"
  --log-dir "${OUTPUT_DIR}/logs"
  --result-path "${OUTPUT_DIR}/results.json"
)
if [[ -n "${MODEL_API_KEY:-}" ]]; then
  ARGS+=(--api-key "${MODEL_API_KEY}")
fi
if [[ -n "${LIMIT:-}" ]]; then
  ARGS+=(--limit "${LIMIT}")
fi
if [[ -n "${N:-}" ]]; then
  ARGS+=(--n "${N}")
fi

python -u examples/inference/parallel_infer_api.py "${ARGS[@]}"
