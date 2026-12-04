"""JSONL trace：一次运行一个文件，每行一个事件，带 UTC 时间戳与 trace_id。"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .jsonl import load_jsonl


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class TraceWriter:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.trace_id = uuid.uuid4().hex[:12]
        self._fh = self.path.open("a", encoding="utf-8")

    def emit(self, *, task_id: str, event: str, **fields) -> dict:
        rec = {
            "ts": _utc(),
            "trace_id": self.trace_id,
            "task_id": task_id,
            "event": event,
            **fields,
        }
        self._fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._fh.flush()
        return rec

    def close(self) -> None:
        self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def read_events(path: Path) -> list[dict]:
    """读 trace JSONL。实现已收敛到 evalkit.jsonl.load_jsonl（2026-12-04）。"""
    return load_jsonl(path)
