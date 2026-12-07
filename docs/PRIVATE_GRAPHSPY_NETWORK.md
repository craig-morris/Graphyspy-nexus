# Private GraphSpy network plan

## Objective

Nexus is the public application. GraphSpy remains private on VPS 1. The browser must never connect directly to GraphSpy, and Nexus must not become an unrestricted reverse proxy for its web interface or API.

## Two-VPS layout

- VPS 1: existing GraphSpy service, bound to loopback or its WireGuard interface only.
- VPS 2: Nexus Frontserver, API, worker, PostgreSQL and Redis.
- Public ingress: HTTPS 443 to Nexus reverse proxy only.
- Private cross-VPS traffic: Nexus API to a narrowly scoped GraphSpy connector over WireGuard.

## Required controls

1. Establish a site-to-site WireGuard tunnel between VPS 1 and VPS 2.
2. Assign stable tunnel addresses from an unused private range.
3. Bind GraphSpy to loopback or its WireGuard address, never a public interface.
4. On VPS 1, permit the GraphSpy listener port only from the Nexus WireGuard address; deny public ingress.
5. On VPS 2, route the GraphSpy target through the WireGuard interface and restrict outbound access to that target and port.
6. Do not publish PostgreSQL or Redis ports to the host or public network.
7. Keep GraphSpy's browser UI unavailable through the public Nexus domain.
8. Never log authentication codes, credentials, cookies, or reusable tokens.

## Private route check

After the tunnel and firewall are configured by an authorized infrastructure operator, run the read-only check from VPS 2:

```bash
GRAPHSPY_WG_IP=10.80.0.1 WG_INTERFACE=wg0 GRAPHSPY_PORT=5000 bash deploy/check-private-graphspy.sh
```

Replace the example address, interface, and port with the actual configuration. The script checks that the destination is an RFC1918 private IPv4 address, the OS route uses the expected WireGuard interface, and the TCP listener is reachable. It does not alter firewall rules or GraphSpy, and it does not test HTTP/API behavior. Run a separate external reachability check from outside both VPSs to confirm the GraphSpy port is not publicly reachable.

## Connector contract status

The current Nexus connector is disabled by default. It expects a fixed GET `/health` path and an `X-Nexus-Connector-Key` shared-secret header. This is a proposed contract, not a verified feature of the existing GraphSpy application. Nexus rejects hostnames, non-RFC1918 addresses, and IPv6 targets; configure only a literal RFC1918 private IPv4 WireGuard IP. Do not enable the adapter until GraphSpy's actual read-only health interface and authentication behavior have been independently verified and explicitly approved.

The connector is not a general-purpose proxy. It accepts no browser-supplied URL, path, method, headers, or body. No GraphSpy repository changes are included in this work.
