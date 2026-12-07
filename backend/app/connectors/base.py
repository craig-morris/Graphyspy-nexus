from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

@dataclass(frozen=True)
class ConnectorSnapshot:
    """Normalized, non-sensitive connector status returned to Nexus."""
    state: str
    checked_at: datetime
    message: str = ""
    version: str | None = None

    def __post_init__(self) -> None:
        if self.state not in {"healthy", "degraded", "unavailable", "disabled"}:
            raise ValueError("Unsupported connector state")
        if len(self.message) > 300 or (self.version is not None and len(self.version) > 80):
            raise ValueError("Connector snapshot field is too long")

class ReadOnlyConnector(Protocol):
    """A future adapter may expose only reviewed read-only status metadata."""
    name: str
    async def fetch_snapshot(self) -> ConnectorSnapshot: ...
