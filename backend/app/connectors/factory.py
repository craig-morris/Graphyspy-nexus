"""Environment-driven connector selection; disabled unless explicitly configured."""
import os

from .disabled import DisabledConnector
from .http import GraphSpyHttpConnector


def get_graphspy_connector():
    enabled = os.getenv("GRAPHSPY_CONNECTOR_ENABLED", "false").strip().lower() == "true"
    if not enabled:
        return DisabledConnector()
    base_url = os.getenv("GRAPHSPY_BASE_URL", "").strip()
    secret = os.getenv("GRAPHSPY_CONNECTOR_SECRET", "")
    timeout = float(os.getenv("GRAPHSPY_REQUEST_TIMEOUT_SECONDS", "3"))
    return GraphSpyHttpConnector(base_url, secret, timeout)
