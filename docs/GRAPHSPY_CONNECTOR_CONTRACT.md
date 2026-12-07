# GraphSpy connector contract status

Nexus currently contains a disabled-by-default HTTP adapter for one purpose: retrieving a minimal GraphSpy health state over the private host-to-host network.

Expected adapter contract:

- Method: GET
- Path: /health
- Header: X-Nexus-Connector-Key containing a shared secret of at least 32 characters
- Timeout: configurable, capped at five seconds
- Redirects: disabled
- Response handling: HTTP status only; response body is not forwarded to the browser
- Browser API: authenticated Nexus session required; returns only normalized state, timestamp, and generic message

**This is a proposed contract, not a claim about the existing GraphSpy application.** The GraphSpy repository's documented default is a local web listener on port 5000; its documentation does not confirm this health endpoint or header. The Nexus adapter now also requires a literal RFC1918 private IPv4 WireGuard address (not a hostname, shared-address, documentation, or public IP). It therefore remains disabled and is not production-ready until the actual existing engine interface and private route are verified. No changes have been made to GraphSpy.

The adapter is deliberately not a general-purpose HTTP proxy. It does not accept browser-supplied URLs, paths, methods, headers, or request bodies.