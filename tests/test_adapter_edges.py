"""adapter 缺字段边界：harness 事件没有 message/model 时不能崩。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapt_harness_trace import adapt_events  # noqa: E402


def test_llm_reply_without_message_key():
    out = adapt_events([{"event": "start", "t": 1.0},
                        {"event": "llm_reply", "step": 1, "t": 2.0}], task_id="t1")
    reply = [e for e in out if e["event"] == "llm_call"][0]
    assert reply["content"] == ""
    assert reply["tool_calls"] == []


def test_start_without_model_does_not_invent_one():
    out = adapt_events([{"event": "start"}], task_id="t1")
    assert "model" not in out[0]


def test_start_model_propagates_to_later_reply():
    out = adapt_events([{"event": "start", "model": "m1"},
                        {"event": "llm_reply", "step": 1, "message": {"content": "hi"}}],
                       task_id="t1")
    reply = [e for e in out if e["event"] == "llm_call"][0]
    assert reply["model"] == "m1"


def test_missing_trace_id_gets_generated():
    out = adapt_events([{"event": "start"}], task_id="t1")
    assert isinstance(out[0]["trace_id"], str) and out[0]["trace_id"]
