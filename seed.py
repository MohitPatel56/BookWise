"""Repeatable database seeder and verified catalog importer for BookWise."""

import json
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import Book, Review, User

BASE_DIR = Path(__file__).resolve().parent
CATALOG_JSON_PATH = BASE_DIR / "data" / "books_catalog.json"

# Baseline books preserved for backwards compatibility if catalog JSON is absent
BASELINE_BOOKS = [
    {
        "slug": "dune",
        "title": "Dune",
        "author": "Frank Herbert",
        "genre": "Science Fiction",
        "language": "English",
        "pages": 688,
        "pub_year": 1965,
        "isbn": "9780441172719",
        "description": (
            "Set on the desert planet Arrakis, Dune tells the sweeping story of Paul Atreides "
            "as noble houses clash over the spice melange, ecology, prophecy, and survival "
            "across an interstellar empire."
        ),
    },
    {
        "slug": "project_hail_mary",
        "title": "Project Hail Mary",
        "author": "Andy Weir",
        "genre": "Science Fiction",
        "language": "English",
        "pages": 496,
        "pub_year": 2021,
        "isbn": "9780593135204",
        "description": (
            "A lone astronaut wakes from a coma aboard a deep-space vessel with amnesia and "
            "must use physics, engineering, and an unexpected alien friendship to save Earth "
            "from an astrophysical extinction crisis."
        ),
    },
    {
        "slug": "the_three_body_problem",
        "title": "The Three-Body Problem",
        "author": "Cixin Liu",
        "genre": "Science Fiction",
        "language": "English",
        "pages": 400,
        "pub_year": 2008,
        "isbn": "9780765382030",
        "description": (
            "A secret military signal transmitted into deep space draws the attention of an "
            "alien civilization on the brink of collapse, triggering a mind-bending scientific "
            "mystery spanning decades and virtual worlds."
        ),
    },
    {
        "slug": "the_name_of_the_wind",
        "title": "The Name of the Wind",
        "author": "Patrick Rothfuss",
        "genre": "Fantasy",
        "language": "English",
        "pages": 662,
        "pub_year": 2007,
        "isbn": "9780756404741",
        "description": (
            "The intimate first-person chronicle of Kvothe, a gifted musician, arcanist, and "
            "legendary wanderer who recounts his rise from orphaned troupe child to the most "
            "notorious wizard of his age."
        ),
    },
    {
        "slug": "mistborn_final_empire",
        "title": "Mistborn: The Final Empire",
        "author": "Brandon Sanderson",
        "genre": "Fantasy",
        "language": "English",
        "pages": 541,
        "pub_year": 2006,
        "isbn": "9780765350381",
        "description": (
            "In a world veiled in ash and ruled by an immortal tyrant, a street thief named Vin "
            "discovers allomantic metal-burning magic and joins a daring heist to overthrow an empire."
        ),
    },
    {
        "slug": "the_silent_patient",
        "title": "The Silent Patient",
        "author": "Alex Michaelides",
        "genre": "Thriller",
        "language": "English",
        "pages": 336,
        "pub_year": 2019,
        "isbn": "9781250301697",
        "description": (
            "After a famous painter shoots her husband and never speaks another word, a criminal "
            "psychotherapist becomes obsessed with uncovering the truth behind her silence."
        ),
    },
    {
        "slug": "gone_girl",
        "title": "Gone Girl",
        "author": "Gillian Flynn",
        "genre": "Mystery",
        "language": "English",
        "pages": 432,
        "pub_year": 2012,
        "isbn": "9780307588371",
        "description": (
            "On the morning of their fifth wedding anniversary, Amy Dunne vanishes without a trace, "
            "turning media scrutiny and hidden diary clues onto her increasingly suspect husband."
        ),
    },
    {
        "slug": "atomic_habits",
        "title": "Atomic Habits",
        "author": "James Clear",
        "genre": "Self-Help",
        "language": "English",
        "pages": 320,
        "pub_year": 2018,
        "isbn": "9780735211292",
        "description": (
            "A practical framework grounded in behavioral psychology and neuroscience explaining "
            "how tiny daily improvements compound into remarkable habits and lasting personal growth."
        ),
    },
    {
        "slug": "deep_work",
        "title": "Deep Work",
        "author": "Cal Newport",
        "genre": "Personal Development",
        "language": "English",
        "pages": 296,
        "pub_year": 2016,
        "isbn": "9781455586691",
        "description": (
            "An argument and tactical playbook for cultivating distraction-free concentration in "
            "a hyper-connected world so you can master complex skills and produce meaningful work."
        ),
    },
    {
        "slug": "clean_code",
        "title": "Clean Code",
        "author": "Robert C. Martin",
        "genre": "Technology",
        "language": "English",
        "pages": 464,
        "pub_year": 2008,
        "isbn": "9780132350884",
        "description": (
            "A software engineering handbook detailing timeless principles, naming craft, "
            "refactoring techniques, and unit testing practices for writing maintainable, readable code."
        ),
    },
    {
        "slug": "designing_data_intensive",
        "title": "Designing Data-Intensive Applications",
        "author": "Martin Kleppmann",
        "genre": "Technology",
        "language": "English",
        "pages": 611,
        "pub_year": 2017,
        "isbn": "9781449373320",
        "description": (
            "A deep architectural guide to distributed databases, replication, consensus, stream "
            "processing, and building reliable, scalable, and maintainable modern data systems."
        ),
    },
    {
        "slug": "sapiens",
        "title": "Sapiens: A Brief History of Humankind",
        "author": "Yuval Noah Harari",
        "genre": "History",
        "language": "English",
        "pages": 464,
        "pub_year": 2011,
        "isbn": "9780062316097",
        "description": (
            "From the cognitive revolution to modern biotechnology, Harari traces how Homo sapiens "
            "built shared myths, empires, economies, and science to reshape planet Earth."
        ),
    },
    {
        "slug": "the_silk_roads",
        "title": "The Silk Roads",
        "author": "Peter Frankopan",
        "genre": "History",
        "language": "English",
        "pages": 656,
        "pub_year": 2015,
        "isbn": "9781101912379",
        "description": (
            "A sweeping reassessment of world history told through the trade routes linking East "
            "and West, revealing how ideas, faiths, and empires moved across Eurasia."
        ),
    },
    {
        "slug": "steve_jobs",
        "title": "Steve Jobs",
        "author": "Walter Isaacson",
        "genre": "Biography",
        "language": "English",
        "pages": 656,
        "pub_year": 2011,
        "isbn": "9781451648539",
        "description": (
            "Based on dozens of candid interviews, this definitive biography explores the creative "
            "intensity, design perfectionism, and turbulent vision behind Apple and Pixar."
        ),
    },
    {
        "slug": "godan",
        "title": "Godan (The Gift of a Cow)",
        "author": "Munshi Premchand",
        "genre": "Classics",
        "language": "Hindi",
        "pages": 368,
        "pub_year": 1936,
        "isbn": "9780143423225",
        "description": (
            "Widely regarded as Premchand's finest Hindi novel, Godan portrays rural resilience, "
            "social struggle, and human dignity through the life of Hori, a modest farmer."
        ),
    },
    {
        "slug": "cien_anos_de_soledad",
        "title": "Cien años de soledad",
        "author": "Gabriel García Márquez",
        "genre": "Literary Fiction",
        "language": "English",
        "pages": 417,
        "pub_year": 1967,
        "isbn": "9780307474728",
        "description": (
            "The multi-generational magical realist saga of the Buendía family in the mythical "
            "town of Macondo, weaving love, solitude, fate, and Latin American history."
        ),
    },
    {
        "slug": "le_petit_prince",
        "title": "Le Petit Prince",
        "author": "Antoine de Saint-Exupéry",
        "genre": "Classics",
        "language": "English",
        "pages": 96,
        "pub_year": 1943,
        "isbn": "9780156012195",
        "description": (
            "A stranded aviator in the Sahara meets a young prince from a tiny asteroid, sparking "
            "poetic reflections on friendship, curiosity, love, and what truly matters in life."
        ),
    },
    {
        "slug": "thinking_fast_and_slow",
        "title": "Thinking, Fast and Slow",
        "author": "Daniel Kahneman",
        "genre": "Psychology",
        "language": "English",
        "pages": 499,
        "pub_year": 2011,
        "isbn": "9780374533557",
        "description": (
            "Nobel laureate Daniel Kahneman reveals the two systems driving human judgment—"
            "fast intuitive impulses and slow deliberate reasoning—and the cognitive biases we face."
        ),
    },
]


def import_catalog(catalog_path: Path = CATALOG_JSON_PATH) -> tuple[int, int]:
    """Idempotently import verified books and genuine covers without duplicates."""
    if not catalog_path.exists():
        return (0, 0)

    entries = json.loads(catalog_path.read_text(encoding="utf-8"))
    existing_books = Book.query.all()
    by_isbn: dict[str, Book] = {
        b.isbn.strip(): b for b in existing_books if b.isbn and b.isbn.strip()
    }
    by_ta: dict[tuple[str, str], Book] = {
        (b.title.strip().lower(), b.author.strip().lower()): b for b in existing_books
    }

    added = 0
    updated = 0

    for item in entries:
        isbn = (item.get("isbn") or "").strip() or None

        # Handle enrichment records for existing baseline ISBNs
        if item.get("is_existing_seed_enrichment"):
            target = by_isbn.get(isbn) if isbn else None
            if target:
                changed = False
                new_cover = item.get("cover_url")
                if new_cover and (not target.cover_url or target.cover_url.endswith(".svg")):
                    target.cover_url = new_cover
                    changed = True
                if item.get("publisher") and not target.publisher:
                    target.publisher = item["publisher"]
                    changed = True
                if item.get("external_rating") is not None and target.external_rating is None:
                    target.external_rating = float(item["external_rating"])
                    changed = True
                if item.get("external_ratings_count") and not target.external_ratings_count:
                    target.external_ratings_count = int(item["external_ratings_count"])
                    changed = True
                if changed:
                    updated += 1
            continue

        title = (item.get("title") or "").strip()
        author = (item.get("author") or "").strip()
        if not title or not author:
            continue

        ta_key = (title.lower(), author.lower())
        existing = (by_isbn.get(isbn) if isbn else None) or by_ta.get(ta_key)

        if existing:
            changed = False
            if item.get("cover_url") and (
                not existing.cover_url or existing.cover_url.endswith(".svg")
            ):
                existing.cover_url = item["cover_url"]
                changed = True
            if item.get("publisher") and not existing.publisher:
                existing.publisher = item["publisher"]
                changed = True
            if item.get("external_rating") is not None and existing.external_rating is None:
                existing.external_rating = float(item["external_rating"])
                changed = True
            if item.get("external_ratings_count") and not existing.external_ratings_count:
                existing.external_ratings_count = int(item["external_ratings_count"])
                changed = True
            if changed:
                updated += 1
            continue

        raw_lang = (item.get("language") or "English").strip()
        norm_lang = "Hindi" if raw_lang.lower() == "hindi" else "English"

        book = Book(
            title=title[:200],
            author=author[:150],
            genre=(item.get("genre") or "Fiction")[:64],
            language=norm_lang,
            pages=item.get("pages"),
            pub_year=item.get("pub_year"),
            isbn=isbn[:20] if isbn else None,
            publisher=(item.get("publisher") or None),
            cover_url=item.get("cover_url"),
            external_rating=(
                float(item["external_rating"])
                if item.get("external_rating") is not None
                else None
            ),
            external_ratings_count=int(item.get("external_ratings_count") or 0),
            description=(item.get("description") or "").strip(),
        )
        db.session.add(book)
        if isbn:
            by_isbn[isbn] = book
        by_ta[ta_key] = book
        added += 1

    db.session.commit()
    return (added, updated)


def _ensure_user(
    username: str,
    email: str,
    password: str,
    is_admin: bool,
    favorite_genre: str,
    bio: str,
) -> tuple[User, bool]:
    existing = User.query.filter(
        (User.username == username) | (User.email == email)
    ).first()
    if existing:
        return (existing, False)
    user = User(
        username=username,
        email=email,
        is_admin=is_admin,
        favorite_genre=favorite_genre,
        bio=bio,
    )
    user.set_password(password)
    db.session.add(user)
    return (user, True)


def seed_database() -> dict[str, int]:
    """Repeatable seed preserving existing user data while populating/updating catalog."""
    # 1. Ensure demo users exist without overwriting existing users
    mohit, _ = _ensure_user(
        "mohit",
        "mohit@bookwise.app",
        "AdminPass123!",
        True,
        "Science Fiction",
        "Founder & curator at BookWise. Passionate about sci-fi, distributed systems, and great stories.",
    )
    ananya, _ = _ensure_user(
        "ananya",
        "ananya@bookwise.app",
        "ReaderPass123!",
        False,
        "Fantasy",
        "Avid fantasy and mystery reader exploring worldbuilding and character-driven epics.",
    )
    rohan, _ = _ensure_user(
        "rohan",
        "rohan@bookwise.app",
        "ReaderPass123!",
        False,
        "Technology",
        "Software engineer who loves clean architecture, deep work, and hard science fiction.",
    )
    elena, _ = _ensure_user(
        "elena",
        "elena@bookwise.app",
        "ReaderPass123!",
        False,
        "Classics",
        "Multilingual literature enthusiast reading classics across English, Spanish, and French.",
    )
    db.session.flush()

    # 2. Ensure baseline 18 books exist (idempotent by ISBN)
    existing_by_isbn = {
        b.isbn.strip(): b for b in Book.query.all() if b.isbn and b.isbn.strip()
    }
    books_by_slug: dict[str, Book] = {}
    for item in BASELINE_BOOKS:
        book = existing_by_isbn.get(item["isbn"])
        if book is None:
            book = Book(
                title=item["title"],
                author=item["author"],
                genre=item["genre"],
                language=item["language"],
                pages=item["pages"],
                pub_year=item["pub_year"],
                isbn=item["isbn"],
                description=item["description"],
            )
            db.session.add(book)
            existing_by_isbn[item["isbn"]] = book
        books_by_slug[item["slug"]] = book
    db.session.flush()

    # 3. Seed initial community reviews & lists only if DB has zero reviews (never clobbers existing data)
    if Review.query.count() == 0:
        reviews_data = [
            (mohit, "dune", 5, "An unforgettable blend of ecology, politics, and mythic storytelling."),
            (mohit, "project_hail_mary", 5, "Pure scientific problem-solving joy from start to finish!"),
            (mohit, "designing_data_intensive", 5, "The single clearest blueprint for modern distributed systems."),
            (mohit, "atomic_habits", 4, "Actionable systems over vague goals—easy to apply right away."),
            (mohit, "the_silent_patient", 4, "Gripping psychological suspense with a genuinely surprising finale."),
            (rohan, "dune", 5, "Rich worldbuilding and philosophical depth that rewards rereading."),
            (rohan, "project_hail_mary", 5, "Rocky and Grace make this the most uplifting sci-fi novel in years."),
            (rohan, "the_three_body_problem", 5, "Astounding cosmic scale and mind-expanding physics concepts."),
            (rohan, "clean_code", 4, "Essential habits for keeping large codebases pleasant to work in."),
            (rohan, "designing_data_intensive", 5, "Every backend developer should read this cover to cover."),
            (rohan, "deep_work", 4, "Changed how I structure focused engineering blocks each morning."),
            (ananya, "the_name_of_the_wind", 5, "Lyrical prose and one of the most compelling magic academies in fantasy."),
            (ananya, "mistborn_final_empire", 5, "Clever magic system, tight heist pacing, and memorable characters."),
            (ananya, "the_silent_patient", 5, "Could not put it down—read the last hundred pages in one sitting."),
            (ananya, "gone_girl", 4, "Razor-sharp twists and brilliantly unreliable narration."),
            (ananya, "dune", 4, "Dense at first, then completely absorbing once Arrakis comes alive."),
            (elena, "le_petit_prince", 5, "Timeless wisdom disguised as a gentle fable. Even better in French."),
            (elena, "cien_anos_de_soledad", 5, "Extraordinary prose—a towering achievement of twentieth-century fiction."),
            (elena, "godan", 5, "Deeply humane and poignant portrait of rural India."),
            (elena, "sapiens", 4, "Sparked fascinating dinner-table conversations about human history."),
            (elena, "thinking_fast_and_slow", 4, "Dense with insights into how we misjudge probabilities every day."),
            (elena, "the_name_of_the_wind", 4, "Beautiful storytelling rhythm and vivid atmosphere."),
        ]
        for user, slug, rating, text in reviews_data:
            db.session.add(
                Review(
                    user_id=user.id,
                    book_id=books_by_slug[slug].id,
                    rating=rating,
                    review_text=text,
                )
            )

        for user, fav_slugs, rl_slugs in [
            (mohit, ["dune", "designing_data_intensive"], ["the_three_body_problem", "sapiens"]),
            (ananya, ["the_name_of_the_wind"], ["project_hail_mary"]),
            (rohan, ["the_three_body_problem"], ["thinking_fast_and_slow"]),
            (elena, ["cien_anos_de_soledad"], ["the_silk_roads"]),
        ]:
            for s in fav_slugs:
                if not user.has_favorited(books_by_slug[s].id):
                    user.favorite_books.append(books_by_slug[s])
            for s in rl_slugs:
                if not user.has_in_reading_list(books_by_slug[s].id):
                    user.reading_list_books.append(books_by_slug[s])

    db.session.commit()

    # 4. Import / enrich full 400+ book catalog
    added, updated = import_catalog()
    return {"added": added, "updated": updated, "total_books": Book.query.count()}


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        result = seed_database()
        print(
            f"Catalog sync complete: {result['added']} added, "
            f"{result['updated']} enriched, {result['total_books']} total books."
        )
