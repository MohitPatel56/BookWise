"""Tests for catalog search, multi-facet filtering, sorting, reviews, lists, and cover fallbacks."""

from app.extensions import db
from app.models import Book, Review, User
from tests.conftest import extract_csrf
from tests.test_auth import login_as


def test_home_search_filter_sort_and_empty_state(client, sample_data):
    """Homepage renders discovery sections; search, filters, and empty states work."""
    home = client.get("/")
    assert home.status_code == 200
    assert b"Discover your next favorite book." in home.data
    assert b"bw-nav-progress" in home.data
    assert b"bw-hero-shelf" in home.data
    assert b"bw-card-3d-book" in home.data
    assert b"bw-preloader" not in home.data
    assert b"Dune Chronicles" in home.data

    # Case-insensitive search on / and /books
    search_resp = client.get("/?q=dune")
    assert search_resp.status_code == 200
    assert b"Dune Chronicles" in search_resp.data
    assert b"Arcane Kingdom" not in search_resp.data

    # Language filter (only English and Hindi supported)
    lang_resp = client.get("/books?language=Hindi")
    assert lang_resp.status_code == 200
    assert b"Godan" in lang_resp.data
    assert b"Dune Chronicles" not in lang_resp.data
    assert b"Spanish" not in lang_resp.data
    assert b"French" not in lang_resp.data

    # Combined filters (genre + publication era + min_rating + sort)
    combo_resp = client.get("/books?genre=Science+Fiction&year=classic&min_rating=4.0&sort=title_asc")
    assert combo_resp.status_code == 200
    assert b"Dune Chronicles" in combo_resp.data
    assert b"Arcane Kingdom" not in combo_resp.data

    # Genres directory
    genres_resp = client.get("/genres")
    assert genres_resp.status_code == 200
    assert b"Science Fiction" in genres_resp.data

    # Empty state
    empty_resp = client.get("/books?q=nonexistentbookxyz")
    assert empty_resp.status_code == 200
    assert b"No results found" in empty_resp.data


def test_cover_fallback_and_real_cover_rendering(client, sample_data, app):
    """Books without cover_url render typographic fallback; books with cover_url render img."""
    with app.app_context():
        book_no_cover = sample_data["books"][3]
        book_with_cover = sample_data["books"][0]
        book_with_cover.cover_url = "/static/covers/catalog/seed_9780441172719.jpg"
        db.session.commit()
        no_cover_id = book_no_cover.id
        with_cover_id = book_with_cover.id

    resp_fallback = client.get(f"/books/{no_cover_id}")
    assert resp_fallback.status_code == 200
    assert b"bw-cover-fallback" in resp_fallback.data

    resp_real = client.get(f"/books/{with_cover_id}")
    assert resp_real.status_code == 200
    assert b"/static/covers/catalog/seed_9780441172719.jpg" in resp_real.data
    assert b"bw-book-3d" in resp_real.data
    assert b"bw-toggle-3d-angle" in resp_real.data


def test_single_review_per_user_edit_delete_and_xss_escaping(client, sample_data, app):
    """Users can create/edit one review per book, delete it, and XSS is escaped."""
    book = sample_data["books"][2]  # Arcane Kingdom
    login_as(client, "reader_one", "ReaderPass123!")

    detail = client.get(f"/books/{book.id}")
    token = extract_csrf(detail.data)

    create_resp = client.post(
        f"/books/{book.id}",
        data={
            "csrf_token": token,
            "rating": 5,
            "review_text": "Loved the magic! <script>alert('xss')</script>",
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert b"<script>alert('xss')</script>" not in create_resp.data
    assert b"&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;" in create_resp.data

    detail2 = client.get(f"/books/{book.id}")
    token2 = extract_csrf(detail2.data)
    edit_resp = client.post(
        f"/books/{book.id}",
        data={
            "csrf_token": token2,
            "rating": 4,
            "review_text": "Updated thoughtful review text.",
        },
        follow_redirects=True,
    )
    assert b"Your review has been updated." in edit_resp.data

    with app.app_context():
        reviews = Review.query.filter_by(book_id=book.id).all()
        assert len(reviews) == 1
        assert reviews[0].rating == 4

    detail3 = client.get(f"/books/{book.id}")
    token3 = extract_csrf(detail3.data)
    del_resp = client.post(
        f"/books/{book.id}/review/delete",
        data={"csrf_token": token3},
        follow_redirects=True,
    )
    assert b"Your review was deleted." in del_resp.data


def test_favorites_and_reading_list_pages_and_toggle(client, sample_data, app):
    """Users can toggle favorites and reading list items and view dedicated pages & dashboard."""
    book = sample_data["books"][0]
    login_as(client, "reader_one", "ReaderPass123!")

    detail = client.get(f"/books/{book.id}")
    token = extract_csrf(detail.data)

    fav_resp = client.post(
        f"/books/{book.id}/favorite",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert b"to your favorites!" in fav_resp.data

    detail2 = client.get(f"/books/{book.id}")
    token2 = extract_csrf(detail2.data)
    rl_resp = client.post(
        f"/books/{book.id}/reading-list",
        data={"csrf_token": token2},
        follow_redirects=True,
    )
    assert b"to your reading list!" in rl_resp.data

    # Dedicated pages and redesigned profile dashboard
    assert b"Dune Chronicles" in client.get("/favorites").data
    assert b"Dune Chronicles" in client.get("/reading-list").data
    profile = client.get("/auth/profile")
    assert b"Welcome back, reader_one" in profile.data
    assert b"Dune Chronicles" in profile.data

    with app.app_context():
        user = User.query.filter_by(username="reader_one").first()
        assert user.has_favorited(book.id)
        assert user.has_in_reading_list(book.id)


def test_custom_404_page(client):
    """Non-existent route renders custom 404 page."""
    resp = client.get("/does-not-exist-page")
    assert resp.status_code == 404
    assert b"Chapter Not Found" in resp.data
