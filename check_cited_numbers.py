#!/usr/bin/env python3
"""校验 README 里引用的通过率能被一条写下来的命令复现。

背景：README 曾经写「网关 0.9666±0.0272（×5）」，但那 5 次里混了
max_tokens 不一致的运行，而本地那边又把同类的运行排除了——两边排除规则
不一样。用通配符 `results/run-gw*.json` 复算会得到另一个数。

这个脚本把「引用的数字」与「显式文件列表」绑死：任何一个数字对不上就 exit 1。
用法：python3 check_cited_numbers.py
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from evalkit.grade import grade_all  # noqa: E402
from run_agent import load_tasks  # noqa: E402

# 每个条目 = README 里写的那句话 + 复现它所需的确切文件 + 期望的统计量。
# 只允许显式文件列表：通配符会静默收进配置不同的运行。
CITED = [
    {
        "claim": "网关 0.9583 ± 0.0241（36 题，max_tokens=2048，×4）",
        "files": ["run-gw3.json", "run-gw4.json", "run-gw5.json", "run-gw6.json"],
        "mean": 0.9583,
        "sd": 0.0241,
        "tasks": None,
    },
    {
        "claim": "本地 0.9722 ± 0.0000（36 题，max_tokens=2048，×4）",
        "files": ["run-local2.json", "run-local3.json", "run-local4.json", "run-local6.json"],
        "mean": 0.9722,
        "sd": 0.0000,
        "tasks": None,
    },
    {
        "claim": "审计 20 题：网关 20/20",
        "files": ["run-audit-gw3.json"],
        "passed": (20, 20),
        "tasks": "evals/tasks-audit.jsonl",
    },
    {
        "claim": "审计 20 题：本地 7/20",
        "files": ["run-audit-local1.json"],
        "passed": (7, 20),
        "tasks": "evals/tasks-audit.jsonl",
    },
]


def grade_file(name: str, tasks) -> dict:
    path = ROOT / "results" / name
    run = json.loads(path.read_text(encoding="utf-8"))
    return grade_all(tasks, run["results"])


def main() -> int:
    default_tasks = load_tasks(None)
    audit_tasks = load_tasks(str(ROOT / "evals" / "tasks-audit.jsonl"))
    failures: list[str] = []

    for item in CITED:
        tasks = audit_tasks if item["tasks"] else default_tasks
        reports = [grade_file(f, tasks) for f in item["files"]]

        if "mean" in item:
            rates = [r["pass_rate"] for r in reports]
            mean = round(statistics.mean(rates), 4)
            sd = round(statistics.pstdev(rates), 4)
            ok = abs(mean - item["mean"]) < 5e-4 and abs(sd - item["sd"]) < 5e-4
            detail = f"mean={mean} sd={sd}（期望 {item['mean']} / {item['sd']}）"
        else:
            passed = sum(r["passed"] for r in reports)
            total = sum(r["total"] for r in reports)
            ok = (passed, total) == item["passed"]
            detail = f"{passed}/{total}（期望 {item['passed'][0]}/{item['passed'][1]}）"

        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {item['claim']}\n        {detail}")
        if not ok:
            failures.append(item["claim"])

    # 反证：通配符口径与引用口径必须不同，否则说明「显式列表」这个约束是装饰
    gw_glob = sorted((ROOT / "results").glob("run-gw[0-9]*.json"))
    if len(gw_glob) == len(CITED[0]["files"]):
        failures.append("通配符与显式列表文件数相同，无法证明口径差异存在")
        print("[FAIL] 通配符与显式列表文件数相同")
    else:
        rates = [grade_all(default_tasks, json.loads(p.read_text(encoding='utf-8'))["results"])["pass_rate"]
                 for p in gw_glob]
        glob_mean = round(statistics.mean(rates), 4)
        print(f"[INFO] 通配符 run-gw*.json 命中 {len(gw_glob)} 次 → mean={glob_mean}"
              f"（与引用口径 {CITED[0]['mean']} 不同，所以必须显式列文件）")

    if failures:
        print(f"\n{len(failures)} 条引用数字无法复现：{failures}")
        return 1
    print(f"\n全部 {len(CITED)} 条引用数字可复现")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
