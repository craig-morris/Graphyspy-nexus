# GraphSpy connector contract status

Nexus is connected to a separately hosted, narrowly scoped, read-only health bridge on the GraphSpy VPS. The bridge is not a modification to the GraphSpy application and is not a general-purpose proxy.

## Deployed bridge contract

- Network: private WireGuard link between the two VPSs
- Nexus destination: the GraphSpy VPS tunnel address on port `8765`
- Method and path: `GET /health`
- Authentication: `X-Nexus-Connector-Key` shared secret
- Client restriction: only the Nexus tunnel peer is allowed
- Listener binding: the bridge listens only on the GraphSpy VPS WireGuard address
- Local check: tests TCP reachability of the existing GraphSpy listener on `127.0.0.1:5000`
- Response: normalized status only — `ok` or `unavailable`

The bridge does not forward the GraphSpy response body, accept browser-supplied URLs or request data, expose the GraphSpy listener publicly, or execute commands. Nexus displays the normalized health state through an authenticated API and uses a fixed background health-check task.

## Scope boundary

This integration confirms listener reachability only. It does not claim to validate GraphSpy application-level API functionality, authenticate to GraphSpy, launch scans, or perform assessments. Assessment execution remains disabled.

The bridge is a separate service on the GraphSpy VPS. The existing GraphSpy installation and repository remain unchanged. Any expansion of this interface requires a separate reviewed contract and explicit approval.
