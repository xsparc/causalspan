import asyncio

import pytest

from causalspan import AgentTracer
from causalspan.reader import load_traces
from causalspan.replay import RecordedToolError, Replay, ReplayError


def test_async_results_and_failures_replay_in_order(tmp_path):
    path = tmp_path / "calls.jsonl"
    calls = []

    async def lookup(key):
        calls.append(key)
        await asyncio.sleep(0)
        if key < 0:
            raise LookupError("private failure detail")
        return {"key": key}

    async def record(tracer):
        with tracer.agent("agent"):
            assert await tracer.call_tool_async("lookup", lookup, {"key": 2}) == {"key": 2}
            with pytest.raises(LookupError):
                await tracer.call_tool_async("lookup", lookup, {"key": -1})
            with pytest.raises(ValueError):
                await tracer.call_tool_async("lookup", lookup, [])

    with AgentTracer(path, capture_payloads=True) as tracer:
        asyncio.run(record(tracer))
    replay = Replay(path)
    assert replay.call("lookup", {"key": 2}) == {"key": 2}
    with pytest.raises(RecordedToolError):
        replay.call("lookup", {"key": -1})
    replay.assert_complete()
    assert calls == [2, -1]
    assert "private failure detail" not in path.read_text()


def test_concurrent_and_cancelled_calls_keep_spans_and_privacy(tmp_path):
    path = tmp_path / "overlap.jsonl"

    async def record(tracer):
        started = asyncio.Event()
        release = asyncio.Event()

        async def wait(value):
            started.set()
            await release.wait()
            return value

        with tracer.agent("agent"):
            first = asyncio.create_task(tracer.call_tool_async("wait", wait, {"value": "private"}))
            await started.wait()
            started.clear()
            second = asyncio.create_task(tracer.call_tool_async("wait", wait, {"value": "private"}))
            await started.wait()
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            release.set()
            assert await second == "private"
            assert await tracer.call_tool_async("wait", wait, {"value": "private"}) == "private"

    with AgentTracer(path) as tracer:
        asyncio.run(record(tracer))
    tools = sorted(
        (s for s in load_traces(path) if s.operation == "execute_tool"),
        key=lambda s: s.attributes["causalspan.tool.sequence"],
    )
    assert [s.attributes.get("causalspan.tool.overlap", False) for s in tools] == [
        True,
        True,
        False,
    ]
    assert tools[0].attributes["error.type"] == "CancelledError"
    assert "private" not in path.read_text()
    with pytest.raises(ReplayError, match="overlapping"):
        Replay(path)
