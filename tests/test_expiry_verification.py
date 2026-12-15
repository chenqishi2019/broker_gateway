import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from broker_gateway.client import GatewayClient
from test_execution import order, local_engine


async def test_verify_expired_requires_continuous_ledger(local_engine):
    engine, ref = local_engine
    client = GatewayClient(engine.settings, engine.store, engine)
    event = engine.store.pending_events(limit=1)[0]
    client.acked_seq = event["seq"]
    payload = json.dumps(event["payload"], sort_keys=True, separators=(",", ":"))
    checkpoint = hashlib.sha256((event["event_type"] + ":" + payload).encode()).hexdigest()
    now = datetime.now(timezone.utc)
    command = order(ref, expires_at=(now - timedelta(minutes=1)).isoformat())
    probe = dict(command, type="verify_expired", checkpoint_seq=event["seq"], checkpoint_hash=checkpoint)
    del probe["payload"]
    engine.handle = AsyncMock(side_effect=AssertionError("a probe reached trading"))
    queue = asyncio.Queue()
    worker = asyncio.create_task(client.execute(queue))
    try:
        before = engine.store.last_seq()
        for invalid in (dict(probe, checkpoint_hash="unrelated"), dict(probe, binding_epoch=2),
                        dict(probe, expires_at=(now + timedelta(minutes=1)).isoformat())):
            await queue.put(invalid)
        await queue.put(probe)
        await asyncio.wait_for(queue.join(), 2)
        [result] = engine.store.pending_events(before)
        assert result["payload"]["status"] == "expired"
        assert engine.store.get_command(command["command_id"]) is None
        engine.store.begin_command(dict(command, command_id="possibly-submitted"))
        uncertain = {"command_id": "possibly-submitted", "status": "unknown"}
        engine.store.finish_command("possibly-submitted", uncertain)
        before = engine.store.last_seq()
        await queue.put(dict(probe, command_id="possibly-submitted"))
        await asyncio.wait_for(queue.join(), 2)
        [result] = engine.store.pending_events(before)
        assert result["payload"] == uncertain
        engine.handle.assert_not_awaited()
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
