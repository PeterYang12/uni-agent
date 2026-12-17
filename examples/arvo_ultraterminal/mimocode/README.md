# MiMo full dataset NOP preflight (mimocode)

本目录按 `examples/arvo_ultraterminal/nop/` 相同格式，保存全量 MiMo 数据集
（2762 条）的 nop preflight 脚本与结果。nop 使用仓库官方
`examples/inference/parallel_infer_api.py` 驱动，Task Config 为
`task_config_nop.yaml`（`agent.name: nop`、`harbor_env: e2b`、
`add_model_host_to_allowlist: false`）。nop 不调用模型、不需要 vLLM 或
cloudflared tunnel，也不需要 Harbor 网络补丁；`--base-url http://unused.invalid/v1`
只是驱动校验要求的占位参数。每个任务在 nop 下预期得到 `reward=0.0`、
`resolved=false` 且评测正常完成，用于验证任务环境和 verifier。

## Dataset

- Hugging Face 数据集：`dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor`
  （全量 2762 条，任务位于 `tasks/<task_id>/`）。
- 数据集 revision：`5c2daf06daf877894547b49ad06203dfa0e0be64`。
- 数据集 manifest 记录的上游来源：`XiaomiMiMo/MiMo-V2.6-RL-oss`，
  revision `639865fd3374018d6cb29b9fb82dd531406fcf5f`。
- 任务前缀：`format-code-task-*` 2698 条，`candidate-*` 64 条。

## Clean task ID list

最终用于构建数据集的干净 task ID 清单保存在
`task-ids/mimocode-clean-task-ids.txt`，共 **2712 条**，每行一个任务目录名（对应 HF
数据集中的 `tasks/<task_id>/`）：

- 从全量 2762 条中剔除 3 条 nop 非预期 `resolved=true`（`reward=1.0`）任务和 47 条
  重跑后仍 incomplete 的任务，共剔除 50 条，保留 **2712 条**。
- 2712 条包含首轮满足 nop 预期的 2710 条，以及重跑恢复的 2 条
  （`format-code-task-000417`、`format-code-task-000444`）。
- 全量 2762 条 task ID 可从 `results/mimo-full-nop/dataset-manifest.tsv`、
  `attempts.tsv` 查看。

## 1. Download dataset

```bash
hf download dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor \
  --repo-type dataset --local-dir /path/to/mimo-full
```

下载完整数据集（2762 条）后，在第 2 步用 `prepare_data.py --task-ids-file` 按
`task-ids/mimocode-clean-task-ids.txt` 筛选出 2712 条干净任务。

## 2. Build Parquet dataset by task ID list

```bash
# 用干净 task ID 清单（2712 条）从下载好的完整数据集中构建 Parquet
python examples/arvo_ultraterminal/mimocode/prepare_data.py \
  --task-name mimo \
  --task-root /path/to/mimo-full \
  --task-ids-file examples/arvo_ultraterminal/mimocode/task-ids/mimocode-clean-task-ids.txt \
  --output /tmp/harbor_tasks_mimo_code_clean_2712.parquet
```

构建全量 2762 条时省略 `--task-ids-file`：

```bash
python examples/arvo_ultraterminal/mimocode/prepare_data.py \
  --task-name mimo \
  --task-root /path/to/mimo-full \
  --output /tmp/harbor_tasks_mimo_full_2762.parquet
```

`--task-root` 可以指向数据集根目录（自动识别其下的 `tasks/`），也可以直接指向
`tasks/` 目录。生成的 Parquet 顶层列包括 `task_id`、`data_source`、`prompt` 和
`extra_info`。

## 3. Run nop preflight

```bash
# 直接调用官方驱动（与 oracle README 相同的命令形状）
export E2B_API_KEY="$(cat ~/.config/e2b/api-key)"
export E2B_DOMAIN=e2b.dev
unset RAY_ADDRESS
export NUM_WORKERS=1 RAY_USAGE_STATS_ENABLED=0

python examples/inference/parallel_infer_api.py \
  --data-path /tmp/harbor_tasks_mimo_full_2762.parquet \
  --task-config examples/arvo_ultraterminal/mimocode/task_config_nop.yaml \
  --base-url http://unused.invalid/v1 \
  --concurrency 10 \
  --log-dir /path/to/nop/logs \
  --result-path /path/to/nop/results.json
```

说明：

- 不传 `--limit` 时驱动会运行 `--data-path` 中的全部行；`--concurrency` 控制
  E2B 同时在飞的任务数，需保持在 10 以内。
- 每个任务的日志位于 `--log-dir/<log-id>/task.log`，汇总结果在
  `--result-path`。异常任务可在日志中搜索 `trial incomplete`。

## 4. Results（mimo-full-nop）

结果目录：`results/mimo-full-nop/`。运行时间：2026-12-16 10:34:44–20:15:56 UTC，
并发 10，E2B 后端，nop agent，不使用 Harbor 网络补丁。

| 指标 | 数值 |
| --- | ---: |
| total_rollouts | 2762 |
| eval_completed | 2713 |
| incomplete / timeout_or_error | 49 |
| reward = 0.0 且 resolved = false | 2759（含 2710 条正常完成 + 49 条 incomplete） |
| resolved = true（reward = 1.0，nop 非预期） | 3 |
| wrong_answer | 2710 |
| mean_reward | 0.001086 |
| pass_rate | 0.001086（0.109%） |
| average_eval_execution_time | 125.98 s |
| wall_time | 34872.4 s（约 9 小时 41 分钟） |

nop 预期结果（`eval_completed=true`、`reward=0.0`、`resolved=false`）共
**2710 / 2762（98.12%）**。非预期情况分两类：

1. **resolved=true（3 条，reward=1.0）**：nop 空操作下仍通过验证，建议复查这些任务的
   verifier 或初始环境：
   - `format-code-task-001225`
   - `format-code-task-001597`
   - `format-code-task-002504`
2. **incomplete / timeout_or_error（49 条）**：`eval_completed=false`，按异常类型统计为
   `BuildException` 46 条、`ConnectError` 2 条、`SandboxException` 1 条。多数
   `BuildException` 来自 E2B sandbox provisioning 阶段（Ubuntu apt sources 异常、
   软件包无法安装或 E2B 内部错误），另有连接重置/超时等临时错误。完整异常信息保存在
   `results.json` 的 `eval_report.exception` 中。

结果文件：

- `results.json`：官方驱动输出的原始逐任务结果（`summary` + `results[]`）。
- `summary.json`：按 oracle/nop 结果格式整理的汇总（含数据集 repo/revision、运行起止
  时间、并发数、nop_passed / nop_failed / nop_unexpected_resolved / nop_incomplete 等）。
- `attempts.tsv`：逐任务尝试记录，列与 `oracle/results/attempts.tsv`、
  `nop/results/out-cyber-nop422/attempts.tsv` 对应。
- `quality-report.tsv`：逐任务质量报告（status 为 `passed` / `unexpected_resolved` /
  `execution_error`，含 nop_status、nop_reward、nop_outcome、nop_detail 等）。
- `dataset-manifest.tsv`：2762 条任务清单与 checksum、数据集 repo/revision、nop_reward。
- `nop-passed-task-ids.txt`：2710 条满足 nop 预期（eval_completed 且 reward=0）的 task ID。
- `nop-failed-task-ids.txt`：52 条未满足 nop 预期的 task ID（3 条 unexpected resolved +
  49 条 incomplete）。
- `nop-unexpected-resolved-task-ids.txt`：3 条 resolved=true 的 task ID。
- `nop-incomplete-task-ids.txt`：49 条 incomplete / timeout_or_error 的 task ID。

### 4.1 异常任务重跑（mimo-full-nop-rerun）

针对上述 52 条非预期任务（3 条 resolved=true + 49 条 incomplete），于
2026-12-17 01:00:20–01:01:33 UTC 以并发 10 重跑 nop（同一 `task_config_nop.yaml`，
不使用 Harbor 网络补丁），结果保存在 `results/mimo-full-nop-rerun/`：

| 指标 | 数值 |
| --- | ---: |
| 重跑任务数 | 52 |
| 正常完成且 reward = 0.0（恢复） | 2 |
| 仍 resolved = true（reward = 1.0） | 3 |
| incomplete / timeout_or_error | 47 |
| mean_reward | 0.057692 |
| average_eval_execution_time | 8.30 s |
| wall_time | 74.5 s |

- 原 49 条 incomplete 中，2 条 ConnectError 任务
  （`format-code-task-000417`、`format-code-task-000444`）重跑后正常完成并得到
  `reward=0.0`。
- 其余 47 条在启动阶段立即返回
  `SandboxException: 404: tag 'default' does not exist for template ...`，仍为
  incomplete；对其中 `format-code-task-000137` 单独使用 `--force-build` 重建模板
  测试，仍返回原 `BuildException`（apt PPA label 变更导致 provisioning 失败），
  说明这部分任务需要 E2B 镜像/环境侧修复后再重试。
- 3 条 resolved=true（`format-code-task-001225`、`format-code-task-001597`、
  `format-code-task-002504`）重跑后仍为 `reward=1.0`，继续保持非预期通过。
- 合并两次结果：2712 / 2762（98.19%）满足 nop 预期，3 条 unexpected resolved，
  47 条仍 incomplete。

重跑结果文件位于 `results/mimo-full-nop-rerun/`：`results.json`、`summary.json`、
`attempts.tsv`、`quality-report.tsv`、`dataset-manifest.tsv`、
`nop-passed-task-ids.txt`（2）、`nop-failed-task-ids.txt`（50）、
`nop-unexpected-resolved-task-ids.txt`（3）、`nop-incomplete-task-ids.txt`（47）、
`nop-recovered-task-ids.txt`（2）。

### 4.2 剩余 47 条强制重建重跑（mimo-full-nop-rerun47）

对 4.1 中仍为 incomplete 的 47 条任务，于 2026-12-17 01:13:58–01:29:56 UTC
以并发 10 再次重跑。为绕过模板缺少 `default` tag 的 404 问题，本次在节点侧临时给
`uni_agent/tasks/harbor/task.py` 的 Harbor CLI 调用加上 `--force-build` 重建 E2B
模板，跑完后已恢复原文件（验证无 `--force-build` 残留）。结果保存在
`results/mimo-full-nop-rerun47/`：

| 指标 | 数值 |
| --- | ---: |
| 重跑任务数 | 47 |
| 正常完成且 reward = 0.0 | 0 |
| resolved = true | 0 |
| incomplete / timeout_or_error | 47 |
| mean_reward | 0 |
| average_eval_execution_time | 157.65 s |
| wall_time | 958.8 s（约 16 分钟） |

全部 47 条仍为 incomplete：`BuildException` 46 条、`ReadTimeout` 1 条。按错误内容
分类：

- `apt_package_missing`：14 条（`Unable to locate package` / `no installation candidate`）
- `sandbox_internal_error`：14 条（E2B `An internal error occurred`）
- `apt_sources_error`：8 条（镜像内 `ubuntu.sources` 格式异常）
- `dpkg_interrupted`：2 条（`dpkg was interrupted, you must manually run 'dpkg --configure -a'`）
- `apt_repo_label_changed`：1 条（ondrej/php PPA Label 变更导致 apt 失败）
- `connect_error`：1 条
- 其他：7 条

这些任务在当前 E2B 镜像/环境侧 provisioning 阶段持续失败，无法通过普通重试恢复，
需要在镜像或 E2B 环境修复后再跑。两次重跑后最终统计不变：2712 / 2762（98.19%）
满足 nop 预期，3 条 unexpected resolved，47 条 incomplete。剔除这 50 条后的干净
task ID 清单见 `task-ids/mimocode-clean-task-ids.txt`。

重跑结果文件位于 `results/mimo-full-nop-rerun47/`：`results.json`、`summary.json`、
`attempts.tsv`、`quality-report.tsv`、`dataset-manifest.tsv`、
`nop-passed-task-ids.txt`（空）、`nop-failed-task-ids.txt`（47）、
`nop-unexpected-resolved-task-ids.txt`（空）、`nop-incomplete-task-ids.txt`（47）。

## Files

- `README.md`：本说明。
- `prepare_data.py`：Parquet 构建脚本（支持 `mimo` / `mimo_cyber` / `arvo` /
  `deepswe`）。
- `task_config_nop.yaml`：nop Task Config。
- `task-ids/mimocode-clean-task-ids.txt`：剔除异常和失败任务后的 2712 条干净 task ID 清单。
- `results/mimo-full-nop/`：全量 MiMo 2762 条 nop 的结果与报告。
- `results/mimo-full-nop-rerun/`：52 条异常任务重跑的结果与报告。
- `results/mimo-full-nop-rerun47/`：剩余 47 条任务强制重建模板重跑的结果与报告。
