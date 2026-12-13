# BookWise — Book Review & Recommendation System

BookWise is a Flask-based book discovery, review, and personalized recommendation web application built with SQLAlchemy, Flask-Login, Flask-Migrate, Flask-WTF, scikit-learn (TF-IDF + cosine similarity), and Bootstrap 5.

---

## Key Features

- **Editorial Bookstore Interface**: Clean warm-white (`#FAFAF7`), deep navy (`#243447`), muted teal (`#4F7C78`), and muted gold (`#C5A46D`) palette with responsive 5-column bookstore cards, genuine Open Library book covers, and neutral typographic fallbacks.
- **436 Real Books Across 35 Genres**: Verified bibliographic data and genuine JPEG covers stored locally in `app/static/covers/catalog/` and `data/books_catalog.json`, spanning Fiction, Literary Fiction, Mystery, Thriller, Crime, Romance, Fantasy, Science Fiction, Horror, Historical Fiction, Adventure, Biography, Autobiography, History, Philosophy, Psychology, Self-Help, Personal Development, Business, Economics, Finance, Technology, Science, Mathematics, Education, Politics, Religion and Spirituality, Poetry, Classics, Young Adult, Children's Literature, Graphic Novels, Travel, Health and Wellness, and Environment — including Indian & international authors.
- **Hybrid Recommendation Engine (5-Tier Fallback)**:
  1. Content-based similarity (`TfidfVectorizer` + cosine similarity on title, author, genre, language, and description)
  2. Collaborative filtering (user-based rating similarity)
  3. Preferred genre recommendations
  4. Diverse popular & highly rated catalog picks
  5. Recently added books
- **Search & Multi-Facet Filtering**: Combined search by title, author, genre, or ISBN; filters for genre, language, publication era, and minimum rating; sorting by popularity, rating, title, author, newest additions, and publication year; and pagination.
- **User Dashboard & Lists**: Reading statistics (books reviewed, reading list count, favorites count, average rating given), My Reading List, My Favorites, Recently Reviewed, Personalized Recommendations, profile settings, and password management.
- **Admin Dashboard & Analytics**: Summary metrics, restrained Chart.js visualizations (books by genre, monthly registrations, review activity), searchable & genre-filterable book management CRUD, user role/password management, and persistent `AdminLog` audit trail.
- **Security**: Werkzeug password hashing, Flask-Login strong session protection, `HttpOnly` & `SameSite=Lax` cookies, CSRF protection on all forms and actions, role-based `@admin_required` guard, signed `URLSafeTimedSerializer` password reset tokens, and Jinja2 XSS auto-escaping.

---

## Database Migration & Catalog Seeding Commands

### Windows (PowerShell)

```powershell
cd C:\Users\patel\.gemini\antigravity\scratch\bookwise
.\.venv\Scripts\Activate.ps1

# Apply database migrations (preserves existing users, reviews, favorites, and lists)
$env:FLASK_APP = "run.py"
flask db upgrade

# Idempotent seed & catalog import (adds new books, enriches covers, never duplicates)
python seed.py
# Or using Flask CLI:
flask seed
flask import-catalog
```

### macOS / Linux (bash/zsh)

```bash
cd path/to/bookwise
source .venv/bin/activate
export FLASK_APP=run.py
flask db upgrade
python3 seed.py
```

---

## Running in VS Code

1. Open the folder `C:\Users\patel\.gemini\antigravity\scratch\bookwise` in VS Code (`File` -> `Open Folder...`).
2. Select the Python interpreter: press `Ctrl+Shift+P` -> **Python: Select Interpreter** -> choose `.\.venv\Scripts\python.exe`.
3. Open an integrated terminal (`Ctrl+\``), verify migrations and catalog are synced:
   ```powershell
   flask db upgrade
   python seed.py
   ```
4. Start the app from the terminal:
   ```powershell
   python run.py
   ```
   Or via Flask CLI:
   ```powershell
   flask run --debug
   ```
5. Open `http://127.0.0.1:5000` in your browser.

---

## Demo Login Credentials

| Role | Username | Email | Password |
| :--- | :--- | :--- | :--- |
| **Admin** | `mohit` | `mohit@bookwise.app` | `AdminPass123!` |
| **Reader** | `ananya` | `ananya@bookwise.app` | `ReaderPass123!` |
| **Reader** | `rohan` | `rohan@bookwise.app` | `ReaderPass123!` |
| **Reader** | `elena` | `elena@bookwise.app` | `ReaderPass123!` |

---

## Running Automated Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
