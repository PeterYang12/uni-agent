#!/usr/bin/env python3
"""Rewrite relative Harbor task_path placeholders (tasks/<task_id>) to local absolute task directories."""

from __future__ import annotations

import argparse
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def resolve_tasks_root(task_root: Path) -> Path:
    root = task_root.expanduser().resolve()
    tasks = root / "tasks"
    return tasks if tasks.is_dir() else root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-path", required=True, type=Path, help="Filtered parquet downloaded from Hugging Face.")
    parser.add_argument(
        "--task-root",
        required=True,
        type=Path,
        help="Local Harbor task root (contains tasks/, or is the tasks directory itself).",
    )
    parser.add_argument("--output", required=True, type=Path, help="Output runtime parquet path.")
    parser.add_argument("--dry-run", action="store_true", help="Validate task directories without writing output.")
    args = parser.parse_args()

    table = pq.read_table(args.data_path)
    rows = table.to_pylist()
    tasks_root = resolve_tasks_root(args.task_root)

    missing: list[str] = []
    for row in rows:
        extra = row.get("extra_info") or {}
        task = ((extra.get("tools_kwargs") or {}).get("task") or {})
        metadata = task.get("metadata") or {}

        task_id = row.get("task_id")
        if not task_id:
            old_path = metadata.get("task_path")
            task_id = Path(str(old_path)).name if old_path else None
        if not task_id:
            raise SystemExit("row is missing task_id and task_path basename")

        candidate = tasks_root / str(task_id)
        if not (candidate / "task.toml").is_file():
            missing.append(str(task_id))
            continue

        metadata["task_path"] = str(candidate.resolve())
        task["metadata"] = metadata
        if "tools_kwargs" not in extra:
            extra["tools_kwargs"] = {}
        extra["tools_kwargs"]["task"] = task
        row["extra_info"] = extra

    if missing:
        sample = ", ".join(missing[:10])
        raise SystemExit(f"missing {len(missing)} task directories under {tasks_root}: {sample}")

    print(f"Validated {len(rows)} rows against {tasks_root}")
    if args.dry_run:
        print("dry run: no file written")
        return

    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    runtime_table = pa.Table.from_pylist(rows, schema=table.schema)
    pq.write_table(runtime_table, output)
    print(f"Wrote {runtime_table.num_rows} rows to {output}")


if __name__ == "__main__":
    main()
