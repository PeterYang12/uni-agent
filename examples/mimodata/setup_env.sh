#!/usr/bin/env bash
# Create a CPU-only Python 3.12 environment for Harbor + E2B inference.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
VENV="${VENV:-${REPO_ROOT}/.venv-mimodata}"
HARBOR_SPEC="${HARBOR_SPEC:-harbor[e2b] @ git+https://github.com/harbor-framework/harbor.git@dba6b9de4bd014d0a9d430b6eb85f6a4ed883b35}"

for cmd in uv git; do
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "Missing required command: ${cmd}" >&2
    exit 2
  fi
done

if [ ! -x "${VENV}/bin/python" ]; then
  mkdir -p "$(dirname "${VENV}")"
  uv venv --python 3.12 "${VENV}"
fi
# shellcheck disable=SC1091
source "${VENV}/bin/activate"

uv pip install torch --index-url https://download.pytorch.org/whl/cpu
uv pip install -e "${REPO_ROOT}" ray datasets "huggingface_hub[cli]" "${HARBOR_SPEC}"

python - <<'PY'
import importlib.metadata as m
import datasets
import e2b
import harbor
import ray
import uni_agent

for name in ("harbor", "e2b", "ray", "datasets", "uni-agent", "huggingface_hub"):
    print(f"{name}=={m.version(name)}")
print("uni_agent:", uni_agent.__file__)
PY

echo "Environment ready: ${VENV}/bin/python"
echo "Activate with: source ${VENV}/bin/activate"
