#!/usr/bin/env python3
"""把 agent-harness 的 trace 转成 evalkit trace，让两套栈的人生轨迹能对接。

为什么要转：harness 记的是 `{"t": <epoch>, "event": "llm_reply", "message": {...}}`，
没有 task_id、事件名与 evalkit 的 `llm_call` 不同、也没有 `tool_calls_full`；
`evalkit.replay.ReplayLLM` 按 (task_id, 调用序) 取 `llm_call`，直接喂会 ReplayExhausted。

**不转的东西（保持诚实）**：
- token 数：harness trace 没记，落 `0` 且 `tokens_unknown=True`，不许被当成"零消耗"。
- 单次 LLM 延迟：harness 只在调用结束后打点，与前一条事件的差值里含工具执行时间，
  不是纯推理耗时。落 `latency_ms=0.0` + `latency_unknown=True`，
  另给 `wall_ms_since_prev` 仅供参考，禁止当 TTFT/TPOT 用。
- 评分：harness 任务用 verify 命令判分，evalkit 用 expected_answer 判分，
  语义不同。本适配器只保证**回放**能跑通，不等于能复算 harness 的 pass。

用法：
    python3 adapt_harness_trace.py --in traces/t.jsonl --task-id calc-01 --out out.jsonl
    python3 adapt_harness_trace.py --in traces/t.jsonl --task-id calc-01 --selftest
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _ts(epoch: float | None) -> str:
    if not isinstance(epoch, (int, float)):
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return datetime.fromtimestamp(float(epoch), timezone.utc).isoformat(timespec="milliseconds")


def _tool_calls(message: dict) -> tuple[list[str], list[dict]]:
    calls = message.get("tool_calls") or []
    names = [c.get("function", {}).get("name", "") for c in calls]
    full = [
        {
            "id": c.get("id"),
            "name": c.get("function", {}).get("name", ""),
            "arguments": c.get("function", {}).get("arguments", ""),
        }
        for c in calls
    ]
    return names, full


def adapt_events(events: list[dict], *, task_id: str, trace_id: str | None = None,
                 model: str = "") -> list[dict]:
    """纯函数：harness 事件列表 → evalkit 事件列表。"""
    tid = trace_id or uuid.uuid4().hex[:12]
    out: list[dict] = []
    prev_t: float | None = None
    model_name = model

    def base(ev: dict, name: str) -> dict:
        return {"ts": _ts(ev.get("t")), "trace_id": tid, "task_id": task_id, "event": name}

    for ev in events:
        kind = ev.get("event")
        t = ev.get("t")
        wall = None
        if isinstance(t, (int, float)):
            if isinstance(prev_t, (int, float)):
                wall = round((float(t) - prev_t) * 1000.0, 3)
            prev_t = float(t)

        if kind == "start":
            model_name = ev.get("model") or model_name
            rec = base(ev, "start")
            if model_name:
                rec["model"] = model_name
            out.append(rec)

        elif kind == "llm_reply":
            msg = ev.get("message") or {}
            names, full = _tool_calls(msg)
            content = msg.get("content") or ""
            rec = base(ev, "llm_call")
            rec.update({
                "turn": ev.get("step"),
                "model": model_name,
                # 见模块 docstring：这两项 harness 没记，显式标 unknown
                "latency_ms": 0.0,
                "latency_unknown": True,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "tokens_unknown": True,
                "attempts": 1,
                "finish_reason": "tool_calls" if full else "stop",
                "tool_calls": names,
                "tool_calls_full": full,
                "content": content[:300],
                "content_full": content,  # ReplayLLM 靠它复现长答案
            })
            if wall is not None:
                rec["wall_ms_since_prev"] = wall
            out.append(rec)

        elif kind == "tool_call":
            rec = base(ev, "tool_call")
            rec.update({"turn": ev.get("step"), "tool": ev.get("name"),
                        "arguments": ev.get("args")})
            out.append(rec)
            res = base(ev, "tool_result")
            res.update({"turn": ev.get("step"), "tool": ev.get("name"),
                        "result": str(ev.get("output", ""))[:300]})
            out.append(res)

        elif kind == "final":
            rec = base(ev, "final")
            rec.update({"turn": ev.get("step"), "answer": ev.get("answer")})
            out.append(rec)

        elif kind == "verify":
            # evalkit 没有 verify 事件；原名保留，ReplayLLM 只挑 llm_call，不受影响
            rec = base(ev, "verify")
            rec.update({"cmd": ev.get("cmd"), "exit_code": ev.get("exit_code")})
            out.append(rec)

        elif kind == "compact":
            out.append(base(ev, "compact"))

        else:
            rec = base(ev, "unknown")
            rec["source_event"] = kind
            out.append(rec)

    return out


def load(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _selftest() -> int:
    demo = [
        {"t": 1000.0, "event": "start", "model": "qwen3"},
        {"t": 1002.5, "event": "llm_reply", "step": 1, "message": {
            "content": "",
            "tool_calls": [{"id": "c1", "type": "function", "function": {
                "name": "read", "arguments": '{"path": "a.txt"}'}}]}},
        {"t": 1003.0, "event": "tool_call", "step": 1, "name": "read",
         "args": {"path": "a.txt"}, "output": "hello"},
        {"t": 1004.0, "event": "llm_reply", "step": 2, "message": {"content": "42"}},
        {"t": 1004.0, "event": "final", "step": 2, "answer": "42"},
        {"t": 1004.1, "event": "verify", "step": 2, "cmd": "test 42", "exit_code": 0},
    ]
    rows = adapt_events(demo, task_id="demo-1", trace_id="selftest")
    kinds = [r["event"] for r in rows]
    assert kinds == ["start", "llm_call", "tool_call", "tool_result",
                     "llm_call", "final", "verify"], kinds
    assert all(r["task_id"] == "demo-1" for r in rows)
    lc = [r for r in rows if r["event"] == "llm_call"]
    assert lc[0]["tool_calls_full"][0]["name"] == "read"
    assert lc[1]["content_full"] == "42"
    assert lc[0]["latency_unknown"] and lc[0]["tokens_unknown"]
    assert lc[0]["wall_ms_since_prev"] == 2500.0, lc[0].get("wall_ms_since_prev")

    # 关键断言：转出来的东西真的能被 ReplayLLM 吃下去
    from evalkit.replay import ReplayLLM
    tmp = Path("/tmp/adapt-selftest.jsonl")
    tmp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                   encoding="utf-8")
    llm = ReplayLLM(tmp)
    llm.set_task("demo-1")
    reply = llm(messages=[{"role": "user", "content": "q"}], tools=[],
                model="qwen3", base_url="", api_key="")
    assert reply.message["tool_calls"][0]["function"]["name"] == "read", reply.message
    reply2 = llm(messages=[{"role": "user", "content": "q"}], tools=[],
                 model="qwen3", base_url="", api_key="")
    assert reply2.message["content"] == "42", reply2.message
    print("selftest OK: 6 harness 事件 → 7 evalkit 事件，ReplayLLM 两次调用均复现")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="agent-harness trace → evalkit trace")
    ap.add_argument("--in", dest="src", required=True, help="harness trace JSONL")
    ap.add_argument("--out", dest="dst", help="输出 JSONL（--selftest 时省略）")
    ap.add_argument("--task-id", required=True)
    ap.add_argument("--trace-id")
    ap.add_argument("--model", default="")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return _selftest()

    rows = adapt_events(load(Path(args.src)), task_id=args.task_id,
                        trace_id=args.trace_id, model=args.model)
    if not args.dst:
        ap.error("--out 必填（非 --selftest）")
    Path(args.dst).parent.mkdir(parents=True, exist_ok=True)
    Path(args.dst).write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8")
    n_llm = sum(1 for r in rows if r["event"] == "llm_call")
    print(f"wrote {len(rows)} events ({n_llm} llm_call) → {args.dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
