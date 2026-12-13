"""Tests for admin role protection, book CRUD, analytics, user management, and audit logs."""

from app.extensions import db
from app.models import AdminLog, Book, User
from tests.conftest import extract_csrf
from tests.test_auth import login_as


def test_non_admin_gets_403_on_admin_routes(client, sample_data):
    """Standard reader accounts cannot access admin dashboard or book management."""
    login_as(client, "reader_one", "ReaderPass123!")
    assert client.get("/admin/").status_code == 403
    assert client.get("/admin/books/new").status_code == 403
    assert client.get("/admin/users").status_code == 403


def test_admin_dashboard_and_book_crud_logged(client, sample_data, app):
    """Admin can view analytics and create, edit, and delete books with audit logs."""
    login_as(client, "admin_mohit", "AdminPass123!")

    dash = client.get("/admin/")
    assert dash.status_code == 200
    assert b"Total Books" in dash.data
    assert b"genreChart" in dash.data
    assert b"regChart" in dash.data
    assert b"ratingChart" in dash.data

    # Admin book search and genre filtering
    filtered_dash = client.get("/admin/?q=Dune&genre=Science+Fiction")
    assert filtered_dash.status_code == 200
    assert b"Dune Chronicles" in filtered_dash.data
    assert b"Arcane Kingdom" not in filtered_dash.data

    # Create book
    new_page = client.get("/admin/books/new")
    token = extract_csrf(new_page.data)
    create_resp = client.post(
        "/admin/books/new",
        data={
            "csrf_token": token,
            "title": "Neuromancer",
            "author": "William Gibson",
            "genre": "Science Fiction",
            "language": "English",
            "pages": 271,
            "pub_year": 1984,
            "isbn": "9780441569595",
            "cover_url": "",
            "description": "A washed-up computer hacker is hired for one last cyberspace heist.",
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert b"Neuromancer" in create_resp.data

    with app.app_context():
        created = Book.query.filter_by(title="Neuromancer").first()
        assert created is not None
        assert created.cover_url.endswith(".svg")
        book_id = created.id

    # Edit book
    edit_page = client.get(f"/admin/books/{book_id}/edit")
    edit_token = extract_csrf(edit_page.data)
    edit_resp = client.post(
        f"/admin/books/{book_id}/edit",
        data={
            "csrf_token": edit_token,
            "title": "Neuromancer (Anniversary)",
            "author": "William Gibson",
            "genre": "Science Fiction",
            "language": "English",
            "pages": 288,
            "pub_year": 1984,
            "isbn": "9780441569595",
            "cover_url": "",
            "description": "Cyberpunk classic about Case and Molly in Chiba City and cyberspace.",
        },
        follow_redirects=True,
    )
    assert b"Neuromancer (Anniversary)" in edit_resp.data

    # Delete book
    dash2 = client.get("/admin/")
    del_token = extract_csrf(dash2.data)
    del_resp = client.post(
        f"/admin/books/{book_id}/delete",
        data={"csrf_token": del_token},
        follow_redirects=True,
    )
    assert b"has been removed" in del_resp.data

    with app.app_context():
        actions = [log.action for log in AdminLog.query.all()]
        assert "CREATE_BOOK" in actions
        assert "UPDATE_BOOK" in actions
        assert "DELETE_BOOK" in actions


def test_admin_can_toggle_role_and_reset_user_password(client, sample_data, app):
    """Admin can promote a user and reset another user's password."""
    login_as(client, "admin_mohit", "AdminPass123!")

    with app.app_context():
        reader = User.query.filter_by(username="reader_one").first()
        reader_id = reader.id

    users_page = client.get("/admin/users")
    token = extract_csrf(users_page.data)
    toggle_resp = client.post(
        f"/admin/users/{reader_id}/toggle-admin",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert b"promoted to Admin" in toggle_resp.data

    users_page2 = client.get("/admin/users")
    token2 = extract_csrf(users_page2.data)
    reset_resp = client.post(
        f"/admin/users/{reader_id}/reset-password",
        data={"csrf_token": token2, "new_password": "AdminSetPass99!"},
        follow_redirects=True,
    )
    assert b"Password reset successfully" in reset_resp.data

    with app.app_context():
        updated = db.session.get(User, reader_id)
        assert updated.is_admin is True
        assert updated.check_password("AdminSetPass99!")
