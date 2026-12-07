"""Narrow GraphSpy connector: a single configured health read, never a raw proxy."""
from datetime import datetime, timezone
import ipaddress
from urllib.parse import urlsplit

import httpx

from .base import ConnectorSnapshot


class GraphSpyHttpConnector:
    name = "graphspy"

    def __init__(self, base_url: str, shared_secret: str, timeout_seconds: float = 3.0):
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            raise ValueError("GraphSpy base URL must be an absolute HTTP(S) URL")
        try:
            address = ipaddress.ip_address(parsed.hostname)
        except ValueError as exc:
            raise ValueError("GraphSpy base URL must use a literal private WireGuard IP address") from exc
        if not address.is_private or address.is_loopback or address.is_link_local or address.is_multicast or address.is_reserved:
            raise ValueError("GraphSpy base URL must use a private, non-loopback WireGuard IP address")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("GraphSpy base URL must not contain credentials, query, or fragment")
        if parsed.path not in {"", "/"}:
            raise ValueError("GraphSpy base URL must not include a path")
        if not shared_secret or len(shared_secret) < 32:
            raise ValueError("GraphSpy connector secret must contain at least 32 characters")
        self.base_url = base_url.rstrip("/")
        self.shared_secret = shared_secret
        self.timeout_seconds = max(1.0, min(float(timeout_seconds), 5.0))

    async def fetch_snapshot(self) -> ConnectorSnapshot:
        checked = datetime.now(timezone.utc)
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout_seconds),
                follow_redirects=False,
                trust_env=False,
                limits=httpx.Limits(max_connections=2, max_keepalive_connections=1),
            ) as client:
                response = await client.get(
                    self.base_url + "/health",
                    headers={"X-Nexus-Connector-Key": self.shared_secret, "Accept": "application/json"},
                )
            if response.status_code == 200:
                return ConnectorSnapshot(
                    state="healthy",
                    checked_at=checked,
                    message="GraphSpy health endpoint responded successfully.",
                )
            if response.status_code in {401, 403}:
                return ConnectorSnapshot(
                    state="degraded",
                    checked_at=checked,
                    message="GraphSpy connector authentication was rejected.",
                )
            return ConnectorSnapshot(
                state="degraded",
                checked_at=checked,
                message=f"GraphSpy health endpoint returned HTTP {response.status_code}.",
            )
        except (httpx.TimeoutException, httpx.NetworkError, httpx.InvalidURL):
            return ConnectorSnapshot(
                state="unavailable",
                checked_at=checked,
                message="GraphSpy could not be reached within the configured timeout.",
            )
