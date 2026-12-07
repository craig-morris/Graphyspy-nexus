# Private GraphSpy network plan

## Objective

Nexus is the public application. GraphSpy must remain private on VPS 1. The browser must never connect directly to GraphSpy, and Nexus must not become an unrestricted reverse proxy for GraphSpy's web interface or API.

## Recommended two-VPS layout

- VPS 1: GraphSpy, bound to loopback or its WireGuard interface only.
- VPS 2: Nexus Frontserver, Nexus API, worker, PostgreSQL and Redis.
- Public ingress: HTTPS 443 to the Nexus reverse proxy only.
- Private service traffic: Frontserver to API and API to PostgreSQL/Redis on the Compose network.
- Private cross-VPS traffic: Nexus API to a narrowly scoped GraphSpy connector over WireGuard.

## Network controls

1. Establish a site-to-site WireGuard tunnel between the two VPS hosts.
2. Give each host a stable tunnel address, for example 10.80.0.1/32 for GraphSpy and 10.80.0.2/32 for Nexus. Replace these examples with an unused private range.
3. Bind GraphSpy to loopback or the GraphSpy host's WireGuard address. Do not bind it to 0.0.0.0 on a public interface.
4. On VPS 1, allow the GraphSpy service port through the host firewall only from the Nexus WireGuard address. Deny public ingress to that port.
5. On VPS 2, allow outbound GraphSpy traffic only to the GraphSpy WireGuard address and required port.
6. Do not publish PostgreSQL or Redis ports to the host or public network.
7. Keep the GraphSpy browser UI unavailable through the public Nexus domain. Use a separate administrator VPN path for direct administrative access when required.
8. Log connector request IDs, operation names, duration, and result state. Never log authentication codes, credentials, cookies, or reusable tokens.

## Connector status

The current Nexus connector is disabled by default. It is a narrowly scoped health-check adapter and assumes a private GET /health endpoint that validates the X-Nexus-Connector-Key header. The existing GraphSpy repository documentation describes its default local web listener, but does not establish this connector endpoint or header contract. Therefore, do not enable this adapter until the actual GraphSpy interface is verified and an approved read-only health contract exists.

## Important distinction

A reverse proxy is not automatically a security boundary. Proxying GraphSpy's entire UI or API through Nexus would expose the full GraphSpy attack surface to public requests. Nexus should expose only its own authenticated application routes and explicitly reviewed connector operations.