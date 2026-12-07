#!/usr/bin/env bash
set -Eeuo pipefail
: "${GRAPHSPY_WG_IP:?Set GRAPHSPY_WG_IP to the GraphSpy WireGuard IPv4 address}"
: "${WG_INTERFACE:?Set WG_INTERFACE to the Nexus WireGuard interface, e.g. wg0}"
: "${GRAPHSPY_PORT:?Set GRAPHSPY_PORT to the existing GraphSpy listener port}"
python3 - "$GRAPHSPY_WG_IP" <<'PY'
import ipaddress, sys
ip = ipaddress.ip_address(sys.argv[1])
allowed = (ipaddress.ip_network("10.0.0.0/8"), ipaddress.ip_network("172.16.0.0/12"), ipaddress.ip_network("192.168.0.0/16"))
if not isinstance(ip, ipaddress.IPv4Address) or not any(ip in network for network in allowed):
    raise SystemExit("GraphSpy target must be an RFC1918 private IPv4 WireGuard address.")
PY
ROUTE="$(ip route get "$GRAPHSPY_WG_IP")"
if ! grep -Eq "(^| )dev $WG_INTERFACE( |$)" <<<"$ROUTE"; then
  echo "Route does not use expected WireGuard interface $WG_INTERFACE: $ROUTE" >&2
  exit 1
fi
if ! command -v nc >/dev/null 2>&1; then echo "Install netcat-openbsd before running this check." >&2; exit 2; fi
if ! nc -z -w 3 "$GRAPHSPY_WG_IP" "$GRAPHSPY_PORT"; then
  echo "GraphSpy TCP listener is not reachable over the expected private route." >&2
  exit 1
fi
echo "Private route and TCP reachability verified: $GRAPHSPY_WG_IP:$GRAPHSPY_PORT via $WG_INTERFACE."
echo "This does NOT verify an HTTP health endpoint, shared-secret header, or GraphSpy API semantics."
