import asyncio
import pytest
from app.connectors.base import ConnectorSnapshot
from app.connectors.disabled import DisabledConnector

def test_graphspy_connector_is_disabled_by_default():
    snapshot = asyncio.run(DisabledConnector().fetch_snapshot())
    assert snapshot.state == "disabled"
    assert "not configured" in snapshot.message

def test_snapshot_rejects_unrecognized_state():
    from datetime import datetime, timezone
    with pytest.raises(ValueError):
        ConnectorSnapshot(state="running", checked_at=datetime.now(timezone.utc))
