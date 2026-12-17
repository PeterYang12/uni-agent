# MiMoData Harbor datasets

本目录说明如何使用两个筛选后的 Harbor 数据集及其推理脚本。两个 Hugging Face 数据集仓库现在同时包含筛选后的 Parquet 索引和完整的过滤后 Harbor 任务目录（`tasks/<task_id>/`）。

## Datasets

| Dataset | Hugging Face repo | Parquet file | Rows | Harbor task source | Task ID 示例 |
| --- | --- | --- | ---: | --- | --- |
| MiMo cyber (CyberGym 去重) | [`AAANND/MIMO-CYBER-FILTERED`](https://huggingface.co/datasets/AAANND/MIMO-CYBER-FILTERED) | `harbor_tasks_mimo_cyber_861.parquet` | 861 | `FineEnvs/MiMo-V2.6-RL-harbor-cyber` | `arvo_10137` |
| MiMo code + terminal (nop 清洗) | [`AAANND/MIMO-SWE-TERMINAL`](https://huggingface.co/datasets/AAANND/MIMO-SWE-TERMINAL) | `harbor_tasks_mimo_code_clean_2712.parquet` | 2712 | `dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor` | `format-code-task-*` / `candidate-*` |

两个 Parquet 的顶层列都是：

- `task_id`：Harbor 任务目录名
- `data_source`：来源数据集标识
- `prompt`：任务给 agent 的 user prompt
- `extra_info.tools_kwargs.task`：`name: harbor` 以及 `metadata.{instance_id,dataset,task_path}`

清洗说明：

- Cyber 文件从 `out-cyber` 的 1000 个 `arvo_*` 任务中剔除与 CyberGym 重叠的 139 个数值 ID 后保留 861 条。
- Code/terminal 文件从 `dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor` 的 2762 条任务中剔除 3 条 nop 非预期 `resolved=true` 和 47 条重跑后仍 incomplete 的任务，保留 2712 条。这 2712 条均满足 nop 预期结果（`reward=0.0`、`resolved=false` 且评测正常完成）。

> HF 上两个 Parquet 的 `metadata.task_path` 是相对占位路径 `tasks/<task_id>`，不能直接用于 `HarborTask` 运行。`HarborTask` 要求 `task_path` 是包含 `task.toml` 的任务目录的本机绝对路径，因此请使用官方 `python -m uni_agent.tasks.harbor.preprocess` 从下载后的 `tasks/` 目录重建 runtime Parquet（见第 3 节）。
>
> 多节点 Ray 集群需要保证所有节点都能访问同一份任务目录（相同绝对路径或共享存储挂载），可参考 `docs/source/quickstart/harbor-integration.md`。

## 1. 安装环境

仓库本身及其依赖（Ray、datasets、Harbor E2B、`hf` CLI）：

```bash
bash examples/mimodata/setup_env.sh
source .venv-mimodata/bin/activate
```

如果已经有可用环境，至少确保：

```bash
pip install -e .
pip install ray datasets "huggingface_hub[cli]"
pip install "harbor[e2b]>=0.16.1"
```

E2B 凭据放在 `~/.config/e2b/api-key`，或者通过环境变量提供：

```bash
export E2B_API_KEY="$(cat ~/.config/e2b/api-key)"
export E2B_DOMAIN=e2b.dev
```

不要提交任何 API key 或 E2B key。

## 2. 下载过滤后的数据集（Parquet + Harbor 任务目录）

两个 HF 仓库已经包含过滤后的 `tasks/<task_id>/`（`task.toml`、`instruction.md`、`tests/`、`environment/` 等）以及索引 Parquet：

```bash
# Cyber 861 -> examples/mimodata/data/cyber
hf download AAANND/MIMO-CYBER-FILTERED \
  --repo-type dataset --local-dir examples/mimodata/data/cyber

# Code/terminal 2712 -> examples/mimodata/data/code
hf download AAANND/MIMO-SWE-TERMINAL \
  --repo-type dataset --local-dir examples/mimodata/data/code
```

也可以直接运行：

```bash
bash examples/mimodata/download_data.sh
```

Cyber 仓库约 23 MB，Code/terminal 仓库约 58 MB（压缩前），请预留磁盘空间。

## 3. 用官方 preprocess 生成 runtime Parquet

无论使用仓库里的索引 Parquet 还是直接扫描任务目录，运行前都需要生成带本机绝对 `task_path` 的 runtime Parquet。官方 preprocess 会递归扫描 `--task-root` 下的 `task.toml`，从 `instruction.md` 读取 prompt，并把每个任务的绝对路径写入 `metadata.task_path`：

```bash
# Cyber 861（dataset_name 取 task-root 目录名 cyber，输出 harbor_cyber.parquet）
python -m uni_agent.tasks.harbor.preprocess \
  --task-root examples/mimodata/data/cyber \
  --local-save-dir examples/mimodata/data/runtime

# Code/terminal 2712（输出 harbor_code.parquet）
python -m uni_agent.tasks.harbor.preprocess \
  --task-root examples/mimodata/data/code \
  --local-save-dir examples/mimodata/data/runtime
```

生成的文件：

- `examples/mimodata/data/runtime/harbor_cyber.parquet`（861 行）
- `examples/mimodata/data/runtime/harbor_code.parquet`（2712 行）

官方 preprocess 只支持 `--max-instances N` 截取前 N 条（例如快速 pilot），不提供 task ID 过滤；筛选已在 HF 数据集中完成。运行后可用下载的索引 Parquet 中的 `task_id` 列核对任务集合：

```bash
python -c "import pyarrow.parquet as pq; print(len(pq.read_table('examples/mimodata/data/runtime/harbor_cyber.parquet')))"
```

## 4. NOP preflight

nop 不调用模型，只验证任务环境和 verifier 能正常完成；每个任务预期 `reward=0.0`、`resolved=false`。`MODEL_BASE_URL` 只是驱动的占位参数，可以省略，脚本默认使用 `http://unused.invalid/v1`。

```bash
# Cyber 861：先跑 1 条 pilot，再跑全量
DATA_PATH=examples/mimodata/data/runtime/harbor_cyber.parquet \
TASK_CONFIG=examples/mimodata/task_config_nop.yaml \
LIMIT=1 CONCURRENCY=1 RUN_ID=cyber-nop-pilot \
bash examples/mimodata/run_infer.sh

DATA_PATH=examples/mimodata/data/runtime/harbor_cyber.parquet \
TASK_CONFIG=examples/mimodata/task_config_nop.yaml \
CONCURRENCY=10 RUN_ID=cyber-nop \
bash examples/mimodata/run_infer.sh

# Code/terminal 2712
DATA_PATH=examples/mimodata/data/runtime/harbor_code.parquet \
TASK_CONFIG=examples/mimodata/task_config_nop.yaml \
CONCURRENCY=10 RUN_ID=code-nop \
bash examples/mimodata/run_infer.sh
```

也可以直接调用官方驱动（不经过 `run_infer.sh`）：

```bash
export E2B_API_KEY="$(cat ~/.config/e2b/api-key)"
export E2B_DOMAIN=e2b.dev
unset RAY_ADDRESS
export NUM_WORKERS=1 RAY_USAGE_STATS_ENABLED=0

python examples/inference/parallel_infer_api.py \
  --data-path examples/mimodata/data/runtime/harbor_cyber.parquet \
  --task-config examples/mimodata/task_config_nop.yaml \
  --base-url http://unused.invalid/v1 \
  --concurrency 10 \
  --log-dir examples/mimodata/results/cyber-nop/logs \
  --result-path examples/mimodata/results/cyber-nop/results.json
```

## 5. 模型推理

配置 OpenAI-compatible 模型 endpoint，然后选择 agent 配置运行。E2B 后端建议并发保持在 10 以内：

```bash
export MODEL_BASE_URL="https://<endpoint-host>/v1"
export MODEL_NAME="openai/<served-model-name>"
export MODEL_API_KEY_FILE=/path/to/model-api-key

# Cyber 861 + claude-code
DATA_PATH=examples/mimodata/data/runtime/harbor_cyber.parquet \
TASK_CONFIG=examples/mimodata/task_config_claude_code.yaml \
MODEL_BASE_URL="$MODEL_BASE_URL" MODEL_NAME="$MODEL_NAME" MODEL_API_KEY_FILE="$MODEL_API_KEY_FILE" \
CONCURRENCY=10 RUN_ID=cyber-claude \
bash examples/mimodata/run_infer.sh

# Code/terminal 2712 + claude-code
DATA_PATH=examples/mimodata/data/runtime/harbor_code.parquet \
TASK_CONFIG=examples/mimodata/task_config_claude_code.yaml \
MODEL_BASE_URL="$MODEL_BASE_URL" MODEL_NAME="$MODEL_NAME" MODEL_API_KEY_FILE="$MODEL_API_KEY_FILE" \
CONCURRENCY=10 RUN_ID=code-claude \
bash examples/mimodata/run_infer.sh
```

也可以把 `TASK_CONFIG` 换成 `examples/mimodata/task_config_mini_swe_agent.yaml` 使用 mini-swe-agent。其他 Harbor agent 只需在 YAML 中修改 `agent.name` 和 `agent.kwargs`。

结果写入 `examples/mimodata/results/<RUN_ID>/results.json`，逐任务日志和 Harbor trial 产物位于同目录的 `logs/<log-id>/`（其中 `harbor/result.json` 包含 verifier reward 和 `agent_result`）。

## Files

- `README.md`：本说明。
- `setup_env.sh`：创建 CPU-only 的 Python 环境（Harbor + E2B + Ray + datasets + `hf` CLI）。
- `download_data.sh`：下载两个包含过滤后 Harbor 任务目录的数据集仓库。
- `run_infer.sh`：官方 `parallel_infer_api.py` 的启动脚本，支持 nop 和模型推理。
- `task_config_nop.yaml`：nop preflight 配置。
- `task_config_claude_code.yaml`：claude-code 推理配置。
- `task_config_mini_swe_agent.yaml`：mini-swe-agent 推理配置。
