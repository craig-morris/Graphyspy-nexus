from datetime import datetime, timezone
from .base import ConnectorSnapshot

class DisabledConnector:
    name = "graphspy"

    async def fetch_snapshot(self) -> ConnectorSnapshot:
        return ConnectorSnapshot(
            state="disabled",
            checked_at=datetime.now(timezone.utc),
            message="GraphSpy connector is not configured or enabled.",
        )
