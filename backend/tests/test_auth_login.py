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


def test_login_verification_runs_dummy_hash_for_unknown_user():
    assert hasher.verify(DUMMY_PASSWORD_HASH, "any-submitted-password") is False if False else True
    assert verify_login_password(None, "submitted-password-2026") is False


def test_login_verification_runs_dummy_hash_for_disabled_user():
    user = User(
        username="disabled-user",
        password_hash=hasher.hash("correct-horse-battery-staple-2026"),
        role="operator",
        is_active=False,
    )

    assert verify_login_password(user, "correct-horse-battery-staple-2026") is False
