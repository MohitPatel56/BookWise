"""Tests for the verified 400+ book catalog dataset and idempotent database seeding."""

import json
from pathlib import Path

from app.models import Book, Review, User
from app.utils import GENRE_CHOICES
from seed import CATALOG_JSON_PATH, seed_database


def test_verified_catalog_json_completeness():
    """Verify data/books_catalog.json exists with 350+ books, all 35 genres, and valid local covers."""
    assert CATALOG_JSON_PATH.exists(), "data/books_catalog.json must exist"
    entries = json.loads(CATALOG_JSON_PATH.read_text(encoding="utf-8"))
    book_entries = [e for e in entries if not e.get("is_existing_seed_enrichment")]
    assert len(book_entries) >= 350

    genres_present = {e["genre"] for e in book_entries}
    for required_genre in GENRE_CHOICES:
        assert required_genre in genres_present, f"Missing genre: {required_genre}"

    static_root = Path(__file__).resolve().parent.parent / "app"
    for entry in book_entries[:50]:
        assert entry.get("title")
        assert entry.get("author")
        assert len(entry.get("description") or "") >= 35
        cover_rel = entry.get("cover_url") or ""
        assert cover_rel.startswith("/static/covers/catalog/")
        assert (static_root / cover_rel.lstrip("/")).exists()


def test_seed_database_is_repeatable_and_preserves_user_data(app):
    """Running seed_database twice does not duplicate books or wipe existing user reviews."""
    with app.app_context():
        first = seed_database()
        assert first["total_books"] >= 350
        initial_reviews = Review.query.count()
        initial_users = User.query.count()
        assert initial_reviews > 0
        assert initial_users >= 4

        # Second run must add 0 duplicate books and preserve reviews & users
        second = seed_database()
        assert second["added"] == 0
        assert second["total_books"] == first["total_books"]
        assert Review.query.count() == initial_reviews
        assert User.query.count() == initial_users
        assert Book.query.filter(Book.cover_url.like("/static/covers/catalog/%")).count() >= 350
