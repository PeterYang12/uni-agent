# ARVO UltraTerminal harness run (mini-swe-agent / claude-code + Qwen4-35B-A3B)

This directory follows the layout of `examples/dsv4_rl/` for running the 548-task
ARVO subset of `harness-hub/UltraTerminal` with Harbor + E2B using two agent harnesses:

- `mini-swe-agent` 2.4.6 (`task_config.yaml`)
- `claude-code` 2.1.148 (`task_config_claude_code.yaml`)

Oracle/nop preflight configs, task IDs, `prepare_data.py`, and results live in
`../oracle/` (see `../oracle/README.md`).

## Data

- Task list: `examples/arvo_ultraterminal/oracle/arvo-task-ids` (548 IDs, e.g. `arvo_10055`).
- Task root on the cluster: `/home/chushi/ut-special/tasks-root/tasks` (601 task directories; filter to the 548 IDs).
- `examples/arvo_ultraterminal/oracle/prepare_data.py` builds Parquet rows where
  `extra_info.tools_kwargs.task` carries `name: harbor`,
  `metadata.{instance_id,dataset,task_path}`, `harbor_env: e2b`, and the
  selected harness (`agent.name`, `agent.timeout_sec`, `agent.kwargs.version`).

Example:

```bash
python examples/arvo_ultraterminal/oracle/prepare_data.py \
  --task-name arvo \
  --task-root /home/chushi/ut-special/tasks-root/tasks \
  --task-ids-file examples/arvo_ultraterminal/oracle/arvo-task-ids \
  --harness '["mini-swe-agent"]' \
  --output /tmp/arvo_mini.parquet

python examples/arvo_ultraterminal/oracle/prepare_data.py \
  --task-name arvo \
  --task-root /home/chushi/ut-special/tasks-root/tasks \
  --task-ids-file examples/arvo_ultraterminal/oracle/arvo-task-ids \
  --harness '["claude-code"]' \
  --output /tmp/arvo_claude.parquet
```

## Model endpoint

The harness rollout uses `Qwen4-35B-A3B` served by vLLM (TP8 on 8x AMD MI355X) with an
OpenAI/Anthropic-compatible endpoint. The endpoint must be reachable from the E2B
sandbox (for example a temporary HTTPS tunnel to the serving node); protect it with an
API key and play it via `MODEL_API_KEY` or `MODEL_API_KEY_FILE`.

```bash
export MODEL_BASE_URL="https://<tunnel-host>/v1"
export MODEL_NAME="openai/Qwen4-35B-A3B"
export MODEL_API_KEY_FILE=/path/to/model-key
```

E2B credentials are read from `~/.config/e2b/api-key` (or `E2B_API_KEY`); `E2B_DOMAIN`
defaults to `e2b.dev`. Never commit key values.

## Oracle / NOP preflight

See `../oracle/README.md` for oracle/nop preflight commands using the official
`parallel_infer_api.py` driver and configs under `../oracle/`.

## Smoke test then batch

Run one task per harness first (concurrency 1), then the 548-task batches with total
E2B concurrency <= 10 (run harnesses sequentially):

```bash
# mini-swe-agent pilot
DATA_PATH=/tmp/arvo_mini.parquet TASK_CONFIG=examples/arvo_ultraterminal/harness/task_config.yaml \
  MODEL_BASE_URL="$MODEL_BASE_URL" MODEL_NAME="$MODEL_NAME" MODEL_API_KEY_FILE="$MODEL_API_KEY_FILE" \
  LIMIT=1 CONCURRENCY=1 RUN_ID=mini-pilot OUTPUT_DIR=/tmp/arvo-424776/mini-pilot \
  bash examples/arvo_ultraterminal/harness/run_infer.sh

# claude-code pilot
DATA_PATH=/tmp/arvo_claude.parquet TASK_CONFIG=examples/arvo_ultraterminal/harness/task_config_claude_code.yaml \
  MODEL_BASE_URL="$MODEL_BASE_URL" MODEL_NAME="$MODEL_NAME" MODEL_API_KEY_FILE="$MODEL_API_KEY_FILE" \
  LIMIT=1 CONCURRENCY=1 RUN_ID=claude-pilot OUTPUT_DIR=/tmp/arvo-424776/claude-pilot \
  bash examples/arvo_ultraterminal/harness/run_infer.sh

# batch (E2B concurrency 10)
DATA_PATH=/tmp/arvo_mini.parquet TASK_CONFIG=examples/arvo_ultraterminal/harness/task_config.yaml \
  MODEL_BASE_URL="$MODEL_BASE_URL" MODEL_NAME="$MODEL_NAME" MODEL_API_KEY_FILE="$MODEL_API_KEY_FILE" \
  CONCURRENCY=10 RUN_ID=mini-batch OUTPUT_DIR=/tmp/arvo-424776/mini-batch \
  bash examples/arvo_ultraterminal/harness/run_infer.sh
```

Results are written under `OUTPUT_DIR`: `results.json` from
`parallel_infer_api.py` and per-task `logs/<log-id>/harbor/result.json` evidence.

## Files

- `task_config.yaml`, `task_config_claude_code.yaml`.
- `run_infer.sh`: `parallel_infer_api.py` launcher (CPU driver, E2B concurrency default 10).
- `setup_env.sh`: CPU-only environment setup (Harbor fork commit pinned by dsv4_rl).
- `summarize_results.py`: result summarizer.
- `../oracle/`: oracle/nop preflight README, configs, `prepare_data.py`, task IDs, and results.
