"""Tests for authentication, CSRF protection, profile updates, and password reset."""

from app.models import User
from tests.conftest import extract_csrf


def login_as(client, identifier: str, password: str):
    """Helper to sign in through the login form with a valid CSRF token."""
    get_resp = client.get("/auth/login")
    token = extract_csrf(get_resp.data)
    return client.post(
        "/auth/login",
        data={"csrf_token": token, "identifier": identifier, "password": password},
        follow_redirects=True,
    )


def test_registration_and_login_flow(client, app):
    """New users can register, get hashed passwords, and log in."""
    reg_page = client.get("/auth/register")
    assert reg_page.status_code == 200
    token = extract_csrf(reg_page.data)

    resp = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "username": "mohit_test",
            "email": "mohit@test.com",
            "favorite_genre": "Science Fiction",
            "password": "StrongPassword1!",
            "confirm_password": "StrongPassword1!",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Your account has been created" in resp.data

    with app.app_context():
        user = User.query.filter_by(username="mohit_test").first()
        assert user is not None
        assert user.password_hash != "StrongPassword1!"
        assert user.check_password("StrongPassword1!")

    login_resp = login_as(client, "mohit_test", "StrongPassword1!")
    assert login_resp.status_code == 200
    assert b"Welcome back, mohit_test!" in login_resp.data


def test_invalid_login_returns_401(client, sample_data):
    """Wrong password fails login with 401 and warning message."""
    get_resp = client.get("/auth/login")
    token = extract_csrf(get_resp.data)
    resp = client.post(
        "/auth/login",
        data={
            "csrf_token": token,
            "identifier": "reader_one",
            "password": "WrongPassword99!",
        },
    )
    assert resp.status_code == 401
    assert b"Invalid username/email or password" in resp.data


def test_protected_routes_require_login(client, sample_data):
    """Unauthenticated access to profile or list endpoints redirects to login."""
    profile_resp = client.get("/auth/profile", follow_redirects=False)
    assert profile_resp.status_code == 302
    assert "/auth/login" in profile_resp.headers["Location"]


def test_csrf_protection_enforced(client, sample_data):
    """POST request without a CSRF token is rejected with 400 Bad Request."""
    resp = client.post(
        "/auth/login",
        data={"identifier": "reader_one", "password": "ReaderPass123!"},
    )
    assert resp.status_code == 400


def test_profile_update_and_password_change(client, sample_data, app):
    """Logged-in user can update bio/genre and change password."""
    login_as(client, "reader_one", "ReaderPass123!")

    prof_page = client.get("/auth/profile")
    assert prof_page.status_code == 200
    token = extract_csrf(prof_page.data)

    update_resp = client.post(
        "/auth/profile",
        data={
            "csrf_token": token,
            "email": "updated_reader@example.com",
            "favorite_genre": "Technology",
            "bio": "I love clean architecture.",
        },
        follow_redirects=True,
    )
    assert b"Your profile settings have been updated." in update_resp.data

    pw_page = client.get("/auth/profile")
    pw_token = extract_csrf(pw_page.data)
    pw_resp = client.post(
        "/auth/change-password",
        data={
            "csrf_token": pw_token,
            "current_password": "ReaderPass123!",
            "new_password": "NewSecurePass456!",
            "confirm_new_password": "NewSecurePass456!",
        },
        follow_redirects=True,
    )
    assert b"Your password has been updated securely." in pw_resp.data

    with app.app_context():
        user = User.query.filter_by(username="reader_one").first()
        assert user.email == "updated_reader@example.com"
        assert user.favorite_genre == "Technology"
        assert user.check_password("NewSecurePass456!")


def test_password_reset_token_flow(client, sample_data, app):
    """Token-based password reset validates signed token and updates password."""
    with app.app_context():
        user = User.query.filter_by(username="reader_one").first()
        reset_token = user.get_reset_token()

    reset_get = client.get(f"/auth/reset-password/{reset_token}")
    assert reset_get.status_code == 200
    csrf_tok = extract_csrf(reset_get.data)

    reset_post = client.post(
        f"/auth/reset-password/{reset_token}",
        data={
            "csrf_token": csrf_tok,
            "password": "ResetPassword789!",
            "confirm_password": "ResetPassword789!",
        },
        follow_redirects=True,
    )
    assert b"Your password has been reset." in reset_post.data

    with app.app_context():
        user = User.query.filter_by(username="reader_one").first()
        assert user.check_password("ResetPassword789!")
