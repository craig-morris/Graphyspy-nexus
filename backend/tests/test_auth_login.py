from argon2 import PasswordHasher

from app.main import DUMMY_PASSWORD_HASH, User, hasher, verify_login_password


def test_login_verification_accepts_active_user_with_correct_password():
    password = "correct-horse-battery-staple-2026"
    user = User(
        username="active-user",
        password_hash=hasher.hash(password),
        role="operator",
        is_active=True,
    )

    assert verify_login_password(user, password) is True


def test_login_verification_rejects_wrong_password():
    user = User(
        username="active-user",
        password_hash=hasher.hash("correct-horse-battery-staple-2026"),
        role="operator",
        is_active=True,
    )

    assert verify_login_password(user, "incorrect-password-2026") is False


def test_unknown_user_uses_dummy_hash(monkeypatch):
    calls = []
    monkeypatch.setattr(PasswordHasher, "verify", lambda self, encoded, password: calls.append((encoded, password)) or False)

    assert verify_login_password(None, "submitted-password-2026") is False
    assert calls == [(DUMMY_PASSWORD_HASH, "submitted-password-2026")]


def test_disabled_user_uses_dummy_hash(monkeypatch):
    user = User(
        username="disabled-user",
        password_hash="must-not-be-checked",
        role="operator",
        is_active=False,
    )
    calls = []
    monkeypatch.setattr(PasswordHasher, "verify", lambda self, encoded, password: calls.append((encoded, password)) or False)

    assert verify_login_password(user, "submitted-password-2026") is False
    assert calls == [(DUMMY_PASSWORD_HASH, "submitted-password-2026")]
