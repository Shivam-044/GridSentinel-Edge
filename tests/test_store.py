"""Storage-layer concurrency tests."""
from concurrent.futures import ThreadPoolExecutor

from gateway.db import Store


def test_pending_command_is_claimed_only_once_under_concurrent_polling():
    store = Store(":memory:")
    expected_id = store.queue_command("B", "relay_off", "test")

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: store.next_command("B"), range(32)))

    claimed = [result for result in results if result is not None]
    assert claimed == [{"id": expected_id, "command": "relay_off", "text": "test"}]
    assert store.next_command("B") is None
    assert store.query("select state from commands where id=?", (expected_id,))[0]["state"] == "sent"
