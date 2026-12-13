"""Fetch a verified catalog of 400+ real books and genuine covers from Open Library API.

Usage:
    python -u scripts/fetch_real_catalog.py
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import io
import json
from pathlib import Path
import re
import threading
from typing import Any

from PIL import Image
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
COVERS_DIR = BASE_DIR / "app" / "static" / "covers" / "catalog"
OUTPUT_JSON = DATA_DIR / "books_catalog.json"

_thread_local = threading.local()


def _get_session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        s = requests.Session()
        retry = Retry(total=2, backoff_factor=0.3, status_forcelist=[500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=20)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        s.headers.update(
            {"User-Agent": "BookWiseCatalogBuilder/1.0 (https://github.com/bookwise)"}
        )
        _thread_local.session = s
    return _thread_local.session


LANGUAGE_MAP = {
    "en": "English",
    "eng": "English",
    "hi": "Hindi",
    "hin": "Hindi",
    "es": "Spanish",
    "spa": "Spanish",
    "fr": "French",
    "fre": "French",
    "fra": "French",
    "de": "German",
    "ger": "German",
    "deu": "German",
    "ja": "Japanese",
    "jpn": "Japanese",
    "bn": "Bengali",
    "ben": "Bengali",
    "ta": "Tamil",
    "tam": "Tamil",
    "mr": "Marathi",
    "mar": "Marathi",
    "it": "Italian",
    "ita": "Italian",
    "pt": "Portuguese",
    "por": "Portuguese",
    "ru": "Russian",
    "rus": "Russian",
    "ar": "Arabic",
    "ara": "Arabic",
    "zh": "Chinese",
    "chi": "Chinese",
    "zho": "Chinese",
    "sa": "Sanskrit",
    "san": "Sanskrit",
    "ml": "Malayalam",
    "mal": "Malayalam",
    "ur": "Urdu",
    "urd": "Urdu",
}

GENRE_QUERIES: list[tuple[str, list[str]]] = [
    ("Fiction", ["subject:fiction", "indian fiction novel"]),
    ("Literary Fiction", ['subject:"literary fiction"', "literary novel award"]),
    ("Mystery", ["subject:mystery", "detective mystery"]),
    ("Thriller", ["subject:thrillers", "psychological thriller"]),
    ("Crime", ['subject:"crime fiction"', "detective crime"]),
    ("Romance", ["subject:romance", "contemporary romance"]),
    ("Fantasy", ["subject:fantasy", "epic fantasy"]),
    ("Science Fiction", ['subject:"science fiction"', "space opera cyberpunk"]),
    ("Horror", ["subject:horror", "gothic horror"]),
    ("Historical Fiction", ['subject:"historical fiction"', "historical novel"]),
    ("Adventure", ['subject:"adventure fiction"', "survival exploration"]),
    ("Biography", ["subject:biography", "historical biography"]),
    ("Autobiography", ["subject:autobiography", "memoir autobiography"]),
    ("History", ["subject:history", "history of india"]),
    ("Philosophy", ["subject:philosophy", "ethics stoicism philosophy"]),
    ("Psychology", ["subject:psychology", "cognitive psychology"]),
    ("Self-Help", ['subject:"self-help"', "habits self improvement"]),
    ("Personal Development", ["personal growth productivity", "leadership communication"]),
    ("Business", ["subject:business", "entrepreneurship management"]),
    ("Economics", ["subject:economics", "macroeconomics behavioral economics"]),
    ("Finance", ["subject:finance", "investing personal finance"]),
    ("Technology", ['subject:"computer science"', "software engineering artificial intelligence"]),
    ("Science", ["subject:science", "physics biology astrophysics"]),
    ("Mathematics", ["subject:mathematics", "mathematics number theory calculus"]),
    ("Education", ["subject:education", "teaching pedagogy learning"]),
    ("Politics", ['subject:"political science"', "democracy geopolitics government"]),
    ("Religion and Spirituality", ["subject:religion", "spirituality buddhism hinduism meditation"]),
    ("Poetry", ["subject:poetry", "poetry anthology"]),
    ("Classics", ["subject:classics", "classic literature"]),
    ("Young Adult", ['subject:"young adult fiction"', "young adult fantasy"]),
    ("Children's Literature", ['subject:"children\'s fiction"', "children storybooks"]),
    ("Graphic Novels", ['subject:"graphic novels"', "comics manga"]),
    ("Travel", ["subject:travel", "travelogue adventure travel"]),
    ("Health and Wellness", ["subject:health", "nutrition sleep fitness wellness"]),
    ("Environment", ["subject:ecology", "climate change environment nature"]),
]

SPECIAL_AUTHOR_QUERIES: list[tuple[str, str]] = [
    ("Classics", 'author:"Munshi Premchand"'),
    ("Literary Fiction", 'author:"R. K. Narayan"'),
    ("Literary Fiction", 'author:"Arundhati Roy"'),
    ("Historical Fiction", 'author:"Amitav Ghosh"'),
    ("Fiction", 'author:"Jhumpa Lahiri"'),
    ("Children's Literature", 'author:"Ruskin Bond"'),
    ("Children's Literature", 'author:"Sudha Murty"'),
    ("Poetry", 'author:"Rabindranath Tagore"'),
    ("Autobiography", "Wings of Fire Abdul Kalam"),
    ("Autobiography", "An Autobiography Mahatma Gandhi"),
    ("Fiction", 'author:"Vikram Seth"'),
    ("Fiction", 'author:"Salman Rushdie"'),
    ("Classics", 'author:"Gabriel Garcia Marquez"'),
    ("Classics", 'author:"Fyodor Dostoevsky"'),
    ("Fiction", 'author:"Haruki Murakami"'),
]

EXISTING_SEED_ISBNS = [
    "9780441172719",
    "9780593135204",
    "9780765382030",
    "9780756404741",
    "9780765350381",
    "9781250301697",
    "9780307588371",
    "9780735211292",
    "9781455586691",
    "9780132350884",
    "9781449373320",
    "9780062316097",
    "9781101912379",
    "9781451648539",
    "9780143423225",
    "9780307474728",
    "9780156012195",
    "9780374533557",
]


def _normalize_language(code: str | None) -> str:
    if not code:
        return "English"
    cleaned = code.strip().lower().split("-")[0]
    return LANGUAGE_MAP.get(cleaned, cleaned.capitalize() if len(cleaned) > 2 else "English")


def _extract_year(val: Any) -> int | None:
    if isinstance(val, int) and 1000 <= val <= 2027:
        return val
    if isinstance(val, str):
        m = re.search(r"\b(1[4-9]\d{2}|20[0-2]\d)\b", val)
        if m:
            return int(m.group(1))
    return None


def _clean_text(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = re.sub(r"\r?\n+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _download_cover(cover_id: int, hint: str) -> str | None:
    """Download real Open Library cover (-L with fallback to -M) and verify dimensions."""
    sess = _get_session()
    for size in ("L", "M"):
        url = f"https://covers.openlibrary.org/b/id/{cover_id}-{size}.jpg?default=false"
        try:
            resp = sess.get(url, timeout=10)
            if resp.status_code != 200 or len(resp.content) < 2500:
                continue
            img = Image.open(io.BytesIO(resp.content))
            w, h = img.size
            if w < 80 or h < 110:
                continue
            if img.mode != "RGB":
                img = img.convert("RGB")
            safe_key = re.sub(r"[^A-Za-z0-9_-]", "", hint)[:24]
            digest = hashlib.sha1(f"{cover_id}".encode("utf-8")).hexdigest()[:8]
            filename = f"{safe_key}_{digest}.jpg" if safe_key else f"ol_{cover_id}.jpg"
            out_path = COVERS_DIR / filename
            img.save(out_path, format="JPEG", quality=85, optimize=True)
            return f"/static/covers/catalog/{filename}"
        except Exception:
            continue
    return None


def _fetch_work_details(doc: dict[str, Any], genre: str) -> dict[str, Any] | None:
    """Fetch full description from Open Library work JSON and download genuine cover."""
    sess = _get_session()
    title = (doc.get("title") or "").strip()
    authors = doc.get("author_name") or []
    cover_i = doc.get("cover_i")
    work_key = doc.get("key")
    if not title or not authors or not cover_i or not work_key:
        return None

    desc = ""
    try:
        w_resp = sess.get(f"https://openlibrary.org{work_key}.json", timeout=8)
        if w_resp.status_code == 200:
            w_data = w_resp.json()
            raw_desc = w_data.get("description")
            if isinstance(raw_desc, dict):
                desc = raw_desc.get("value") or ""
            elif isinstance(raw_desc, str):
                desc = raw_desc
    except Exception:
        pass

    if not desc:
        fs = doc.get("first_sentence")
        if isinstance(fs, list) and fs:
            desc = str(fs[0])
        elif isinstance(fs, str):
            desc = fs

    desc = _clean_text(desc)
    if len(desc) < 35:
        return None

    isbns = doc.get("isbn") or []
    isbn = next((x for x in isbns if len(x) == 13 and x.isdigit()), None)
    if not isbn:
        isbn = next((x for x in isbns if len(x) in (10, 13)), None)

    local_cover = _download_cover(int(cover_i), isbn or title)
    if not local_cover:
        return None

    pubs = doc.get("publisher") or []
    langs = doc.get("language") or []
    pages = doc.get("number_of_pages_median")

    return {
        "title": title[:200],
        "author": ", ".join(authors[:2])[:150],
        "genre": genre,
        "description": desc[:3500],
        "isbn": isbn[:20] if isbn else None,
        "pub_year": _extract_year(doc.get("first_publish_year")),
        "language": _normalize_language(langs[0] if langs else "eng"),
        "publisher": pubs[0][:150] if pubs else None,
        "pages": int(pages) if isinstance(pages, int) and pages > 0 else None,
        "external_rating": (
            round(float(doc["ratings_average"]), 2) if doc.get("ratings_average") else None
        ),
        "external_ratings_count": (
            int(doc["ratings_count"]) if doc.get("ratings_count") else 0
        ),
        "cover_url": local_cover,
        "source_cover_url": f"https://covers.openlibrary.org/b/id/{cover_i}-L.jpg",
        "work_key": work_key,
    }


def _search_ol(query: str, limit: int = 24) -> list[dict[str, Any]]:
    sess = _get_session()
    url = "https://openlibrary.org/search.json"
    params = {
        "q": query,
        "limit": limit,
        "sort": "rating",
        "fields": (
            "key,title,author_name,first_publish_year,isbn,publisher,"
            "language,cover_i,number_of_pages_median,ratings_average,"
            "ratings_count,first_sentence"
        ),
    }
    try:
        resp = sess.get(url, params=params, timeout=15)
        if resp.status_code != 200:
            return []
        return resp.json().get("docs") or []
    except Exception:
        return []


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    COVERS_DIR.mkdir(parents=True, exist_ok=True)

    catalog: list[dict[str, Any]] = []
    seen_works: set[str] = set()
    seen_isbns: set[str] = set()
    seen_title_author: set[tuple[str, str]] = set()
    genre_counts: dict[str, int] = {}

    def can_accept_doc(doc: dict[str, Any]) -> bool:
        wk = doc.get("key")
        title = (doc.get("title") or "").strip().lower()
        authors = doc.get("author_name") or []
        if not wk or not title or not authors or not doc.get("cover_i"):
            return False
        if wk in seen_works:
            return False
        ta = (title, authors[0].strip().lower())
        if ta in seen_title_author:
            return False
        return True

    def register_book(book: dict[str, Any]) -> bool:
        wk = book.pop("work_key", None)
        isbn = book.get("isbn")
        ta = (book["title"].lower().strip(), book["author"].lower().split(",")[0].strip())
        if wk and wk in seen_works:
            return False
        if isbn and isbn in seen_isbns:
            return False
        if ta in seen_title_author:
            return False

        if wk:
            seen_works.add(wk)
        if isbn:
            seen_isbns.add(isbn)
        seen_title_author.add(ta)
        catalog.append(book)
        genre_counts[book["genre"]] = genre_counts.get(book["genre"], 0) + 1
        return True

    # 1. Enrich existing 18 seeded ISBNs with real Open Library covers
    print("1/3 Enriching existing 18 seeded ISBNs with genuine Open Library covers...")
    with ThreadPoolExecutor(max_workers=10) as pool:
        def fetch_seed_isbn(isbn: str):
            sess = _get_session()
            for size in ("L", "M"):
                url = f"https://covers.openlibrary.org/b/isbn/{isbn}-{size}.jpg?default=false"
                try:
                    r = sess.get(url, timeout=10)
                    if r.status_code == 200 and len(r.content) >= 2500:
                        img = Image.open(io.BytesIO(r.content))
                        if img.size[0] >= 80 and img.size[1] >= 110:
                            if img.mode != "RGB":
                                img = img.convert("RGB")
                            fn = f"seed_{isbn}.jpg"
                            img.save(COVERS_DIR / fn, format="JPEG", quality=85, optimize=True)
                            docs = _search_ol(f"isbn:{isbn}", limit=1)
                            doc = docs[0] if docs else {}
                            pubs = doc.get("publisher") or []
                            return {
                                "isbn": isbn,
                                "cover_url": f"/static/covers/catalog/{fn}",
                                "publisher": pubs[0][:150] if pubs else None,
                                "external_rating": round(float(doc["ratings_average"]), 2) if doc.get("ratings_average") else None,
                                "external_ratings_count": int(doc["ratings_count"]) if doc.get("ratings_count") else 0,
                                "is_existing_seed_enrichment": True,
                                "work_key": doc.get("key"),
                            }
                except Exception:
                    continue
            return None

        futures = {pool.submit(fetch_seed_isbn, isbn): isbn for isbn in EXISTING_SEED_ISBNS}
        for fut in as_completed(futures):
            res = fut.result()
            if res:
                wk = res.pop("work_key", None)
                if wk:
                    seen_works.add(wk)
                seen_isbns.add(res["isbn"])
                catalog.append(res)
                print(f"  Enriched ISBN {res['isbn']} -> {res['cover_url']}")

    # 2. Fetch Indian & international featured authors
    print("\n2/3 Fetching Indian & international authors...")
    with ThreadPoolExecutor(max_workers=12) as pool:
        for genre, query in SPECIAL_AUTHOR_QUERIES:
            docs = [d for d in _search_ol(query, limit=10) if can_accept_doc(d)]
            futs = [pool.submit(_fetch_work_details, d, genre) for d in docs[:6]]
            added = 0
            for fut in as_completed(futs):
                book = fut.result()
                if book and register_book(book):
                    added += 1
                    if added >= 3:
                        break
        print(f"  Total after featured authors: {len(catalog)}")

    # 3. Fetch across all 35 genres in parallel batches
    print("\n3/3 Fetching across all 35 genres (target ~12 books per genre)...")
    with ThreadPoolExecutor(max_workers=12) as pool:
        for genre, queries in GENRE_QUERIES:
            target = 12
            for q in queries:
                if genre_counts.get(genre, 0) >= target:
                    break
                docs = [d for d in _search_ol(q, limit=30) if can_accept_doc(d)]
                futs = [pool.submit(_fetch_work_details, d, genre) for d in docs[:22]]
                for fut in as_completed(futs):
                    if genre_counts.get(genre, 0) >= target:
                        break
                    book = fut.result()
                    if book:
                        register_book(book)
            print(f"  {genre:<28} -> {genre_counts.get(genre, 0):>2} books (total={len(catalog)})")

    OUTPUT_JSON.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDONE! Saved {len(catalog)} verified entries to {OUTPUT_JSON}")


if __name__ == "__main__":
    main()
