"""Main blueprint: homepage discovery, advanced catalog search/filtering, genres, lists, and book details."""

from urllib.parse import urlparse

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import case, func, or_

from app.extensions import db
from app.main.forms import EmptyActionForm, ReviewForm
from app.models import Book, Review
from app.recommender import get_personalized_recommendations, get_similar_books
from app.utils import LANGUAGE_CHOICES

main_bp = Blueprint("main", __name__)


def _safe_next_url(default_endpoint: str, **kwargs) -> str:
    """Return safe relative next URL or fallback endpoint."""
    next_url = request.form.get("next") or request.args.get("next")
    if next_url:
        parsed = urlparse(next_url)
        if parsed.scheme == "" and parsed.netloc == "":
            return next_url
    return url_for(default_endpoint, **kwargs)


def _run_catalog_query():
    """Execute combined search, multi-facet filtering, sorting, and pagination."""
    query_str = request.args.get("q", "").strip()
    genre_filter = request.args.get("genre", "").strip()
    language_filter = request.args.get("language", "").strip()
    year_filter = request.args.get("year", "").strip()
    min_rating_raw = request.args.get("min_rating", "").strip()
    sort_by = request.args.get("sort", "popular").strip()
    page = request.args.get("page", 1, type=int)

    avg_subq = (
        db.session.query(
            Review.book_id.label("book_id"),
            func.avg(Review.rating).label("community_avg"),
            func.count(Review.id).label("rev_count"),
        )
        .group_by(Review.book_id)
        .subquery()
    )

    effective_rating = func.coalesce(
        avg_subq.c.community_avg, Book.external_rating, 0.0
    )
    popularity_expr = (
        func.coalesce(avg_subq.c.rev_count, 0) * 25
        + func.coalesce(Book.external_ratings_count, 0)
        + effective_rating * 10
    )

    books_query = Book.query.outerjoin(avg_subq, Book.id == avg_subq.c.book_id)

    if query_str:
        pattern = f"%{query_str}%"
        books_query = books_query.filter(
            or_(
                Book.title.ilike(pattern),
                Book.author.ilike(pattern),
                Book.genre.ilike(pattern),
                Book.isbn.ilike(pattern),
            )
        )

    if genre_filter:
        books_query = books_query.filter(Book.genre == genre_filter)

    if language_filter:
        books_query = books_query.filter(Book.language == language_filter)

    if year_filter:
        if year_filter == "2020s":
            books_query = books_query.filter(Book.pub_year >= 2020)
        elif year_filter == "2010s":
            books_query = books_query.filter(Book.pub_year.between(2010, 2019))
        elif year_filter == "2000s":
            books_query = books_query.filter(Book.pub_year.between(2000, 2009))
        elif year_filter == "1990s":
            books_query = books_query.filter(Book.pub_year.between(1990, 1999))
        elif year_filter == "classic":
            books_query = books_query.filter(Book.pub_year < 1990)
        elif year_filter.isdigit():
            books_query = books_query.filter(Book.pub_year == int(year_filter))

    if min_rating_raw:
        try:
            min_rating = float(min_rating_raw)
            books_query = books_query.filter(effective_rating >= min_rating)
        except ValueError:
            pass

    sort_options = {
        "popular": popularity_expr.desc(),
        "rating_desc": effective_rating.desc(),
        "title_asc": Book.title.asc(),
        "title_desc": Book.title.desc(),
        "author_asc": Book.author.asc(),
        "newest": Book.created_at.desc(),
        "year_desc": case((Book.pub_year.is_(None), 1), else_=0).asc(),
    }
    if sort_by == "year_desc":
        books_query = books_query.order_by(
            sort_options["year_desc"], Book.pub_year.desc(), Book.title.asc()
        )
    else:
        order_clause = sort_options.get(sort_by, sort_options["popular"])
        books_query = books_query.order_by(order_clause, Book.title.asc())

    per_page = current_app.config.get("BOOKS_PER_PAGE", 20)
    pagination = books_query.paginate(page=page, per_page=per_page, error_out=False)

    genres = [
        row[0]
        for row in db.session.query(Book.genre).distinct().order_by(Book.genre.asc()).all()
    ]
    languages = list(LANGUAGE_CHOICES)

    return {
        "books": pagination.items,
        "pagination": pagination,
        "genres": genres,
        "languages": languages,
        "query_str": query_str,
        "genre_filter": genre_filter,
        "language_filter": language_filter,
        "year_filter": year_filter,
        "min_rating": min_rating_raw,
        "sort_by": sort_by,
        "has_active_filters": bool(
            query_str or genre_filter or language_filter or year_filter or min_rating_raw
        ),
    }


@main_bp.route("/")
def index():
    """Homepage with bookstore discovery sections and seamless search/filter support."""
    has_query_params = any(
        request.args.get(k, "").strip()
        for k in ("q", "genre", "language", "year", "min_rating", "sort", "page")
    )

    if has_query_params:
        ctx = _run_catalog_query()
        return render_template("main/explore.html", **ctx)

    all_books = Book.query.all()

    # Featured: prioritize books with real covers and high ratings across distinct genres
    featured_candidates = sorted(
        all_books,
        key=lambda b: (bool(b.cover_url), b.average_rating, b.popularity_score),
        reverse=True,
    )
    featured_books: list[Book] = []
    seen_genres: set[str] = set()
    for b in featured_candidates:
        if b.genre not in seen_genres:
            seen_genres.add(b.genre)
            featured_books.append(b)
        if len(featured_books) >= 5:
            break
    if len(featured_books) < 5:
        for b in featured_candidates:
            if b not in featured_books:
                featured_books.append(b)
            if len(featured_books) >= 5:
                break

    # Popular: highest popularity score excluding already featured where possible
    popular_sorted = sorted(
        all_books,
        key=lambda b: (b.popularity_score, b.average_rating),
        reverse=True,
    )
    popular_books = [b for b in popular_sorted if b not in featured_books][:5]
    if len(popular_books) < 5:
        popular_books = popular_sorted[:5]

    # Recently added
    recent_books = Book.query.order_by(Book.created_at.desc(), Book.id.desc()).limit(5).all()

    # Genre directory counts
    genre_rows = (
        db.session.query(Book.genre, func.count(Book.id))
        .group_by(Book.genre)
        .order_by(func.count(Book.id).desc(), Book.genre.asc())
        .all()
    )

    recommendations = []
    if current_user.is_authenticated:
        recommendations = get_personalized_recommendations(current_user, limit=5)

    return render_template(
        "main/index.html",
        featured_books=featured_books,
        popular_books=popular_books,
        recent_books=recent_books,
        genre_rows=genre_rows,
        recommendations=recommendations,
        total_books=len(all_books),
    )


@main_bp.route("/books")
def explore():
    """Dedicated Explore Books catalog page with search, multi-filters, sorting, and pagination."""
    ctx = _run_catalog_query()
    return render_template("main/explore.html", **ctx)


@main_bp.route("/genres")
def genres_page():
    """Browse all genres with book counts and sample titles."""
    genre_rows = (
        db.session.query(Book.genre, func.count(Book.id))
        .group_by(Book.genre)
        .order_by(Book.genre.asc())
        .all()
    )
    return render_template("main/genres.html", genre_rows=genre_rows)


@main_bp.route("/recommendations")
def recommendations_page():
    """Dedicated personalized recommendations view with 5-tier fallback & genre explorer."""
    selected_genre = request.args.get("genre", "").strip() or None
    user = current_user if current_user.is_authenticated else None
    recs = get_personalized_recommendations(
        user, limit=10, selected_genre=selected_genre
    )
    genres = [
        row[0]
        for row in db.session.query(Book.genre).distinct().order_by(Book.genre.asc()).all()
    ]
    return render_template(
        "main/recommendations.html",
        recommendations=recs,
        genres=genres,
        selected_genre=selected_genre or "",
    )


@main_bp.route("/reading-list")
@login_required
def reading_list_page():
    """Dedicated My Reading List page for signed-in users."""
    books = current_user.reading_list_books.order_by(Book.title.asc()).all()
    action_form = EmptyActionForm()
    return render_template(
        "main/reading_list.html", books=books, action_form=action_form
    )


@main_bp.route("/favorites")
@login_required
def favorites_page():
    """Dedicated Favorites page for signed-in users."""
    books = current_user.favorite_books.order_by(Book.title.asc()).all()
    action_form = EmptyActionForm()
    return render_template(
        "main/favorites.html", books=books, action_form=action_form
    )


@main_bp.route("/books/<int:book_id>", methods=["GET", "POST"])
def book_detail(book_id: int):
    """Display book details, ratings breakdown, reviews, and TF-IDF similar books."""
    book = db.get_or_404(Book, book_id)
    existing_review = None
    if current_user.is_authenticated:
        existing_review = Review.query.filter_by(
            user_id=current_user.id, book_id=book.id
        ).first()

    form = ReviewForm(obj=existing_review)
    action_form = EmptyActionForm()

    if request.method == "POST":
        if not current_user.is_authenticated:
            flash("Please sign in to submit a review.", "warning")
            return redirect(
                url_for("auth.login", next=url_for("main.book_detail", book_id=book.id))
            )

        if form.validate_on_submit():
            cleaned_text = form.review_text.data.strip()
            if existing_review:
                existing_review.rating = form.rating.data
                existing_review.review_text = cleaned_text
                flash("Your review has been updated.", "success")
            else:
                new_review = Review(
                    user_id=current_user.id,
                    book_id=book.id,
                    rating=form.rating.data,
                    review_text=cleaned_text,
                )
                db.session.add(new_review)
                flash("Thank you! Your review has been published.", "success")
            db.session.commit()
            return redirect(url_for("main.book_detail", book_id=book.id))

    similar_books = get_similar_books(book.id, limit=5)
    is_favorite = current_user.is_authenticated and current_user.has_favorited(book.id)
    in_reading_list = (
        current_user.is_authenticated and current_user.has_in_reading_list(book.id)
    )

    return render_template(
        "main/book_detail.html",
        book=book,
        form=form,
        action_form=action_form,
        existing_review=existing_review,
        similar_books=similar_books,
        is_favorite=is_favorite,
        in_reading_list=in_reading_list,
    )


@main_bp.route("/books/<int:book_id>/review/delete", methods=["POST"])
@login_required
def delete_review(book_id: int):
    """Allow a user to delete their own review for a book."""
    form = EmptyActionForm()
    if not form.validate_on_submit():
        flash("Invalid request token.", "danger")
        return redirect(url_for("main.book_detail", book_id=book_id))

    review = Review.query.filter_by(user_id=current_user.id, book_id=book_id).first()
    if review:
        db.session.delete(review)
        db.session.commit()
        flash("Your review was deleted.", "info")
    else:
        flash("Review not found.", "warning")
    return redirect(url_for("main.book_detail", book_id=book_id))


@main_bp.route("/books/<int:book_id>/favorite", methods=["POST"])
@login_required
def toggle_favorite(book_id: int):
    """Add or remove a book from the current user's favorites."""
    form = EmptyActionForm()
    if not form.validate_on_submit():
        flash("Invalid security token.", "danger")
        return redirect(_safe_next_url("main.book_detail", book_id=book_id))

    book = db.get_or_404(Book, book_id)
    if current_user.has_favorited(book.id):
        current_user.favorite_books.remove(book)
        db.session.commit()
        flash(f'Removed "{book.title}" from your favorites.', "info")
    else:
        current_user.favorite_books.append(book)
        db.session.commit()
        flash(f'Added "{book.title}" to your favorites!', "success")

    return redirect(_safe_next_url("main.book_detail", book_id=book_id))


@main_bp.route("/books/<int:book_id>/reading-list", methods=["POST"])
@login_required
def toggle_reading_list(book_id: int):
    """Add or remove a book from the current user's reading list."""
    form = EmptyActionForm()
    if not form.validate_on_submit():
        flash("Invalid security token.", "danger")
        return redirect(_safe_next_url("main.book_detail", book_id=book_id))

    book = db.get_or_404(Book, book_id)
    if current_user.has_in_reading_list(book.id):
        current_user.reading_list_books.remove(book)
        db.session.commit()
        flash(f'Removed "{book.title}" from your reading list.', "info")
    else:
        current_user.reading_list_books.append(book)
        db.session.commit()
        flash(f'Saved "{book.title}" to your reading list!', "success")

    return redirect(_safe_next_url("main.book_detail", book_id=book_id))
