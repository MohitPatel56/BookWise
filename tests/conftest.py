"""Pytest fixtures and helpers for BookWise test suite."""

import re
import pytest

from app import create_app
from app.extensions import db
from app.models import Book, Review, User


def extract_csrf(html_bytes: bytes) -> str:
    """Extract CSRF token value from rendered HTML form."""
    text = html_bytes.decode("utf-8", errors="ignore")
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', text)
    if not match:
        match = re.search(r'value="([^"]+)"[^>]*name="csrf_token"', text)
    assert match is not None, "CSRF token not found in HTML response"
    return match.group(1)


@pytest.fixture()
def app():
    """Create a fresh application instance with an in-memory SQLite database."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return Flask test client."""
    return app.test_client()


@pytest.fixture()
def sample_data(app):
    """Populate minimal users and diverse books for testing."""
    admin = User(
        username="admin_mohit",
        email="admin@example.com",
        is_admin=True,
        favorite_genre="Science Fiction",
    )
    admin.set_password("AdminPass123!")

    reader = User(
        username="reader_one",
        email="reader1@example.com",
        is_admin=False,
        favorite_genre="Fantasy",
    )
    reader.set_password("ReaderPass123!")

    peer = User(
        username="reader_two",
        email="reader2@example.com",
        is_admin=False,
        favorite_genre="Science Fiction",
    )
    peer.set_password("ReaderPass123!")

    b1 = Book(
        title="Dune Chronicles",
        author="Frank Herbert",
        genre="Science Fiction",
        language="English",
        pages=600,
        pub_year=1965,
        description="Desert planet politics, spice ecology, and interstellar prophecy.",
    )
    b2 = Book(
        title="Starship Odyssey",
        author="Arthur Clarke",
        genre="Science Fiction",
        language="English",
        pages=420,
        pub_year=1972,
        description="Deep space exploration, planet ecology, and interstellar discovery.",
    )
    b3 = Book(
        title="Arcane Kingdom",
        author="Patrick Rothfuss",
        genre="Fantasy",
        language="English",
        pages=550,
        pub_year=2007,
        description="A gifted wizard learns ancient magic and music at the university.",
    )
    b4 = Book(
        title="Godan",
        author="Munshi Premchand",
        genre="Classics",
        language="Hindi",
        pages=368,
        pub_year=1936,
        description="A classic Hindi novel portraying rural resilience and human dignity.",
    )

    db.session.add_all([admin, reader, peer, b1, b2, b3, b4])
    db.session.flush()

    db.session.add(
        Review(
            user_id=peer.id,
            book_id=b1.id,
            rating=5,
            review_text="Phenomenal science fiction worldbuilding.",
        )
    )
    db.session.add(
        Review(
            user_id=peer.id,
            book_id=b2.id,
            rating=5,
            review_text="Brilliant cosmic science fiction adventure.",
        )
    )
    db.session.commit()

    return {
        "admin": admin,
        "reader": reader,
        "peer": peer,
        "books": [b1, b2, b3, b4],
    }
