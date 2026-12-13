"""SQLAlchemy database models for BookWise."""

from datetime import datetime, timezone
from flask import current_app
from flask_login import UserMixin
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


def _utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


favorites = db.Table(
    "favorites",
    db.Column(
        "user_id",
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "book_id",
        db.Integer,
        db.ForeignKey("books.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column("created_at", db.DateTime(timezone=True), default=_utc_now),
)

reading_list = db.Table(
    "reading_list",
    db.Column(
        "user_id",
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "book_id",
        db.Integer,
        db.ForeignKey("books.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column("created_at", db.DateTime(timezone=True), default=_utc_now),
)


class User(UserMixin, db.Model):
    """Application user supporting authentication, favorites, reading list, and roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    favorite_genre = db.Column(db.String(64), nullable=True)
    bio = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)

    reviews = db.relationship(
        "Review",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    favorite_books = db.relationship(
        "Book",
        secondary=favorites,
        back_populates="favorited_by",
        lazy="dynamic",
    )
    reading_list_books = db.relationship(
        "Book",
        secondary=reading_list,
        back_populates="in_reading_lists",
        lazy="dynamic",
    )
    admin_logs = db.relationship(
        "AdminLog",
        back_populates="admin",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def set_password(self, password: str) -> None:
        """Hash and store the user's password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def get_reset_token(self) -> str:
        """Generate a signed, time-limited password reset token."""
        serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
        return serializer.dumps({"user_id": self.id}, salt="password-reset-salt")

    @staticmethod
    def verify_reset_token(token: str, max_age: int = 1800) -> "User | None":
        """Validate a password reset token and return the associated user."""
        serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
        try:
            data = serializer.loads(token, salt="password-reset-salt", max_age=max_age)
        except (SignatureExpired, BadSignature):
            return None
        return db.session.get(User, data.get("user_id"))

    def has_favorited(self, book_id: int) -> bool:
        """Check whether the user has favorited a given book."""
        return self.favorite_books.filter(favorites.c.book_id == book_id).count() > 0

    def has_in_reading_list(self, book_id: int) -> bool:
        """Check whether a book is in the user's reading list."""
        return (
            self.reading_list_books.filter(reading_list.c.book_id == book_id).count()
            > 0
        )

    @property
    def average_given_rating(self) -> float:
        """Return average star rating given by this user."""
        user_reviews = self.reviews.all()
        if not user_reviews:
            return 0.0
        return round(sum(r.rating for r in user_reviews) / len(user_reviews), 2)

    def __repr__(self) -> str:
        return f"<User {self.username}>"


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Reload a user object from the user ID stored in the session."""
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class Book(db.Model):
    """Book catalog entity with bibliographic metadata and derived rating statistics."""

    __tablename__ = "books"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    author = db.Column(db.String(150), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    genre = db.Column(db.String(64), nullable=False, index=True)
    language = db.Column(db.String(50), nullable=False, default="English", index=True)
    pages = db.Column(db.Integer, nullable=True)
    pub_year = db.Column(db.Integer, nullable=True, index=True)
    isbn = db.Column(db.String(20), nullable=True, index=True)
    publisher = db.Column(db.String(150), nullable=True)
    cover_url = db.Column(db.String(500), nullable=True)
    external_rating = db.Column(db.Float, nullable=True)
    external_ratings_count = db.Column(
        db.Integer, default=0, nullable=False, server_default="0"
    )
    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)

    reviews = db.relationship(
        "Review",
        back_populates="book",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="Review.timestamp.desc()",
    )
    favorited_by = db.relationship(
        "User",
        secondary=favorites,
        back_populates="favorite_books",
        lazy="dynamic",
    )
    in_reading_lists = db.relationship(
        "User",
        secondary=reading_list,
        back_populates="reading_list_books",
        lazy="dynamic",
    )

    @property
    def community_rating(self) -> float:
        """Return average star rating from BookWise community reviews."""
        if not self.reviews:
            return 0.0
        total = sum(r.rating for r in self.reviews)
        return round(total / len(self.reviews), 2)

    @property
    def average_rating(self) -> float:
        """Return community average rating if reviewed, else verified external rating."""
        if self.reviews:
            return self.community_rating
        if self.external_rating is not None:
            return round(float(self.external_rating), 2)
        return 0.0

    @property
    def review_count(self) -> int:
        """Return total number of written BookWise reviews for this book."""
        return len(self.reviews)

    @property
    def total_ratings_count(self) -> int:
        """Return combined count of community reviews and verified catalog ratings."""
        return len(self.reviews) + (self.external_ratings_count or 0)

    @property
    def popularity_score(self) -> float:
        """Compute popularity score combining review engagement and rating quality."""
        return (
            (len(self.reviews) * 25.0)
            + float(self.external_ratings_count or 0)
            + (self.average_rating * 10.0)
        )

    @property
    def rating_distribution(self) -> dict[int, int]:
        """Return count of community reviews per star rating (5 down to 1)."""
        dist = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
        for rev in self.reviews:
            if rev.rating in dist:
                dist[rev.rating] += 1
        return dist

    @property
    def effective_cover_url(self) -> str:
        """Return configured cover URL (empty string triggers neutral typographic fallback)."""
        return self.cover_url or ""

    def __repr__(self) -> str:
        return f"<Book {self.title}>"


class Review(db.Model):
    """User review and 1-5 star rating for a book (one per user per book)."""

    __tablename__ = "reviews"
    __table_args__ = (
        db.UniqueConstraint("user_id", "book_id", name="uq_user_book_review"),
        db.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating_range"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    book_id = db.Column(
        db.Integer, db.ForeignKey("books.id", ondelete="CASCADE"), nullable=False
    )
    rating = db.Column(db.Integer, nullable=False)
    review_text = db.Column(db.Text, nullable=False)
    timestamp = db.Column(
        db.DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    user = db.relationship("User", back_populates="reviews")
    book = db.relationship("Book", back_populates="reviews")

    def __repr__(self) -> str:
        return f"<Review user={self.user_id} book={self.book_id} rating={self.rating}>"


class AdminLog(db.Model):
    """Audit trail of administrative actions performed in the dashboard."""

    __tablename__ = "admin_logs"

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    action = db.Column(db.String(100), nullable=False)
    target_type = db.Column(db.String(50), nullable=False)
    target_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.String(500), nullable=True)
    timestamp = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)

    admin = db.relationship("User", back_populates="admin_logs")

    def __repr__(self) -> str:
        return f"<AdminLog {self.action} by {self.admin_id}>"
