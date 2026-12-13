"""WTForms for user authentication, profile management, and password reset."""

from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, SubmitField, TextAreaField, BooleanField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, Regexp, ValidationError

from app.models import User
from app.utils import GENRE_CHOICES


class RegistrationForm(FlaskForm):
    """Form for registering a new user account."""

    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(min=3, max=32, message="Username must be between 3 and 32 characters."),
            Regexp(
                r"^[A-Za-z0-9_.-]+$",
                message="Username may only contain letters, numbers, underscores, dots, or hyphens.",
            ),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
            Length(max=120),
        ],
    )
    favorite_genre = SelectField(
        "Favorite Genre (for tailored picks)",
        choices=[("", "Select a genre (optional)")] + [(g, g) for g in GENRE_CHOICES],
        validators=[Optional()],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")

    def validate_username(self, field: StringField) -> None:
        if User.query.filter(User.username.ilike(field.data.strip())).first():
            raise ValidationError("That username is already taken.")

    def validate_email(self, field: StringField) -> None:
        if User.query.filter(User.email.ilike(field.data.strip())).first():
            raise ValidationError("An account with that email already exists.")


class LoginForm(FlaskForm):
    """Form for signing in with username/email and password."""

    identifier = StringField(
        "Username or Email",
        validators=[DataRequired(message="Please enter your username or email.")],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Please enter your password.")],
    )
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")


class ProfileUpdateForm(FlaskForm):
    """Form for updating user email, preferred genre, and short bio."""

    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Please enter a valid email address."),
            Length(max=120),
        ],
    )
    favorite_genre = SelectField(
        "Preferred Genre",
        choices=[("", "No preference")] + [(g, g) for g in GENRE_CHOICES],
        validators=[Optional()],
    )
    bio = TextAreaField(
        "Reading Bio",
        validators=[Optional(), Length(max=300, message="Bio must be 300 characters or fewer.")],
    )
    submit = SubmitField("Save Profile")


class ChangePasswordForm(FlaskForm):
    """Form for authenticated users to change their password."""

    current_password = PasswordField(
        "Current Password",
        validators=[DataRequired(message="Current password is required.")],
    )
    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=8, max=128, message="New password must be at least 8 characters."),
        ],
    )
    confirm_new_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("new_password", message="New passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")


class RequestPasswordResetForm(FlaskForm):
    """Form to request a signed password reset link."""

    email = StringField(
        "Account Email",
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
        ],
    )
    submit = SubmitField("Generate Reset Link")


class ResetPasswordForm(FlaskForm):
    """Form to set a new password using a valid reset token."""

    password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Reset Password")
