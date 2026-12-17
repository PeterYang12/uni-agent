"""Build Parquet rows for the ARVO UltraTerminal subset (and DeepSWE/MiMo) from local Harbor task directories."""

import argparse
from pathlib import Path

import yaml
from datasets import Dataset

HARNESS_VERSIONS = {
    "mini-swe-agent": "2.4.6",
    "claude-code": "2.1.148",
}

SOURCES = {
    "mimo": "mimo-v26-rl-oss-code-terminal-harbor",
    "deepswe": "datacurve/deep-swe-1-1",
    "arvo": "harness-hub/UltraTerminal",
    "mimo_cyber": "FineEnvs/MiMo-V2.6-RL-harbor-cyber",
}


def load_task_ids(path: Path) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        task_id = line.strip()
        if not task_id or task_id.startswith("#") or task_id in seen:
            continue
        seen.add(task_id)
        ids.append(task_id)
    return ids


def load_tasks(
    task_name: str,
    task_root: Path,
    harnesses: list[str] | None = None,
    task_ids_file: Path | None = None,
    timeout_sec: float = 18000,
) -> list[dict]:
    root = task_root.expanduser().resolve()
    if (root / "tasks").is_dir():
        root = root / "tasks"
    task_dirs = sorted(path.parent for path in root.rglob("task.toml"))
    if task_name == "mimo":
        source = SOURCES["mimo"]
    elif task_name == "deepswe":
        source = SOURCES["deepswe"]
        if len(task_dirs) != 113:
            raise ValueError(f"expected 113 DeepSWE v1.1 tasks, found {len(task_dirs)}")
    elif task_name == "arvo":
        source = SOURCES["arvo"]
    elif task_name == "mimo_cyber":
        source = SOURCES["mimo_cyber"]
    else:
        raise ValueError(f"unknown task-name: {task_name}")

    if task_ids_file is not None:
        wanted = load_task_ids(task_ids_file)
        by_name = {path.name: path for path in task_dirs}
        missing = [task_id for task_id in wanted if task_id not in by_name]
        if missing:
            raise ValueError(f"missing {len(missing)} task IDs: {missing[:10]}")
        task_dirs = sorted(by_name[task_id] for task_id in wanted)

    if not task_dirs:
        raise ValueError(f"no Harbor tasks found under {root}")

    rows = []
    for task_dir in task_dirs:
        relative_id = task_dir.relative_to(root).as_posix() if task_dir != root else task_dir.name
        metadata = {
            "instance_id": f"{task_name}/{relative_id}",
            "dataset": task_name,
            "task_path": str(task_dir),
        }
        instruction = (task_dir / "instruction.md").read_text(encoding="utf-8").strip()
        for harness in harnesses or [None]:
            task = {"name": "harbor", "metadata": metadata}
            if harness is not None:
                task["harbor_env"] = "e2b"
                task["agent"] = {
                    "name": harness,
                    "timeout_sec": timeout_sec,
                    "kwargs": {"version": HARNESS_VERSIONS[harness]},
                }
            rows.append(
                {
                    "task_id": relative_id,
                    "data_source": source,
                    "prompt": [{"role": "user", "content": instruction}],
                    "extra_info": {"tools_kwargs": {"task": task}},
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-name", required=True, choices=("mimo", "deepswe", "arvo", "mimo_cyber"), help="Dataset to prepare.")
    parser.add_argument("--task-root", required=True, type=Path, help="Root directory containing Harbor tasks.")
    parser.add_argument("--output", required=True, type=Path, help="Output Parquet path.")
    parser.add_argument("--harness", type=yaml.safe_load, help="Quoted YAML list of harness names.")
    parser.add_argument("--task-ids-file", type=Path, help="Optional newline-separated task directory IDs to keep.")
    parser.add_argument("--timeout-sec", type=float, default=18000, help="Agent timeout_sec written to each row.")
    args = parser.parse_args()

    rows = load_tasks(args.task_name, args.task_root, args.harness, args.task_ids_file, args.timeout_sec)

    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    Dataset.from_list(rows).to_parquet(output)
    print(f"Wrote {len(rows)} rows to {output}")


if __name__ == "__main__":
    main()
