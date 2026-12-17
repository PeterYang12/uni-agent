#!/usr/bin/env python3
"""Summarize ARVO UltraTerminal harness batch results (mini-swe-agent / claude-code)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
from pathlib import Path

TRIAL_DONE_RE = re.compile(
    r"Harbor trial done: instance_id=(?P<id>\S+) reward=(?P<reward>[-0-9.]+) "
    r"resolved=(?P<resolved>True|False) elapsed=(?P<elapsed>[-0-9.]+)s"
)
TRIAL_START_RE = re.compile(r"starting Harbor trial \(instance_id=(?P<id>[^,]+),")


def load_from_results_json(run_dir: Path) -> tuple[dict[str, dict], dict]:
    result_file = run_dir / "results.json"
    if not result_file.exists():
        return {}, {}
    payload = json.loads(result_file.read_text(encoding="utf-8"))
    summary = payload.get("summary", {})
    rows: dict[str, dict] = {}
    for item in payload.get("results", []):
        iid = item.get("instance_id", "")
        log_id = item.get("log_id", "")
        rows[iid] = {
            "status": classify(item),
            "reward": item.get("reward"),
            "resolved": item.get("resolved"),
            "eval_completed": item.get("eval_completed"),
            "eval_time": item.get("eval_execution_time"),
            "log_id": log_id,
            "error": item.get("error"),
        }
    return rows, summary


def classify(item: dict) -> str:
    if item.get("resolved"):
        return "resolved"
    if item.get("eval_completed"):
        return "wrong_answer"
    return "timeout_or_error"


def load_from_task_logs(run_dir: Path) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    logs_dir = run_dir / "logs"
    if not logs_dir.exists():
        return rows
    for task_log in sorted(logs_dir.glob("*/task.log")):
        text = task_log.read_text(encoding="utf-8", errors="replace")
        done = TRIAL_DONE_RE.search(text)
        start = TRIAL_START_RE.search(text)
        if not done and not start:
            continue
        iid = (done or start).group("id").strip()
        log_id = task_log.parent.name
        if done:
            resolved = done.group("resolved") == "True"
            reward = float(done.group("reward"))
            rows[iid] = {
                "status": "resolved" if resolved else "not_resolved",
                "reward": reward,
                "resolved": resolved,
                "eval_completed": None,
                "eval_time": float(done.group("elapsed")),
                "log_id": log_id,
                "error": None,
            }
        else:
            rows.setdefault(
                iid,
                {
                    "status": "running_or_started",
                    "reward": None,
                    "resolved": None,
                    "eval_completed": None,
                    "eval_time": None,
                    "log_id": log_id,
                    "error": None,
                },
            )
    return rows


def load_run(run_dir: Path) -> tuple[dict[str, dict], dict]:
    rows, summary = load_from_results_json(run_dir)
    if rows:
        return rows, summary
    return load_from_task_logs(run_dir), summary


def stats(rows: dict[str, dict], log_root: Path) -> dict:
    counts: dict[str, int] = {}
    rewards = []
    times = []
    for row in rows.values():
        counts[row["status"]] = counts.get(row["status"], 0) + 1
        if row.get("reward") is not None:
            rewards.append(float(row["reward"]))
        if row.get("eval_time") is not None:
            times.append(float(row["eval_time"]))
    total = len(rows)
    resolved = counts.get("resolved", 0)
    return {
        "total_seen": total,
        "resolved": resolved,
        "wrong_answer": counts.get("wrong_answer", 0),
        "not_resolved": counts.get("not_resolved", 0),
        "timeout_or_error": counts.get("timeout_or_error", 0),
        "running_or_started": counts.get("running_or_started", 0),
        "pass_rate": (resolved / total) if total else None,
        "mean_reward": (sum(rewards) / len(rewards)) if rewards else None,
        "avg_elapsed_sec": statistics.mean(times) if times else None,
        "median_elapsed_sec": statistics.median(times) if times else None,
        "log_root": str(log_root),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mini-dir", required=True, type=Path)
    ap.add_argument("--claude-dir", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--expected", type=int, default=548)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    mini_rows, mini_res = load_run(args.mini_dir)
    claude_rows, claude_res = load_run(args.claude_dir)
    ids = sorted(set(mini_rows) | set(claude_rows))

    mini_stats = stats(mini_rows, args.mini_dir)
    claude_stats = stats(claude_rows, args.claude_dir)
    both = sum(
        1
        for i in ids
        if mini_rows.get(i, {}).get("resolved") and claude_rows.get(i, {}).get("resolved")
    )
    only_mini = sum(
        1
        for i in ids
        if mini_rows.get(i, {}).get("resolved") and not claude_rows.get(i, {}).get("resolved")
    )
    only_claude = sum(
        1
        for i in ids
        if claude_rows.get(i, {}).get("resolved") and not mini_rows.get(i, {}).get("resolved")
    )

    tsv_lines = [
        "\t".join(
            [
                "instance_id",
                "mini_status",
                "mini_reward",
                "mini_eval_completed",
                "mini_elapsed_sec",
                "mini_log_id",
                "claude_status",
                "claude_reward",
                "claude_eval_completed",
                "claude_elapsed_sec",
                "claude_log_id",
            ]
        )
    ]
    for iid in ids:
        m = mini_rows.get(iid, {})
        c = claude_rows.get(iid, {})
        tsv_lines.append(
            "\t".join(
                str(v if v is not None else "")
                for v in [
                    iid,
                    m.get("status", "not_run"),
                    m.get("reward"),
                    m.get("eval_completed"),
                    m.get("eval_time"),
                    m.get("log_id", ""),
                    c.get("status", "not_run"),
                    c.get("reward"),
                    c.get("eval_completed"),
                    c.get("eval_time"),
                    c.get("log_id", ""),
                ]
            )
        )
    (args.output_dir / "per-task.tsv").write_text("\n".join(tsv_lines) + "\n", encoding="utf-8")

    summary = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": "ARVO 548 (targets-arvo-ids.txt)",
        "backend": "e2b",
        "concurrency": 10,
        "model": "Qwen4-35B-A3B",
        "vllm": "vllm/vllm-openai-rocm:qwen4 (vLLM 0.35.0.dev0), TP=8, 8x MI355X",
        "uni_agent_revision": "57968542cab253bb02db7c323b20431eb899c538",
        "harbor_version": "0.28.0",
        "e2b_sdk": "2.67.1",
        "expected_tasks": args.expected,
        "mini_swe_agent": {**mini_stats, "results_summary": mini_res},
        "claude_code": {**claude_stats, "results_summary": claude_res},
        "overlap": {
            "both_resolved": both,
            "only_mini_resolved": only_mini,
            "only_claude_resolved": only_claude,
        },
    }
    (args.output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
