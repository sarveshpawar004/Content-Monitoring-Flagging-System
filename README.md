# Content Monitoring & Flagging System

A production-quality Django + Django REST Framework backend that:
- Stores keywords
- Imports external content
- Matches keywords against content with a deterministic scoring algorithm
- Generates and manages flags with human review support
- Enforces a strict suppression rule to avoid re-flagging content already reviewed as irrelevant

---

## Tech Stack

| Tool | Version |
|------|---------|
| Python | 3.10+ |
| Django | 5.2 |
| Django REST Framework | 3.17 |
| Database | SQLite (file: `db.sqlite3`) |
| HTTP client | `requests` |

---

## Project Structure

```
cms_project/          # Django project config
  settings.py
  urls.py

monitoring/           # Main application
  models.py           # Keyword, ContentItem, Flag
  serializers.py      # DRF serializers
  views.py            # API views (no business logic)
  urls.py             # URL routing
  admin.py            # Enhanced admin panel
  tests.py            # Unit + integration tests
  services/
    matcher.py        # Deterministic scoring logic
    suppression.py    # Suppression rule enforcement
    scanner.py        # Content fetch + scan orchestration

requirements.txt
README.md
```

---

## Setup Instructions

### 1. Clone / enter the project directory

```bash
cd "Crimson_Assignment"
```

### 2. Create and activate a virtual environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply database migrations

```bash
python manage.py migrate
```

### 5. (Optional) Create a superuser for the admin panel

```bash
python manage.py createsuperuser
```

### 6. Run the development server

```bash
python manage.py runserver
```

The API is now live at **`http://127.0.0.1:8000/`**  
Admin panel: **`http://127.0.0.1:8000/admin/`**

---

## API Endpoints

### `POST /keywords/` — Create a keyword

```bash
curl -X POST http://127.0.0.1:8000/keywords/ \
  -H "Content-Type: application/json" \
  -d '{"name": "python"}'
```

**Response (201 Created)**
```json
{
  "id": 1,
  "name": "python",
  "created_at": "2026-03-25T07:00:00Z"
}
```

---

### `POST /scan/` — Trigger a content scan

```bash
curl -X POST http://127.0.0.1:8000/scan/
```

**Response (200 OK)**
```json
{
  "status": "completed",
  "items_processed": 20,
  "flags_created": 14,
  "flags_updated": 0,
  "flags_suppressed": 0
}
```

> The scanner first tries to fetch posts from **[JSONPlaceholder](https://jsonplaceholder.typicode.com/posts)** (a free public REST API).  
> If the network is unavailable, it falls back to **5 built-in mock content items** covering topics like Python, Django, and REST APIs.

---

### `GET /flags/` — List all flags

```bash
# All flags (paginated)
curl http://127.0.0.1:8000/flags/

# Filter by status
curl "http://127.0.0.1:8000/flags/?status=pending"
curl "http://127.0.0.1:8000/flags/?status=relevant"
curl "http://127.0.0.1:8000/flags/?status=irrelevant"

# Filter by keyword name
curl "http://127.0.0.1:8000/flags/?keyword=python"

# Combine filters
curl "http://127.0.0.1:8000/flags/?status=pending&keyword=django"
```

**Response (200 OK)**
```json
{
  "count": 5,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "keyword": 1,
      "keyword_name": "python",
      "content_item": 3,
      "content_title": "Python is the best programming language",
      "content_source": "jsonplaceholder",
      "score": 70,
      "status": "pending",
      "created_at": "2026-03-25T07:00:00Z",
      "updated_at": "2026-03-25T07:00:00Z"
    }
  ]
}
```

---

### `PATCH /flags/{id}/` — Update flag status (human review)

```bash
curl -X PATCH http://127.0.0.1:8000/flags/1/ \
  -H "Content-Type: application/json" \
  -d '{"status": "relevant"}'

# Or mark as irrelevant (triggers suppression on next scan)
curl -X PATCH http://127.0.0.1:8000/flags/1/ \
  -H "Content-Type: application/json" \
  -d '{"status": "irrelevant"}'
```

**Valid status values:** `pending` | `relevant` | `irrelevant`

---

## Matching Logic

All matching is **case-insensitive** and uses plain string matching (no NLP).

| Scenario | Score |
|----------|-------|
| Keyword **exactly equals** the content title | **100** |
| Keyword is a **substring of the title** | **70** |
| Keyword is found **anywhere in the body** | **40** |
| No match | 0 (no flag created) |

**Priority:** Exact title → Partial title → Body. The highest applicable score is used.

**Implementation:** [`monitoring/services/matcher.py`](monitoring/services/matcher.py)

---

## Suppression Logic

> **This is the most critical business rule in the system.**

When a human reviewer marks a flag as **`irrelevant`**, the system must **not** re-flag the same content on subsequent scans — *unless* the content has actually changed.

### Rule

```
IF a previous flag exists with status = "irrelevant"
   AND content_item.last_updated <= flag.updated_at
→ SKIP creating/updating the flag (suppress it)

IF content_item.last_updated > flag.updated_at
→ The content was updated since review; re-open the flag (reset to "pending")
```

### Why this matters

Without suppression, every scan would drown reviewers in flags they've already dismissed. The `last_updated` timestamp comparison ensures the flag only re-surfaces when the underlying content has genuinely changed since the human's decision.

**Implementation:** [`monitoring/services/suppression.py`](monitoring/services/suppression.py)

---

## Running Tests

```bash
python manage.py test monitoring --verbosity=2
```

**Test coverage includes:**
- `matcher.py` — 10 test cases (exact/partial/body match, case-insensitivity, edge cases)
- `suppression.py` — 5 test cases (all status combinations, boundary timestamps)
- API endpoints — 10 integration tests (create, list, filter, patch, validation errors)

---

## Design Decisions & Assumptions

### Content Source: JSONPlaceholder (with mock fallback)

JSONPlaceholder (`https://jsonplaceholder.typicode.com/posts`) was chosen as the external content source because it is:
- Free and public (no API key required)
- Returns realistic structured content (`title` + `body`)
- Always available for demo purposes

If it becomes unreachable, 5 built-in mock posts covering Python, Django, REST APIs, ML, and DB optimisation are used as fallback.

### Deduplication

Content items are deduplicated by `(title, source)`. If the same post is fetched in a future scan, its body is compared; if it has changed, `last_updated` is refreshed, which can unsuppress previously irrelevant flags.

### Keyword normalisation

All keyword names are stored and matched in **lowercase**. This prevents duplicate keywords like `"Python"` and `"python"`.

### No Celery (by design)

The scan is triggered synchronously via `POST /scan/`. Celery integration is optional and out of scope for this implementation. The scan is wrapped in a single `@transaction.atomic` block for consistency.

### Pagination

All `GET /flags/` responses are paginated with a default page size of **20**. Use `?page=2` to load subsequent pages.
