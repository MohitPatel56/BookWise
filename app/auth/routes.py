"""Authentication, profile, and password management blueprint."""

from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth.forms import (
    ChangePasswordForm,
    LoginForm,
    ProfileUpdateForm,
    RegistrationForm,
    RequestPasswordResetForm,
    ResetPasswordForm,
)
from app.extensions import db
from app.models import User
from app.recommender import get_personalized_recommendations

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_safe_redirect(target: str | None) -> bool:
    """Validate that redirect target stays within the same origin."""
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new reader account."""
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data.strip(),
            email=form.email.data.strip().lower(),
            favorite_genre=form.favorite_genre.data or None,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        current_app.logger.info("New user registered: username=%s", user.username)
        flash("Welcome to BookWise! Your account has been created. Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user and create a secure session."""
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.identifier.data.strip()
        user = User.query.filter(
            (User.username.ilike(identifier)) | (User.email.ilike(identifier))
        ).first()

        if user is None or not user.check_password(form.password.data):
            current_app.logger.warning(
                "Failed login attempt for identifier=%s ip=%s",
                identifier,
                request.remote_addr,
            )
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        login_user(user, remember=form.remember_me.data)
        current_app.logger.info("User logged in: user_id=%s username=%s", user.id, user.username)
        flash(f"Welcome back, {user.username}!", "success")

        next_page = request.args.get("next")
        if _is_safe_redirect(next_page):
            return redirect(next_page)
        return redirect(url_for("main.index"))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    """End the current user's session."""
    username = current_user.username
    logout_user()
    current_app.logger.info("User logged out: username=%s", username)
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View user's favorites, reading list, reviews, and update account settings."""
    profile_form = ProfileUpdateForm(obj=current_user)
    password_form = ChangePasswordForm()

    if profile_form.validate_on_submit():
        new_email = profile_form.email.data.strip().lower()
        existing = User.query.filter(
            User.email.ilike(new_email), User.id != current_user.id
        ).first()
        if existing:
            flash("That email address is already linked to another account.", "danger")
        else:
            current_user.email = new_email
            current_user.favorite_genre = profile_form.favorite_genre.data or None
            current_user.bio = (profile_form.bio.data or "").strip() or None
            db.session.commit()
            current_app.logger.info("Profile updated: user_id=%s", current_user.id)
            flash("Your profile settings have been updated.", "success")
            return redirect(url_for("auth.profile"))

    fav_books = current_user.favorite_books.order_by("title").all()
    reading_books = current_user.reading_list_books.order_by("title").all()
    user_reviews = current_user.reviews.order_by(db.desc("timestamp")).all()
    recommendations = get_personalized_recommendations(current_user, limit=5)

    return render_template(
        "auth/profile.html",
        profile_form=profile_form,
        password_form=password_form,
        fav_books=fav_books,
        reading_books=reading_books,
        user_reviews=user_reviews,
        recommendations=recommendations,
    )


@auth_bp.route("/change-password", methods=["POST"])
@login_required
def change_password():
    """Change the currently signed-in user's password."""
    profile_form = ProfileUpdateForm(obj=current_user)
    password_form = ChangePasswordForm()

    if password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash("Current password is incorrect.", "danger")
        else:
            current_user.set_password(password_form.new_password.data)
            db.session.commit()
            current_app.logger.info("Password changed: user_id=%s", current_user.id)
            flash("Your password has been updated securely.", "success")
            return redirect(url_for("auth.profile"))

    fav_books = current_user.favorite_books.order_by("title").all()
    reading_books = current_user.reading_list_books.order_by("title").all()
    user_reviews = current_user.reviews.order_by(db.desc("timestamp")).all()
    recommendations = get_personalized_recommendations(current_user, limit=5)

    return render_template(
        "auth/profile.html",
        profile_form=profile_form,
        password_form=password_form,
        fav_books=fav_books,
        reading_books=reading_books,
        user_reviews=user_reviews,
        recommendations=recommendations,
    )


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Generate a time-limited signed password reset token."""
    if current_user.is_authenticated:
        return redirect(url_for("auth.profile"))

    form = RequestPasswordResetForm()
    demo_reset_url = None
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter(User.email.ilike(email)).first()
        if user:
            token = user.get_reset_token()
            demo_reset_url = url_for("auth.reset_password", token=token, _external=True)
            current_app.logger.info(
                "Password reset token generated for user_id=%s", user.id
            )
        flash(
            "If an account matches that email, a secure reset link has been generated below (demo mode).",
            "info",
        )

    return render_template(
        "auth/forgot_password.html",
        form=form,
        demo_reset_url=demo_reset_url,
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    """Validate reset token and update password."""
    if current_user.is_authenticated:
        return redirect(url_for("auth.profile"))

    user = User.verify_reset_token(token)
    if user is None:
        flash("That password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        db.session.commit()
        current_app.logger.info("Password reset completed for user_id=%s", user.id)
        flash("Your password has been reset. You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form)
