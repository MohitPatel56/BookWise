"""WTForms for administrative book management and user support."""

from flask_wtf import FlaskForm
from wtforms import IntegerField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from app.utils import GENRE_CHOICES, LANGUAGE_CHOICES


class BookForm(FlaskForm):
    """Form for creating or updating a book in the catalog."""

    title = StringField(
        "Title",
        validators=[
            DataRequired(message="Book title is required."),
            Length(min=1, max=200),
        ],
    )
    author = StringField(
        "Author",
        validators=[
            DataRequired(message="Author name is required."),
            Length(min=2, max=150),
        ],
    )
    genre = SelectField(
        "Genre",
        choices=[(g, g) for g in GENRE_CHOICES],
        validators=[DataRequired(message="Genre is required.")],
    )
    language = SelectField(
        "Language",
        choices=[(lang, lang) for lang in LANGUAGE_CHOICES],
        validators=[DataRequired(message="Language is required.")],
    )
    publisher = StringField(
        "Publisher (Optional)",
        validators=[Optional(), Length(max=150)],
    )
    pages = IntegerField(
        "Pages (Optional)",
        validators=[
            Optional(),
            NumberRange(min=1, max=15000, message="Pages must be between 1 and 15,000."),
        ],
    )
    pub_year = IntegerField(
        "Publication Year (Optional)",
        validators=[
            Optional(),
            NumberRange(min=1000, max=2100, message="Enter a valid publication year."),
        ],
    )
    isbn = StringField(
        "ISBN (Optional)",
        validators=[Optional(), Length(max=20)],
    )
    cover_url = StringField(
        "Cover Image URL (Optional — neutral cover generated if blank)",
        validators=[Optional(), Length(max=500)],
    )
    description = TextAreaField(
        "Description / Synopsis",
        validators=[
            DataRequired(message="Description is required."),
            Length(min=20, max=4000, message="Description must be between 20 and 4000 characters."),
        ],
    )
    submit = SubmitField("Save Book")


class AdminResetUserPasswordForm(FlaskForm):
    """Form allowing an admin to manually set a new password for a user."""

    new_password = PasswordField(
        "New Temporary Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
    )
    submit = SubmitField("Reset User Password")
