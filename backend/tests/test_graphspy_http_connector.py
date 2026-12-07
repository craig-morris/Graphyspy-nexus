import asyncio
import httpx

from app.connectors.http import GraphSpyHttpConnector


def test_health_connector_uses_only_fixed_health_path_and_shared_secret():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("X-Nexus-Connector-Key")
        return httpx.Response(200, json={"status": "ok"})

    async def run():
        connector = GraphSpyHttpConnector("http://10.80.0.1:8080", "x" * 40)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            # The adapter owns its own client; test its request contract via the real mock transport
            original = httpx.AsyncClient
            class MockedClient:
                def __init__(self, **kwargs):
                    self.client = original(transport=httpx.MockTransport(handler), **kwargs)
                async def __aenter__(self):
                    await self.client.__aenter__()
                    return self.client
                async def __aexit__(self, *args):
                    return await self.client.__aexit__(*args)
            import app.connectors.http as module
            module.httpx.AsyncClient = MockedClient
            try:
                return await connector.fetch_snapshot()
            finally:
                module.httpx.AsyncClient = original

    snapshot = asyncio.run(run())
    assert snapshot.state == "healthy"
    assert seen["url"] == "http://10.80.0.1:8080/health"
    assert seen["key"] == "x" * 40


def test_connector_rejects_user_controlled_paths_and_short_secrets():
    for url, secret in [
        ("https://engine.example/path", "x" * 40),
        ("https://user:pass@engine.example", "x" * 40),
        ("https://engine.example", "short"),
    ]:
        try:
            GraphSpyHttpConnector(url, secret)
        except ValueError:
            pass
        else:
            raise AssertionError("Unsafe connector configuration was accepted")



def test_connector_rejects_public_and_hostname_targets():
    for url in ["https://graphspy.example", "http://8.8.8.8:5000", "http://127.0.0.1:5000", "http://100.64.0.1:5000", "http://192.0.2.10:5000", "http://[fd00::1]:5000"]:
        try:
            GraphSpyHttpConnector(url, "x" * 40)
        except ValueError:
            pass
        else:
            raise AssertionError("Non-private connector target was accepted")



def test_connector_accepts_only_rfc1918_private_ipv4_ranges():
    for url in ["http://10.80.0.1:5000", "http://172.16.10.2:5000", "http://192.168.50.2:5000"]:
        connector = GraphSpyHttpConnector(url, "x" * 40)
        assert connector.base_url == url
