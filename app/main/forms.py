"""WTForms for book reviews and CSRF-protected action buttons."""

from flask_wtf import FlaskForm
from wtforms import SelectField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange


class ReviewForm(FlaskForm):
    """Form for submitting or editing a user's single review for a book."""

    rating = SelectField(
        "Rating",
        coerce=int,
        choices=[
            (5, "5 Stars — Masterpiece"),
            (4, "4 Stars — Really Liked It"),
            (3, "3 Stars — Solid Read"),
            (2, "2 Stars — It Was Okay"),
            (1, "1 Star — Not For Me"),
        ],
        validators=[
            DataRequired(message="Please select a star rating."),
            NumberRange(min=1, max=5, message="Rating must be between 1 and 5."),
        ],
    )
    review_text = TextAreaField(
        "Your Review",
        validators=[
            DataRequired(message="Please write a short review."),
            Length(
                min=5,
                max=2000,
                message="Review must be between 5 and 2000 characters.",
            ),
        ],
    )
    submit = SubmitField("Save Review")


class EmptyActionForm(FlaskForm):
    """Minimal CSRF-protected form for POST toggle/delete actions."""

    submit = SubmitField("Submit")
