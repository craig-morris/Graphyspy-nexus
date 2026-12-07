from fastapi import HTTPException
import pytest

from app.main import User, require_role


def test_admin_role_is_accepted():
    user = User(username="owner", password_hash="unused", role="admin", is_active=True)
    assert require_role((user, object()), "admin")[0] is user


@pytest.mark.parametrize("role", ["operator", "viewer"])
def test_non_admin_roles_are_rejected_from_admin_actions(role):
    user = User(username="staff", password_hash="unused", role=role, is_active=True)
    with pytest.raises(HTTPException) as exc:
        require_role((user, object()), "admin")
    assert exc.value.status_code == 403


def test_role_allowlist_accepts_operator_and_admin():
    operator = User(username="operator", password_hash="unused", role="operator", is_active=True)
    admin = User(username="admin", password_hash="unused", role="admin", is_active=True)
    assert require_role((operator, object()), "admin", "operator")[0] is operator
    assert require_role((admin, object()), "admin", "operator")[0] is admin



def test_password_change_requires_strong_new_password():
    from pydantic import ValidationError
    from app.main import PasswordChange

    with pytest.raises(ValidationError):
        PasswordChange(current_password="current-password", new_password="too-short")
    payload = PasswordChange(
        current_password="current-password",
        new_password="a-different-password-123",
    )
    assert len(payload.new_password) >= 14
