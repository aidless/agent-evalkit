"""服务层冒烟：桩 LLM 走 calc 工具链，/run 产出答案，/traces 可回读。

缺 fastapi 时整组 skip（核心零依赖路径不受影响）。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    raise unittest.SkipTest("fastapi 未安装，跳过服务层测试")

from evalkit.agent import Agent  # noqa: E402
from evalkit.llm import LLMResult  # noqa: E402
from service.app import create_app  # noqa: E402


def _result(message, finish="tool_calls"):
    return LLMResult(
        message=message,
        latency_ms=1.0,
        attempts=1,
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
        cost=0.0,
        finish_reason=finish,
    )


class StubLLM:
    """第1轮调 calc(2+3*4)，第2轮按工具结果收尾输出 14。"""

    def __init__(self):
        self.calls = 0

    def __call__(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return _result(
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"id": "c1", "function": {"name": "calc", "arguments": '{"expr": "2+3*4"}'}}
                    ],
                }
            )
        return _result({"role": "assistant", "content": "14", "tool_calls": None}, finish="stop")


class TestService(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.traces = Path(self._td.name)
        stub = StubLLM()

        def factory():
            return Agent(model="stub", base_url="http://x", api_key="k", llm_fn=stub)

        self.client = TestClient(create_app(agent_factory=factory, traces_dir=self.traces))
        self.stub = stub

    def tearDown(self):
        self._td.cleanup()

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")
        self.assertGreater(r.json()["tasks_total"], 0)

    def test_run_adhoc_prompt(self):
        r = self.client.post("/run", json={"prompt": "2+3*4等于几？必须用calc"})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["final_answer"], "14")
        self.assertEqual(body["tools_called"], ["calc"])
        # trace 可按 run_id 回读，且含 tool_call 事件
        tr = self.client.get(f"/traces/{body['run_id']}")
        self.assertEqual(tr.status_code, 200)
        events = [e["event"] for e in tr.json()["events"]]
        self.assertIn("tool_call", events)
        self.assertIn("final", events)

    def test_run_requires_exactly_one_source(self):
        self.assertEqual(self.client.post("/run", json={}).status_code, 422)
        both = self.client.post("/run", json={"task_id": "calc-01", "prompt": "x"})
        self.assertEqual(both.status_code, 422)

    def test_unknown_task_404_and_bad_run_id_400(self):
        self.assertEqual(self.client.post("/run", json={"task_id": "不存在的题"}).status_code, 404)
        self.assertEqual(self.client.get("/traces/%20etc").status_code, 400)

    def test_missing_trace_404(self):
        self.assertEqual(self.client.get("/traces/20260101000000000000").status_code, 404)


if __name__ == "__main__":
    unittest.main()
