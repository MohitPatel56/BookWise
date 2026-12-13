"""Tests for TF-IDF content-based, collaborative filtering, and 5-tier fallback recommendations."""

from app.extensions import db
from app.models import Book, Review, User
from app.recommender import get_personalized_recommendations, get_similar_books


def test_content_based_similar_books(app, sample_data):
    """TF-IDF cosine similarity ranks Starship Odyssey closest to Dune Chronicles."""
    with app.app_context():
        b1 = sample_data["books"][0]  # Dune Chronicles (Science Fiction)
        b2 = sample_data["books"][1]  # Starship Odyssey (Science Fiction)
        similar = get_similar_books(b1.id, limit=3)
        assert len(similar) == 3
        assert similar[0].book.id == b2.id


def test_collaborative_and_cold_start_recommendations(app, sample_data):
    """Collaborative filtering recommends peer-loved books; cold-start uses favorite genre."""
    with app.app_context():
        b1 = sample_data["books"][0]  # Dune Chronicles
        b2 = sample_data["books"][1]  # Starship Odyssey
        b3 = sample_data["books"][2]  # Arcane Kingdom (Fantasy)

        reader = User.query.filter_by(username="reader_one").first()
        cold_recs = get_personalized_recommendations(reader, limit=4)
        assert len(cold_recs) == 4
        assert any(r.book.id == b3.id and "Fantasy" in r.reason for r in cold_recs)

        db.session.add(
            Review(
                user_id=reader.id,
                book_id=b1.id,
                rating=5,
                review_text="Amazing sci-fi classic!",
            )
        )
        db.session.commit()

        personalized = get_personalized_recommendations(reader, limit=3)
        rec_ids = [r.book.id for r in personalized]
        assert len(rec_ids) == len(set(rec_ids))  # No duplicates
        assert b2.id in rec_ids
        assert b1.id not in rec_ids  # Already rated by reader_one


def test_unrated_books_recent_fallback_never_empty(app):
    """Recommendation engine falls back to unrated/recent books instead of returning empty."""
    with app.app_context():
        b1 = Book(
            title="Fresh Arrival One",
            author="Author A",
            genre="History",
            language="English",
            description="A comprehensive historical account of ancient trade routes.",
        )
        b2 = Book(
            title="Fresh Arrival Two",
            author="Author B",
            genre="Philosophy",
            language="English",
            description="Reflections on ethics, virtue, and civic life.",
        )
        user = User(username="new_reader", email="new@example.com")
        user.set_password("StrongPass123!")
        db.session.add_all([b1, b2, user])
        db.session.commit()

        recs = get_personalized_recommendations(user, limit=5)
        assert len(recs) == 2
        assert {r.book.title for r in recs} == {"Fresh Arrival One", "Fresh Arrival Two"}
