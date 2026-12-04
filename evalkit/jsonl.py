"""JSONL 读取的唯一实现。

此前 trace.py / replay.py / trace_timeline.py / run_agent.py / mine_failures.py
各自写了一遍「逐行读、跳空行、json.loads」，口径已经出现分叉：
trace_timeline 用默认编码打开文件（非 UTF-8 环境会炸），其余显式 utf-8。

这里只做一件事：给路径，返回非空行的 dict 列表。需要行号的调用方自己 enumerate。
"""
from __future__ import annotations

import json
from pathlib import Path


def load_jsonl(path: str | Path) -> list[dict]:
    """读 UTF-8 JSONL，跳过空行；坏行抛 json.JSONDecodeError（不吞错）。"""
    rows: list[dict] = []
    with Path(path).open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows
