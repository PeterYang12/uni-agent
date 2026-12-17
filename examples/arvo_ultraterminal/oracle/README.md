# Oracle / NOP preflight (official driver)

Oracle and nop preflights use the repository's official
`examples/inference/parallel_infer_api.py` driver with
`examples/arvo_ultraterminal/oracle/task_config_oracle.yaml` or
`examples/arvo_ultraterminal/oracle/task_config_nop.yaml`.

Neither oracle nor nop calls an LLM: the Task Config sets `agent.name: oracle` /
`nop` and `add_model_host_to_allowlist: false`, so no vLLM server or cloudflared
tunnel is needed. Only outbound E2B API access from the job node is required.
`--base-url http://unused.invalid/v1` is a placeholder required by the driver's
config validation.

## 1. Build the Harbor index Parquet

Omit `--harness` to create plain Harbor rows for oracle/nop preflight:

```bash
python examples/arvo_ultraterminal/oracle/prepare_data.py \
  --task-name arvo \
  --task-root /path/to/UltraTerminal/tasks \
  --task-ids-file examples/arvo_ultraterminal/oracle/arvo-task-ids \
  --output /tmp/harbor_tasks.parquet

# MiMo-V2.6-RL cyber dataset (1,000 tasks)
python examples/arvo_ultraterminal/oracle/prepare_data.py \
  --task-name mimo_cyber \
  --task-root /path/to/out-cyber/tasks \
  --output /tmp/harbor_tasks_mimo_cyber.parquet
```

## 2. Run oracle preflight

```bash
export E2B_API_KEY="$(cat ~/.config/e2b/api-key)"
export E2B_DOMAIN=e2b.dev
unset RAY_ADDRESS
export NUM_WORKERS=1 RAY_USAGE_STATS_ENABLED=0

python examples/inference/parallel_infer_api.py \
  --data-path /tmp/harbor_tasks.parquet \
  --task-config examples/arvo_ultraterminal/oracle/task_config_oracle.yaml \
  --base-url http://unused.invalid/v1 \
  --concurrency 10 \
  --log-dir /tmp/oracle/logs \
  --result-path /tmp/oracle/results.json
```

Smoke test with one task by adding `--limit 1 --concurrency 1`.

## 3. Run nop preflight

Use the same command with `task_config_nop.yaml` and a separate output path:

```bash
python examples/inference/parallel_infer_api.py \
  --data-path /tmp/harbor_tasks.parquet \
  --task-config examples/arvo_ultraterminal/oracle/task_config_nop.yaml \
  --base-url http://unused.invalid/v1 \
  --concurrency 10 \
  --log-dir /tmp/nop/logs \
  --result-path /tmp/nop/results.json
```

## Notes

- Without `--limit`, the driver runs every row in `--data-path`; `--concurrency`
  bounds the global number of in-flight E2B tasks (default 1 rollout per row).
- `NUM_WORKERS=1` keeps all concurrency in a single Ray actor; it does not change
  the E2B concurrency limit.
- Per-task logs are written under `--log-dir/<log-id>/task.log` and the final
  aggregate is written to `--result-path` when the run finishes.
- Oracle and nop should use separate output directories; if both run at once,
  keep their combined `--concurrency` at or below the E2B concurrency limit.

## Files

- `task_config_oracle.yaml`, `task_config_nop.yaml`.
- `prepare_data.py`: Parquet builder for Harbor index rows (also used by `../harness/`).
- `arvo-task-ids`: 548-task ARVO subset ID list.
- `results/`: oracle/nop preflight report from the 2026-12-13 job 418182 run
  (`summary.json`, `quality-report.tsv`, `attempts.tsv`,
  `dataset-manifest.tsv`, `oracle-passed-task-ids.txt`,
  `oracle-nop-passed-task-ids.txt`).
