"""Hybrid book recommendation engine with multi-tier fallback hierarchy.

Hierarchy:
1. Content-based similarity (TF-IDF + cosine similarity over title, author, genre, language, description)
2. Collaborative filtering (user-based rating similarity)
3. Preferred genre recommendations (user's favorite_genre)
4. Diverse popular & highly rated books across genres
5. Recently added books
"""

from collections import defaultdict
from dataclasses import dataclass
import math
from typing import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models import Book, Review, User


@dataclass
class RecommendationItem:
    """Represents a recommended book with an explanation label and score."""

    book: Book
    score: float
    reason: str


def _book_feature_text(book: Book) -> str:
    """Build weighted metadata text representation for TF-IDF vectorization."""
    return (
        f"{book.title} {book.genre} {book.genre} {book.author} {book.author} "
        f"{book.language} {book.description}"
    )


def get_similar_books(book_id: int, limit: int = 4) -> list[RecommendationItem]:
    """Return top content-similar books using TF-IDF and cosine similarity."""
    books: list[Book] = Book.query.order_by(Book.id).all()
    if len(books) < 2:
        return []

    target_idx = next((idx for idx, b in enumerate(books) if b.id == book_id), None)
    if target_idx is None:
        return []

    target_book = books[target_idx]
    corpus = [_book_feature_text(b) for b in books]

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=8000)
    tfidf_matrix = vectorizer.fit_transform(corpus)
    similarities = cosine_similarity(tfidf_matrix[target_idx], tfidf_matrix).flatten()

    scored: list[tuple[int, float]] = [
        (idx, float(sim))
        for idx, sim in enumerate(similarities)
        if idx != target_idx
    ]
    scored.sort(
        key=lambda item: (item[1], books[item[0]].average_rating, books[item[0]].popularity_score),
        reverse=True,
    )

    results: list[RecommendationItem] = []
    for idx, sim in scored[:limit]:
        candidate = books[idx]
        if candidate.author == target_book.author:
            reason = f"More by {candidate.author}"
        elif candidate.genre == target_book.genre:
            reason = f"Similar in {candidate.genre}"
        else:
            reason = "Related themes"
        results.append(RecommendationItem(book=candidate, score=round(sim, 3), reason=reason))
    return results


def _collaborative_scores(
    target_user: User, books_by_id: dict[int, Book], exclude_ids: set[int]
) -> dict[int, tuple[float, str]]:
    """Compute user-based collaborative filtering scores for unrated books."""
    all_reviews: list[Review] = Review.query.all()
    user_ratings: dict[int, dict[int, int]] = defaultdict(dict)
    for rev in all_reviews:
        user_ratings[rev.user_id][rev.book_id] = rev.rating

    target_ratings = user_ratings.get(target_user.id, {})
    if not target_ratings:
        return {}

    target_mean = sum(target_ratings.values()) / len(target_ratings)
    similar_users: list[tuple[int, float]] = []

    for other_id, other_ratings in user_ratings.items():
        if other_id == target_user.id:
            continue
        common_books = set(target_ratings.keys()) & set(other_ratings.keys())
        if not common_books:
            continue

        vec_a = [target_ratings[b] - 3.0 for b in common_books]
        vec_b = [other_ratings[b] - 3.0 for b in common_books]
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0 or norm_b == 0:
            diff_sum = sum(abs(target_ratings[b] - other_ratings[b]) for b in common_books)
            sim = max(0.0, 1.0 - diff_sum / (4.0 * len(common_books)))
        else:
            sim = dot / (norm_a * norm_b)

        if sim > 0.1:
            similar_users.append((other_id, sim))

    if not similar_users:
        return {}

    weighted_sums: dict[int, float] = defaultdict(float)
    sim_totals: dict[int, float] = defaultdict(float)
    for other_id, sim in similar_users:
        for book_id, rating in user_ratings[other_id].items():
            if book_id in exclude_ids or book_id not in books_by_id:
                continue
            if rating >= 4:
                weighted_sums[book_id] += sim * (rating - target_mean + 3.0)
                sim_totals[book_id] += sim

    scores: dict[int, tuple[float, str]] = {}
    for book_id, total in weighted_sums.items():
        if sim_totals[book_id] > 0:
            scores[book_id] = (total / sim_totals[book_id], "Readers with similar taste")
    return scores


def _content_user_scores(
    seed_books: Sequence[Book], all_books: list[Book], exclude_ids: set[int]
) -> dict[int, tuple[float, str]]:
    """Compute TF-IDF similarity from a user's liked, favorited, or reading-list books."""
    if not seed_books or len(all_books) < 2:
        return {}

    id_to_idx = {b.id: idx for idx, b in enumerate(all_books)}
    corpus = [_book_feature_text(b) for b in all_books]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=8000)
    tfidf_matrix = vectorizer.fit_transform(corpus)

    seed_indices = [id_to_idx[s.id] for s in seed_books if s.id in id_to_idx]
    if not seed_indices:
        return {}

    sim_rows = cosine_similarity(tfidf_matrix[seed_indices], tfidf_matrix)

    best_scores: dict[int, tuple[float, str]] = {}
    for row_pos, seed in enumerate([s for s in seed_books if s.id in id_to_idx]):
        row_sims = sim_rows[row_pos]
        for idx, candidate in enumerate(all_books):
            if candidate.id in exclude_ids:
                continue
            sim = float(row_sims[idx])
            if sim <= 0.05:
                continue
            prev = best_scores.get(candidate.id)
            if prev is None or sim > prev[0]:
                best_scores[candidate.id] = (sim, f"Because you liked {seed.title}")
    return best_scores


def get_personalized_recommendations(
    user: User | None,
    limit: int = 8,
    selected_genre: str | None = None,
) -> list[RecommendationItem]:
    """Generate hybrid recommendations following a strict 5-tier fallback hierarchy."""
    all_books: list[Book] = Book.query.all()
    if not all_books:
        return []

    books_by_id = {b.id: b for b in all_books}
    recommendations: list[RecommendationItem] = []
    chosen_ids: set[int] = set()
    rated_ids: set[int] = set()
    exclude_ids: set[int] = set()

    if user is not None and user.is_authenticated:
        user_reviews = user.reviews.all()
        rated_ids = {r.book_id for r in user_reviews}
        fav_books = user.favorite_books.all()
        reading_books = user.reading_list_books.all()
        exclude_ids = rated_ids | {b.id for b in fav_books} | {b.id for b in reading_books}

        # Tier 1 & Tier 2: Content-based + Collaborative filtering
        collab = _collaborative_scores(user, books_by_id, exclude_ids)

        liked_books_map: dict[int, Book] = {}
        for rev in user_reviews:
            if rev.rating >= 4 and rev.book_id in books_by_id:
                liked_books_map[rev.book_id] = books_by_id[rev.book_id]
        for b in fav_books + reading_books:
            liked_books_map[b.id] = b

        content = _content_user_scores(list(liked_books_map.values()), all_books, exclude_ids)

        combined: list[tuple[int, float, str]] = []
        for cid in set(collab.keys()) | set(content.keys()):
            c_score, c_reason = collab.get(cid, (0.0, ""))
            t_score, t_reason = content.get(cid, (0.0, ""))
            blended = (0.55 * (c_score / 5.0)) + (0.45 * t_score)
            reason = c_reason if (c_score >= t_score * 5.0 and c_reason) else (t_reason or c_reason)
            combined.append((cid, blended, reason))

        combined.sort(
            key=lambda x: (x[1], books_by_id[x[0]].average_rating, books_by_id[x[0]].popularity_score),
            reverse=True,
        )
        for cid, score, reason in combined:
            if len(recommendations) >= limit:
                break
            chosen_ids.add(cid)
            recommendations.append(
                RecommendationItem(book=books_by_id[cid], score=round(score, 3), reason=reason)
            )

        # Tier 3: Preferred genre recommendations (or explicitly selected genre)
        pref_genre = selected_genre or user.favorite_genre
        if len(recommendations) < limit and pref_genre:
            genre_matches = [
                b
                for b in all_books
                if b.id not in chosen_ids
                and b.id not in exclude_ids
                and b.genre.lower() == pref_genre.lower()
            ]
            genre_matches.sort(
                key=lambda b: (b.average_rating, b.popularity_score),
                reverse=True,
            )
            for b in genre_matches:
                if len(recommendations) >= limit:
                    break
                chosen_ids.add(b.id)
                recommendations.append(
                    RecommendationItem(
                        book=b,
                        score=round(b.average_rating / 5.0, 3) if b.average_rating else 0.6,
                        reason=f"Top pick in {pref_genre}",
                    )
                )

    elif selected_genre:
        genre_matches = [
            b
            for b in all_books
            if b.id not in chosen_ids and b.genre.lower() == selected_genre.lower()
        ]
        genre_matches.sort(key=lambda b: (b.average_rating, b.popularity_score), reverse=True)
        for b in genre_matches:
            if len(recommendations) >= limit:
                break
            chosen_ids.add(b.id)
            recommendations.append(
                RecommendationItem(
                    book=b,
                    score=round(b.average_rating / 5.0, 3) if b.average_rating else 0.6,
                    reason=f"Top pick in {selected_genre}",
                )
            )

    # Tier 4: Popular & highly rated books with genre diversity (cold-start & backfill)
    if len(recommendations) < limit:
        popular = [
            b for b in all_books if b.id not in chosen_ids and b.id not in exclude_ids
        ]
        popular.sort(
            key=lambda b: (b.average_rating, b.popularity_score),
            reverse=True,
        )
        genre_cap: dict[str, int] = defaultdict(int)
        deferred: list[Book] = []
        for b in popular:
            if len(recommendations) >= limit:
                break
            if genre_cap[b.genre] >= 2:
                deferred.append(b)
                continue
            genre_cap[b.genre] += 1
            chosen_ids.add(b.id)
            reason = (
                f"Highly rated ({b.average_rating:.1f}★)"
                if b.average_rating > 0
                else f"Featured in {b.genre}"
            )
            recommendations.append(
                RecommendationItem(
                    book=b,
                    score=round(b.average_rating / 5.0, 3) if b.average_rating else 0.5,
                    reason=reason,
                )
            )
        for b in deferred:
            if len(recommendations) >= limit:
                break
            chosen_ids.add(b.id)
            recommendations.append(
                RecommendationItem(
                    book=b,
                    score=round(b.average_rating / 5.0, 3) if b.average_rating else 0.5,
                    reason="Popular with readers",
                )
            )

    # Tier 5: Recently added books (guarantee non-empty whenever unrated books exist)
    if len(recommendations) < limit:
        recent = [
            b for b in all_books if b.id not in chosen_ids and b.id not in rated_ids
        ]
        recent.sort(key=lambda b: (b.created_at, b.id), reverse=True)
        for b in recent:
            if len(recommendations) >= limit:
                break
            chosen_ids.add(b.id)
            recommendations.append(
                RecommendationItem(
                    book=b,
                    score=0.4,
                    reason="Recently added",
                )
            )

    return recommendations
