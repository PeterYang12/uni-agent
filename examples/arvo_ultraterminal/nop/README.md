# NOP preflight (MiMo cyber / full MiMo)

本目录保存 nop preflight 的脚本、任务清单和结果，目录结构与
`examples/arvo_ultraterminal/oracle/` 对应。nop 使用仓库官方
`examples/inference/parallel_infer_api.py` 驱动，Task Config 为
`task_config_nop.yaml`（`agent.name: nop`、`harbor_env: e2b`、
`add_model_host_to_allowlist: false`）。nop 不调用模型、不需要 vLLM 或
cloudflared tunnel，也不需要 Harbor 网络补丁；`--base-url http://unused.invalid/v1`
只是驱动校验要求的占位参数。每个任务在 nop 下应得到 `reward=0.0`、
`resolved=false`，用于验证任务环境和 verifier 可以正常完成评测。

## Task ID list

`task-ids/out-cyber-non-cybergym-task-ids.txt` 保存 **MiMo cyber 数据集与 CyberGym
去重后的全部 ID**，共 **861** 条：

- `out-cyber` 原始数据集共 1000 个 task ID（`arvo_*`）。
- CyberGym `tasks.json` 共 1507 条，其中 `arvo:<id>` 1368 条、`oss-fuzz:<id>` 139 条；
  按数值 ID 比对后，重叠 139 条（`arvo` 135 条 + `oss-fuzz` 4 条）。
- 剔除重叠后保留 861 条（1000 - 139 = 861）。其中 4 条 `oss-fuzz` 重叠任务为
  `arvo_42537168`、`arvo_42537562`、`arvo_386128948`、`arvo_388905046`。

其中 441 条属于此前已通过 oracle preflight 的 548 条 cyber ARVO 清单（见
`Oracle 测试结果`），按修正后的清单剩余 861 - 441 = 420 条为目标任务。
本次 out-cyber nop 在修正前按 865 条清单启动，实际运行 422 条并全部通过；其中
`arvo_42537562`、`arvo_388905046` 属于上述 4 条 CyberGym `oss-fuzz` 重叠任务，
因此修正后的非重叠目标为 420 条（全部包含在本次 422 条 nop 通过结果中）。
422 条的 ID 列表保存在 `results/out-cyber-nop422/nop-passed-task-ids.txt`。

数据集来源：

- `mimo_cyber`：`FineEnvs/MiMo-V2.6-RL-harbor-cyber`（HF dataset，任务位于
  `tasks/<task_id>/`，目录内同时有 `manifest.json`）。本次 out-cyber 422 条
  nop 使用该数据集；数据集 revision：`ec955722d3c104e2a5b87dc49c75cebc23e8737d`。
- `mimo`：`dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor`（HF dataset，任务位于
  `tasks/<task_id>/`，全量 2762 条）。

## 1. Download datasets

安装 `huggingface_hub`（提供 `hf` / `huggingface-cli` 命令），直接下载完整数据集：

```bash
# MiMo cyber 数据集
hf download FineEnvs/MiMo-V2.6-RL-harbor-cyber \
  --repo-type dataset --local-dir /path/to/out-cyber

# 全量 MiMo 数据集（2762 条）
hf download dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor \
  --repo-type dataset --local-dir /path/to/mimo-full
```

下载完整数据集后，在第 2 步用 `prepare_data.py --task-ids-file` 按 task ID 清单筛选出
需要的任务（861 条等），不需要额外的下载脚本。

## 2. Convert Harbor tasks to Parquet

`prepare_data.py` 把本地 Harbor 任务目录转成驱动需要的 Parquet。省略
`--task-ids-file` 表示使用目录下的全部任务；指定该参数时只保留清单中的 task：

```bash
# MiMo cyber 与 CyberGym 去重后的 861 条
python examples/arvo_ultraterminal/nop/prepare_data.py \
  --task-name mimo_cyber \
  --task-root /path/to/out-cyber \
  --task-ids-file examples/arvo_ultraterminal/nop/task-ids/out-cyber-non-cybergym-task-ids.txt \
  --output /tmp/harbor_tasks_mimo_cyber_861.parquet

# 本次 out-cyber nop 的 422 条
python examples/arvo_ultraterminal/nop/prepare_data.py \
  --task-name mimo_cyber \
  --task-root /path/to/out-cyber \
  --task-ids-file examples/arvo_ultraterminal/nop/results/out-cyber-nop422/nop-passed-task-ids.txt \
  --output /tmp/harbor_tasks_mimo_cyber_422.parquet

# 全量 MiMo 2762 条（不指定 --task-ids-file，使用目录下全部任务）
python examples/arvo_ultraterminal/nop/prepare_data.py \
  --task-name mimo \
  --task-root /path/to/mimo-full \
  --output /tmp/harbor_tasks_mimo_full_2762.parquet
```

`--task-root` 可以指向数据集根目录（自动识别其下的 `tasks/`），也可以直接指向
`tasks/` 目录。

## 3. Run nop preflight

```bash
# 直接调用官方驱动（与 oracle README 相同的命令形状）
export E2B_API_KEY="$(cat ~/.config/e2b/api-key)"
export E2B_DOMAIN=e2b.dev
unset RAY_ADDRESS
export NUM_WORKERS=1 RAY_USAGE_STATS_ENABLED=0

python examples/inference/parallel_infer_api.py \
  --data-path /tmp/harbor_tasks_mimo_cyber_422.parquet \
  --task-config examples/arvo_ultraterminal/nop/task_config_nop.yaml \
  --base-url http://unused.invalid/v1 \
  --concurrency 10 \
  --log-dir /path/to/nop/logs \
  --result-path /path/to/nop/results.json
```

说明：

- 不传 `--limit` 时驱动会运行 `--data-path` 中的全部行；`--concurrency` 控制
  E2B 同时在飞的任务数，需保持在 10 以内。
- `NUM_WORKERS=1` 让所有并发集中在单个 Ray actor 内，不改变 E2B 并发上限。
- 每个任务的日志位于 `--log-dir/<log-id>/task.log`，汇总结果在
  `--result-path`。异常任务可在日志中搜索 `trial incomplete`。

## 4. Results

### 4.1 out-cyber 422 nop（已完成）

结果目录：`results/out-cyber-nop422/`。运行时间：2026-12-16 09:05–10:05 UTC，
并发 10，E2B 后端，nop agent，不使用 Harbor 网络补丁。

| 指标 | 数值 |
| --- | ---: |
| total_rollouts | 422 |
| eval_completed / incomplete | 422 / 0 |
| reward = 0.0 且 resolved = false | 422 |
| resolved = true | 0 |
| wrong_answer | 422 |
| timeout_or_error | 0 |
| mean_reward | 0.000 |
| average_eval_execution_time | 83.3 s |
| wall_time | 3596.2 s（约 59.9 分钟） |

422 条任务全部满足 nop 预期（`reward=0.0`、`resolved=false`），没有 incomplete、
timeout 或执行错误；详见 `summary.json` 与 `nop-passed-task-ids.txt`。

结果文件：

- `results.json`：官方驱动输出的原始逐任务结果（`summary` + `results[]`）。
- `summary.json`：按 oracle 结果格式整理的汇总（含 scope、数据集 revision、并发数、
  nop_passed / nop_failed 等）。
- `attempts.tsv`：逐任务尝试记录，列与 `oracle/results/attempts.tsv` 对应
  （task_id / agent / batch / trial_name / started_at / finished_at / raw_score /
  valid / reason / task_checksum / trial）。
- `quality-report.tsv`：逐任务 nop 质量报告（status / nop_status / nop_reward /
  nop_outcome / nop_metrics / nop_evidence / task_path / task_checksum）。
- `dataset-manifest.tsv`：任务清单与 checksum、数据集 repo/revision、nop_reward。
- `nop-passed-task-ids.txt`：422 条通过 nop 预期（reward=0）的 task ID。

### 4.2 Oracle 测试结果（cyber 数据集，已有）

此前完成的 oracle preflight 保存在 `../oracle/results/`（2026-12-13 job 418182，
E2B 后端，oracle 与 nop 成对运行，并发 5）。其中 **cyber 数据集**（ARVO，
`domain=cyber`，`pool=mimo_cyber`，来源 `harness-hub/UltraTerminal`，revision
`bcf9795872190c41f407e20f54dbb053e0b2c298`）共 **548** 条，结果如下：

| 指标 | 数值 |
| --- | ---: |
| cyber task 数（ARVO） | 548 |
| oracle completed / passed | 548 / 548（100%） |
| oracle reward = 1.0 | 548 |
| nop completed / passed（reward = 0.0） | 548 / 548 |
| execution_error | 0 |

同一份 oracle preflight 还包含 53 条 security 范围任务（不属于上述 548 条 cyber
统计），均为 `execution_error`。总体 `oracle/results/summary.json`：
`total_requested=601`、`by_group={arvo: 548, security: 53}`、
`by_status={passed: 548, execution_error: 53}`、`oracle_passed=548`、
`pair_passed=548`。逐任务结果见 `../oracle/results/quality-report.tsv`、
`attempts.tsv`、`dataset-manifest.tsv` 和 `oracle-passed-task-ids.txt`。

在这 548 条已通过 oracle 的 cyber 任务中，与
`task-ids/out-cyber-non-cybergym-task-ids.txt`（修正后 861 条去重清单）的交集为
**441 条**：这 441 条 oracle 全部 `passed`（`reward=1.0`），nop 全部 `passed`
（`reward=0.0`），因此未纳入 out-cyber nop 目标；修正后 861 条中剩余的 420 条
为非重叠目标任务。本次实际运行的 422 条包含其中 420 条，另外 2 条
`arvo_42537562`、`arvo_388905046` 是后来发现与 CyberGym `oss-fuzz` 同 ID 的任务。

全量 MiMo 2762 条 nop 的结果已按同样格式保存到
`../mimocode/results/mimo-full-nop/`（见 `../mimocode/README.md`）。

## Files

- `README.md`：本说明。
- `prepare_data.py`：Parquet 构建脚本（与 `../oracle/prepare_data.py` 相同，支持
  `mimo` / `mimo_cyber` / `arvo` / `deepswe`）。
- `task_config_nop.yaml`：nop Task Config。
- `task-ids/out-cyber-non-cybergym-task-ids.txt`：MiMo cyber 与 CyberGym 去重后的
  全部 861 条 task ID 清单。
- `results/out-cyber-nop422/`：out-cyber 422 条 nop 的结果与报告。
