"""Shared decorators, logging helpers, canonical genres/languages, and neutral fallback covers."""

from functools import wraps
import html
from pathlib import Path
from typing import Callable

from flask import abort, current_app
from flask_login import current_user

from app.extensions import db
from app.models import AdminLog

GENRE_CHOICES = [
    "Fiction",
    "Literary Fiction",
    "Mystery",
    "Thriller",
    "Crime",
    "Romance",
    "Fantasy",
    "Science Fiction",
    "Horror",
    "Historical Fiction",
    "Adventure",
    "Biography",
    "Autobiography",
    "History",
    "Philosophy",
    "Psychology",
    "Self-Help",
    "Personal Development",
    "Business",
    "Economics",
    "Finance",
    "Technology",
    "Science",
    "Mathematics",
    "Education",
    "Politics",
    "Religion and Spirituality",
    "Poetry",
    "Classics",
    "Young Adult",
    "Children's Literature",
    "Graphic Novels",
    "Travel",
    "Health and Wellness",
    "Environment",
]

LANGUAGE_CHOICES = [
    "English",
    "Hindi",
]


def admin_required(view_func: Callable) -> Callable:
    """Restrict route access to authenticated administrator users."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if not current_user.is_admin:
            current_app.logger.warning(
                "Unauthorized admin access attempt by user_id=%s username=%s",
                current_user.id,
                current_user.username,
            )
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def log_admin_action(
    action: str, target_type: str, target_id: int | None = None, details: str = ""
) -> None:
    """Persist an admin audit record and emit a structured application log."""
    admin_id = current_user.id if current_user.is_authenticated else None
    if admin_id is not None:
        entry = AdminLog(
            admin_id=admin_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details[:500],
        )
        db.session.add(entry)
    current_app.logger.info(
        "ADMIN_ACTION action=%s admin_id=%s target=%s:%s details=%s",
        action,
        admin_id,
        target_type,
        target_id,
        details,
    )


def generate_svg_cover(
    filename: str, title: str, author: str, genre: str, output_dir: Path
) -> str:
    """Generate a restrained, neutral typographic fallback SVG cover with title and author."""
    output_dir.mkdir(parents=True, exist_ok=True)

    words = title.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 <= 18:
            current = f"{current} {word}".strip()
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    lines = lines[:4]

    title_tspans = "".join(
        f'<text x="34" y="{128 + idx * 32}" fill="#243447" font-family="Georgia, \'Times New Roman\', serif" '
        f'font-size="22" font-weight="700">{html.escape(line)}</text>'
        for idx, line in enumerate(lines)
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 440" width="300" height="440">
  <rect width="300" height="440" fill="#F3F0E8"/>
  <rect x="0" y="0" width="12" height="440" fill="#243447"/>
  <rect x="24" y="24" width="252" height="392" fill="none" stroke="#D5CFC2" stroke-width="1.5"/>
  <text x="34" y="58" fill="#4F7C78" font-family="system-ui, sans-serif" font-size="11" font-weight="600" letter-spacing="1.5">{html.escape(genre.upper()[:24])}</text>
  <line x1="34" y1="74" x2="266" y2="74" stroke="#DFD9CC" stroke-width="1"/>
  {title_tspans}
  <line x1="34" y1="316" x2="96" y2="316" stroke="#C5A46D" stroke-width="2.5"/>
  <text x="34" y="348" fill="#292D32" font-family="system-ui, sans-serif" font-size="14" font-weight="600">{html.escape(author[:28])}</text>
  <text x="34" y="396" fill="#777777" font-family="system-ui, sans-serif" font-size="10" letter-spacing="2">BOOKWISE EDITION</text>
</svg>
"""
    file_path = output_dir / filename
    file_path.write_text(svg, encoding="utf-8")
    return f"/static/covers/{filename}"
