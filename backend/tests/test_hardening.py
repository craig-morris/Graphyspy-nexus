from types import SimpleNamespace

from app.hardening import client_address


def request(peer: str, forwarded: str = ""):
    return SimpleNamespace(
        headers={"x-forwarded-for": forwarded} if forwarded else {},
        client=SimpleNamespace(host=peer),
    )


def test_client_address_uses_valid_forwarded_ip_from_proxy_path():
    assert client_address(request("172.20.0.4", "203.0.113.18")) == "203.0.113.18"


def test_client_address_ignores_invalid_forwarded_value():
    assert client_address(request("172.20.0.4", "not-an-ip")) == "172.20.0.4"


def test_client_address_uses_first_address_if_forwarded_chain_present():
    assert client_address(request("172.20.0.4", "203.0.113.18, 172.20.0.1")) == "203.0.113.18"
