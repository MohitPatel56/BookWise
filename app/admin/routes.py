"""Admin dashboard blueprint: analytics charts, searchable book CRUD, user management, and audit logs."""

from collections import Counter
from pathlib import Path
import re

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_

from app.admin.forms import AdminResetUserPasswordForm, BookForm
from app.extensions import db
from app.main.forms import EmptyActionForm
from app.models import AdminLog, Book, Review, User
from app.utils import admin_required, generate_svg_cover, log_admin_action

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _slugify(value: str) -> str:
    """Create a filesystem-safe slug for generated cover filenames."""
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug[:40] or "book"


@admin_bp.route("/")
@login_required
@admin_required
def dashboard():
    """Display platform analytics, charts, searchable book table, and audit log."""
    total_users = User.query.count()
    total_books = Book.query.count()
    total_reviews = Review.query.count()

    avg_community = db.session.query(func.avg(Review.rating)).scalar()
    avg_external = db.session.query(func.avg(Book.external_rating)).scalar()
    avg_platform_rating = float(avg_community or avg_external or 0.0)

    # Chart 1: Books by genre (top 12 genres for clean readability)
    genre_rows = (
        db.session.query(Book.genre, func.count(Book.id))
        .group_by(Book.genre)
        .order_by(func.count(Book.id).desc())
        .all()
    )
    genre_labels = [row[0] for row in genre_rows[:12]]
    genre_counts = [row[1] for row in genre_rows[:12]]

    # Chart 2: Monthly registrations
    user_dates = [u.created_at for u in User.query.with_entities(User.created_at).all() if u.created_at]
    reg_counter = Counter(dt.strftime("%Y-%m") for dt in user_dates)
    reg_months = sorted(reg_counter.keys())[-6:]
    reg_counts = [reg_counter[m] for m in reg_months]

    # Chart 3: Review activity (rating distribution 1-5 stars & monthly volume)
    rating_rows = (
        db.session.query(Review.rating, func.count(Review.id))
        .group_by(Review.rating)
        .all()
    )
    rating_map = {row[0]: row[1] for row in rating_rows}
    rating_counts = [rating_map.get(star, 0) for star in range(1, 6)]

    # Search & genre filter for book management table
    search_q = request.args.get("q", "").strip()
    genre_filter = request.args.get("genre", "").strip()
    page = request.args.get("page", 1, type=int)

    books_query = Book.query
    if search_q:
        pattern = f"%{search_q}%"
        books_query = books_query.filter(
            or_(
                Book.title.ilike(pattern),
                Book.author.ilike(pattern),
                Book.isbn.ilike(pattern),
            )
        )
    if genre_filter:
        books_query = books_query.filter(Book.genre == genre_filter)

    books_pagination = books_query.order_by(Book.created_at.desc(), Book.id.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    all_genres = [row[0] for row in sorted(genre_rows, key=lambda r: r[0])]
    recent_logs = AdminLog.query.order_by(AdminLog.timestamp.desc()).limit(12).all()
    action_form = EmptyActionForm()

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_books=total_books,
        total_reviews=total_reviews,
        avg_platform_rating=round(avg_platform_rating, 2),
        genre_labels=genre_labels,
        genre_counts=genre_counts,
        reg_months=reg_months,
        reg_counts=reg_counts,
        rating_counts=rating_counts,
        books=books_pagination.items,
        pagination=books_pagination,
        all_genres=all_genres,
        search_q=search_q,
        genre_filter=genre_filter,
        recent_logs=recent_logs,
        action_form=action_form,
    )


@admin_bp.route("/books/new", methods=["GET", "POST"])
@login_required
@admin_required
def create_book():
    """Add a new book to the catalog."""
    form = BookForm()
    if form.validate_on_submit():
        cover_url = (form.cover_url.data or "").strip()
        if not cover_url:
            covers_dir = Path(current_app.static_folder) / "covers"
            filename = f"custom_{_slugify(form.title.data)}.svg"
            cover_url = generate_svg_cover(
                filename=filename,
                title=form.title.data.strip(),
                author=form.author.data.strip(),
                genre=form.genre.data,
                output_dir=covers_dir,
            )

        book = Book(
            title=form.title.data.strip(),
            author=form.author.data.strip(),
            genre=form.genre.data,
            language=form.language.data,
            publisher=(form.publisher.data or "").strip() or None,
            pages=form.pages.data,
            pub_year=form.pub_year.data,
            isbn=(form.isbn.data or "").strip() or None,
            cover_url=cover_url,
            description=form.description.data.strip(),
        )
        db.session.add(book)
        db.session.flush()
        log_admin_action(
            action="CREATE_BOOK",
            target_type="Book",
            target_id=book.id,
            details=f'Added "{book.title}" by {book.author}',
        )
        db.session.commit()
        flash(f'Book "{book.title}" has been added to the catalog.', "success")
        return redirect(url_for("admin.dashboard"))

    return render_template("admin/book_form.html", form=form, is_edit=False, book=None)


@admin_bp.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_book(book_id: int):
    """Edit an existing book's metadata."""
    book = db.get_or_404(Book, book_id)
    form = BookForm(obj=book)
    if form.validate_on_submit():
        book.title = form.title.data.strip()
        book.author = form.author.data.strip()
        book.genre = form.genre.data
        book.language = form.language.data
        book.publisher = (form.publisher.data or "").strip() or None
        book.pages = form.pages.data
        book.pub_year = form.pub_year.data
        book.isbn = (form.isbn.data or "").strip() or None
        book.description = form.description.data.strip()

        cover_url = (form.cover_url.data or "").strip()
        if cover_url:
            book.cover_url = cover_url

        log_admin_action(
            action="UPDATE_BOOK",
            target_type="Book",
            target_id=book.id,
            details=f'Updated "{book.title}"',
        )
        db.session.commit()
        flash(f'Book "{book.title}" has been updated.', "success")
        return redirect(url_for("admin.dashboard"))

    return render_template("admin/book_form.html", form=form, is_edit=True, book=book)


@admin_bp.route("/books/<int:book_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_book(book_id: int):
    """Delete a book from the catalog."""
    form = EmptyActionForm()
    if not form.validate_on_submit():
        flash("Invalid security token.", "danger")
        return redirect(url_for("admin.dashboard"))

    book = db.get_or_404(Book, book_id)
    title = book.title
    log_admin_action(
        action="DELETE_BOOK",
        target_type="Book",
        target_id=book.id,
        details=f'Deleted "{title}" by {book.author}',
    )
    db.session.delete(book)
    db.session.commit()
    flash(f'Book "{title}" has been removed.', "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/users")
@login_required
@admin_required
def manage_users():
    """List all users and allow role toggling or manual password reset."""
    users = User.query.order_by(User.created_at.desc()).all()
    action_form = EmptyActionForm()
    reset_form = AdminResetUserPasswordForm()
    return render_template(
        "admin/users.html",
        users=users,
        action_form=action_form,
        reset_form=reset_form,
    )


@admin_bp.route("/users/<int:user_id>/toggle-admin", methods=["POST"])
@login_required
@admin_required
def toggle_admin(user_id: int):
    """Promote or demote a user's administrator privileges."""
    form = EmptyActionForm()
    if not form.validate_on_submit():
        flash("Invalid security token.", "danger")
        return redirect(url_for("admin.manage_users"))

    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("You cannot remove your own administrator role.", "warning")
        return redirect(url_for("admin.manage_users"))

    user.is_admin = not user.is_admin
    status_label = "promoted to Admin" if user.is_admin else "changed to Reader"
    log_admin_action(
        action="TOGGLE_ADMIN",
        target_type="User",
        target_id=user.id,
        details=f"User {user.username} {status_label}",
    )
    db.session.commit()
    flash(f"User {user.username} {status_label}.", "success")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@login_required
@admin_required
def admin_reset_password(user_id: int):
    """Allow admin to reset a user's password safely."""
    form = AdminResetUserPasswordForm()
    if not form.validate_on_submit():
        flash("Password must be at least 8 characters.", "danger")
        return redirect(url_for("admin.manage_users"))

    user = db.get_or_404(User, user_id)
    user.set_password(form.new_password.data)
    log_admin_action(
        action="ADMIN_PASSWORD_RESET",
        target_type="User",
        target_id=user.id,
        details=f"Reset password for user {user.username}",
    )
    db.session.commit()
    flash(f"Password reset successfully for {user.username}.", "success")
    return redirect(url_for("admin.manage_users"))
