#!/usr/bin/env bash
# Read-only VPS 2 deployment preflight. Does not install packages or start services.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ENV_FILE="${ENV_FILE:-deploy/.env}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing $ENV_FILE. Create it from deploy/.env.example first." >&2
  exit 1
fi
if [[ "$(stat -c '%a' "$ENV_FILE")" != "600" ]]; then
  echo "$ENV_FILE must have permissions 600 (run chmod 600 $ENV_FILE)." >&2
  exit 1
fi
command -v docker >/dev/null 2>&1 || { echo "Docker is not installed." >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Docker Compose plugin is not installed." >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker daemon is not running or current user lacks access." >&2; exit 1; }

# Validate secrets and production-safe defaults without printing their values.
python3 - "$ENV_FILE" <<'PY'
import re
import sys
from pathlib import Path

values = {}
for raw in Path(sys.argv[1]).read_text().splitlines():
    line = raw.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    values[key.strip()] = value.strip().strip("'").strip('"')

errors = []
for key in ("POSTGRES_PASSWORD", "BOOTSTRAP_TOKEN"):
    value = values.get(key, "")
    if not re.fullmatch(r"[0-9a-fA-F]{64,}", value):
        errors.append(f"{key} must be a random hexadecimal value of at least 64 characters (use openssl rand -hex 32)")
if values.get("POSTGRES_PASSWORD") == values.get("BOOTSTRAP_TOKEN"):
    errors.append("POSTGRES_PASSWORD and BOOTSTRAP_TOKEN must be different")
if values.get("COOKIE_SECURE", "true").lower() != "true":
    errors.append("COOKIE_SECURE must be true")
origin = values.get("FRONTEND_ORIGIN", "")
if not origin.startswith("https://") or origin == "https://":
    errors.append("FRONTEND_ORIGIN must be the final HTTPS Nexus origin")
if values.get("GRAPHSPY_CONNECTOR_ENABLED", "false").lower() != "false":
    errors.append("GraphSpy connector must remain disabled until private networking and its API contract are verified")
port = values.get("HTTP_PORT", "8080")
if not re.fullmatch(r"[0-9]{1,5}", port) or not 1024 <= int(port) <= 65535:
    errors.append("HTTP_PORT must be an unprivileged TCP port between 1024 and 65535")
if errors:
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    raise SystemExit(1)
PY

# Compose must resolve cleanly, and only the frontserver may publish a host port.
docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml config --format json |
python3 -c '
import json, sys
cfg = json.load(sys.stdin)
services = cfg.get("services", {})
expected = {"db", "redis", "backend", "worker", "frontserver"}
if set(services) != expected:
    raise SystemExit("Unexpected Compose service set; review deploy/compose.yaml.")
for name in ("db", "redis", "backend", "worker"):
    if services[name].get("ports"):
        raise SystemExit(f"{name} must not publish host ports.")
ports = services["frontserver"].get("ports", [])
if len(ports) != 1 or ports[0].get("host_ip") != "127.0.0.1":
    raise SystemExit("Frontserver must publish exactly one loopback-only host port.")
'
echo "VPS 2 preflight passed. Secrets were not displayed; no services were started or changed."
