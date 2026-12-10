"""FastAPI 服务层：POST /run 跑单个任务，GET /health，GET /traces/{run_id}。

设计约束：
- 核心 evalkit 保持零第三方依赖；本文件是可选层，缺 fastapi 时 import 即报错，
  不影响 CLI（run_agent.py）的任何路径。
- Agent/LLM 可注入（agent_factory 参数），测试用桩 LLM 不碰网络。
- LLM 配置走环境变量：AGENT_MODEL / OPENAI_BASE_URL / OPENAI_API_KEY。
"""

from __future__ import annotations

import os
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from evalkit.agent import Agent  # noqa: E402
from evalkit.jsonl import load_jsonl  # noqa: E402
from evalkit.trace import TraceWriter, read_events  # noqa: E402

TASKS_PATH = ROOT / "evals" / "tasks.jsonl"
TRACES_DIR = ROOT / "traces"


class RunRequest(BaseModel):
    task_id: str | None = None  # 跑 evals/tasks.jsonl 里已有的任务
    prompt: str | None = None  # 或临时任务：直接给 prompt（不评判对错，只产出答案+trace）


def _default_agent_factory() -> Agent:
    return Agent(
        model=os.environ.get("AGENT_MODEL", "opencode-go/deepseek-v4.1-flash"),
        base_url=os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:3425/v1"),
        api_key=os.environ.get("OPENAI_API_KEY", "sk-local"),
    )


def create_app(
    agent_factory=_default_agent_factory,
    traces_dir: Path | None = None,
    tasks_path: Path | None = None,
) -> FastAPI:
    traces_dir = Path(traces_dir or TRACES_DIR)
    tasks_path = Path(tasks_path or TASKS_PATH)
    app = FastAPI(title="agent-evalkit service")

    @app.get("/health")
    def health() -> dict:
        try:
            n_tasks = len(load_jsonl(tasks_path))
        except Exception:
            n_tasks = 0
        return {"status": "ok", "tasks_total": n_tasks}

    @app.post("/run")
    def run(req: RunRequest) -> dict:
        if bool(req.task_id) == bool(req.prompt):
            raise HTTPException(422, "task_id 与 prompt 二选一")
        if req.task_id:
            tasks = {t["id"]: t for t in load_jsonl(tasks_path)}
            task = tasks.get(req.task_id)
            if task is None:
                raise HTTPException(404, f"找不到任务 {req.task_id}")
        else:
            task = {
                "id": "adhoc",
                "prompt": req.prompt,
                "expected_answer": None,
                "required_tools": [],
            }
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        trace_path = traces_dir / f"service-{run_id}.jsonl"
        agent = agent_factory()
        with TraceWriter(trace_path) as trace:
            result = agent.run(task, trace)
        payload = asdict(result)
        payload["run_id"] = run_id
        payload["trace_file"] = str(trace_path)
        return payload

    @app.get("/traces/{run_id}")
    def get_trace(run_id: str) -> dict:
        # run_id 只许文件名安全字符，防路径穿越
        if not run_id.replace("-", "").replace("_", "").isalnum():
            raise HTTPException(400, "非法 run_id")
        path = traces_dir / f"service-{run_id}.jsonl"
        if not path.exists():
            raise HTTPException(404, f"找不到 trace {run_id}")
        return {"run_id": run_id, "events": read_events(path)}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
