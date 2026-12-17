# MiMoData Harbor datasets

本目录说明如何使用两个筛选后的 Harbor Parquet 数据集，并提供下载、路径重写、NOP preflight 和模型推理脚本。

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

- Cyber 文件从 `out-cyber` 的 1000 个 `arvo_*` 任务中剔除与 CyberGym 重叠的 139 个数值 ID 后保留 861 条。此前在 422 条 out-cyber 任务上跑过 nop preflight，全部 `reward=0.0`、`resolved=false`；按修正后的 CyberGym 去重口径，其中 420 条仍属于非重叠目标。
- Code/terminal 文件从 `dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor` 的 2762 条任务中剔除 3 条 nop 非预期 `resolved=true` 和 47 条重跑后仍 incomplete 的任务，保留 2712 条。这 2712 条均满足 nop 预期结果（`reward=0.0`、`resolved=false` 且评测正常完成）。

> 注意：`task_path` 是 `HarborTask` 运行所需的主机绝对路径，指向包含 `task.toml` 的任务目录（Harbor CLI 通过 `harbor trial start --path <task_path>` 直接读取该目录）。上游 `uni_agent/tasks/harbor/preprocess.py` 和 `examples/dsv4_rl/prepare_data.py` 构建 Parquet 时都会写入本机/共享存储上的绝对路径；DSV4 recipe 约定使用 `/data/dataset/...`，并要求所有 Ray 节点挂载同一路径。
>
> 为避免把构建机路径写进共享数据集，Hugging Face 上的这两个 Parquet 统一使用相对占位路径 `tasks/<task_id>`，且不包含任务文件本身（`task.toml`、`tests/`、`environment/` 等）。使用前必须先下载对应的原始 Harbor 任务目录，并用 `prepare_runtime_data.py` 把 `task_path` 重写到本地绝对路径；该脚本只重写路径并校验任务目录，不改变任务集合或行顺序。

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

## 2. 下载 Parquet 和原始 Harbor 任务

下载筛选后的 Parquet，以及对应版本的原始任务目录：

```bash
# 筛选后的 Parquet
hf download AAANND/MIMO-CYBER-FILTERED harbor_tasks_mimo_cyber_861.parquet \
  --repo-type dataset --local-dir examples/mimodata/data/filtered

hf download AAANND/MIMO-SWE-TERMINAL harbor_tasks_mimo_code_clean_2712.parquet \
  --repo-type dataset --local-dir examples/mimodata/data/filtered

# 原始 Harbor 任务（用于提供 task.toml / tests / environment 等文件）
hf download FineEnvs/MiMo-V2.6-RL-harbor-cyber \
  --repo-type dataset --revision ec955722d3c104e2a5b87dc49c75cebc23e8737d \
  --local-dir examples/mimodata/data/tasks/cyber

hf download dyyyyyyyy/mimo-v26-rl-oss-code-terminal-harbor \
  --repo-type dataset --revision 5c2daf06daf877894547b49ad06203dfa0e0be64 \
  --local-dir examples/mimodata/data/tasks/code
```

也可以直接运行：

```bash
bash examples/mimodata/download_data.sh
```

只想下载筛选后的 Parquet、不下载原始任务时使用 `FILTERED_ONLY=1`。原始任务数据集较大，请预留磁盘空间。

## 3. 生成本地可用的 runtime Parquet

`prepare_runtime_data.py` 会把每行的 `extra_info.tools_kwargs.task.metadata.task_path` 改成 `<task_root>/tasks/<task_id>`（或 `<task_root>/<task_id>`），并校验每个任务目录下存在 `task.toml`：

```bash
# Cyber 861
python examples/mimodata/prepare_runtime_data.py \
  --data-path examples/mimodata/data/filtered/harbor_tasks_mimo_cyber_861.parquet \
  --task-root examples/mimodata/data/tasks/cyber \
  --output examples/mimodata/data/runtime/harbor_tasks_mimo_cyber_861.runtime.parquet

# Code/terminal 2712
python examples/mimodata/prepare_runtime_data.py \
  --data-path examples/mimodata/data/filtered/harbor_tasks_mimo_code_clean_2712.parquet \
  --task-root examples/mimodata/data/tasks/code \
  --output examples/mimodata/data/runtime/harbor_tasks_mimo_code_clean_2712.runtime.parquet
```

只检查任务目录是否齐全、不写文件：

```bash
python examples/mimodata/prepare_runtime_data.py \
  --data-path examples/mimodata/data/filtered/harbor_tasks_mimo_cyber_861.parquet \
  --task-root examples/mimodata/data/tasks/cyber \
  --output /tmp/unused.parquet --dry-run
```

## 4. NOP preflight

nop 不调用模型，只验证任务环境和 verifier 能正常完成；每个任务预期 `reward=0.0`、`resolved=false`。`MODEL_BASE_URL` 只是驱动的占位参数，可以省略，脚本默认使用 `http://unused.invalid/v1`。

```bash
# Cyber 861：先跑 1 条 pilot，再跑全量
DATA_PATH=examples/mimodata/data/runtime/harbor_tasks_mimo_cyber_861.runtime.parquet \
TASK_CONFIG=examples/mimodata/task_config_nop.yaml \
LIMIT=1 CONCURRENCY=1 RUN_ID=cyber-nop-pilot \
bash examples/mimodata/run_infer.sh

DATA_PATH=examples/mimodata/data/runtime/harbor_tasks_mimo_cyber_861.runtime.parquet \
TASK_CONFIG=examples/mimodata/task_config_nop.yaml \
CONCURRENCY=10 RUN_ID=cyber-nop \
bash examples/mimodata/run_infer.sh

# Code/terminal 2712
DATA_PATH=examples/mimodata/data/runtime/harbor_tasks_mimo_code_clean_2712.runtime.parquet \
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
  --data-path examples/mimodata/data/runtime/harbor_tasks_mimo_cyber_861.runtime.parquet \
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
DATA_PATH=examples/mimodata/data/runtime/harbor_tasks_mimo_cyber_861.runtime.parquet \
TASK_CONFIG=examples/mimodata/task_config_claude_code.yaml \
MODEL_BASE_URL="$MODEL_BASE_URL" MODEL_NAME="$MODEL_NAME" MODEL_API_KEY_FILE="$MODEL_API_KEY_FILE" \
CONCURRENCY=10 RUN_ID=cyber-claude \
bash examples/mimodata/run_infer.sh

# Code/terminal 2712 + claude-code
DATA_PATH=examples/mimodata/data/runtime/harbor_tasks_mimo_code_clean_2712.runtime.parquet \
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
- `download_data.sh`：下载筛选后的 Parquet 和原始 Harbor 任务数据集。
- `prepare_runtime_data.py`：把 Parquet 里的 `task_path` 重写到本地任务目录并校验。
- `run_infer.sh`：官方 `parallel_infer_api.py` 的启动脚本，支持 nop 和模型推理。
- `task_config_nop.yaml`：nop preflight 配置。
- `task_config_claude_code.yaml`：claude-code 推理配置。
- `task_config_mini_swe_agent.yaml`：mini-swe-agent 推理配置。
