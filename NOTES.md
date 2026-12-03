# Architecture Notes & Setup Guide

## How a `/generate` Request Flows Through the Service

1. A client sends `POST /generate` (with optional `?include_pdf=true`) to `app/main.py`, where FastAPI parses and validates the JSON body against `ApplicationRequest` (`app/models.py`), rejecting invalid dates, empty items, or non-positive amounts with HTTP 422.
2. `generate()` dumps the validated model into a dictionary and passes it to `build_context()` in `app/services.py`.
3. `build_context()` creates a fresh context dictionary, normalizes text fields (`applicant_name`, optional `address`, optional `reference_number`, `currency` defaulting to `BDT`), formats `application_date` via `format_date()`, computes exact totals via `calculate_total()` (`Decimal`), and formats each item and total via `format_amount()` (`app/utils.py`).
4. `render_document()` loads `templates/application_template.docx` with `docxtpl.DocxTemplate`, renders the Jinja2 tags, generates a unique filesystem-safe filename via `safe_filename()`, and saves the `.docx` under `output/`.
5. If `include_pdf=true` is requested, `convert_to_pdf()` invokes LibreOffice headless (`soffice`) to produce a sibling `.pdf`.
6. `db.save_document()` (`app/db.py`) inserts the applicant name, file path, exact total amount, current timestamp (`created_at`), and ISO `application_date` into `documents.db` (which `db.init_db()` initializes and auto-migrates at startup) and returns the new row `id`.
7. Finally, `generate()` returns JSON containing `id`, `file_path`, `total`, `currency` (and `pdf_path` if requested).

### Original Design Risks Identified

- **Mutable default argument in `build_context(data, context={})`:** Shared state across HTTP requests caused optional fields (`remarks`) from one applicant to leak onto subsequent applicants' documents.
- **Unparameterized SQL in `search_documents()`:** Direct f-string interpolation (`LIKE '%{name}%'`) allowed SQL injection and crashed on names containing apostrophes (e.g., `Sean O'Brien`).
- **Floating-point arithmetic for currency:** Summing Python floats introduced binary precision drift (`0.1 + 0.2 -> 0.30000000000000004`), corrupting stored totals.
- **ASCII-only filename sanitization without uniqueness:** Non-ASCII (Bangla) names collapsed to `.docx`, overwriting each other; identical English names also overwrote prior files.
- **No schema migration or startup lifecycle guard:** Legacy SQLite databases lacked `application_date`, risking data loss or crashes during upgrades, and SQLite connections were not closed inside `try/finally`.
- **Absolute file paths stored in SQLite:** Storing full host-specific paths can break downloads if the repo directory is moved; `GET /documents/{id}/download` resolves relative paths safely against `BASE_DIR`, though storing relative paths is a good future improvement.
- **Multi-currency aggregation in monthly reports:** `GET /reports/monthly` sums `total_amount` across all rows in SQL as specified, even if records mix currencies (e.g., BDT and USD). In production, storing a `currency` column and grouping by `(month, currency)` would prevent cross-currency summation.

---

## Setup & Execution Instructions

- **Python version:** Python 3.10+ (developed and verified on Python 3.11.2)
- **Virtual environment & dependencies:**
  ```bash
  python -m venv .venv
  # macOS/Linux:
  source .venv/bin/activate
  # Windows:
  .venv\Scripts\activate

  pip install -r requirements.txt
  ```
- **Run the API server:**
  ```bash
  uvicorn app.main:app --reload
  # Swagger UI: http://127.0.0.1:8000/docs
  ```
- **Run automated tests:**
  ```bash
  pytest -v
  ```
- **Test legacy database migration and monthly report:**
  ```bash
  cp sample_data/legacy_documents.db documents.db
  uvicorn app.main:app --reload
  # In another terminal:
  curl -X POST http://127.0.0.1:8000/generate \
    -H "Content-Type: application/json" \
    -d @sample_data/request_new_fields.json
  curl "http://127.0.0.1:8000/reports/monthly?year=2026"
  ```
- **Optional one-time legacy data quality repair:**
  ```bash
  python3 scripts/repair_legacy_db.py documents.db --dry-run
  python3 scripts/repair_legacy_db.py documents.db
  ```

---

## Implemented Functionality

- Fixed all 8 user-reported bugs and 3 additional hidden bugs (11 atomic Git commits).
- Added optional `reference_number` (conditionally rendered under applicant name in `application_template.docx` with zero blank lines when omitted).
- Added optional `currency` defaulting to `BDT` while maintaining backward compatibility with existing clients and unmodified tests.
- Added strict Pydantic input validation (HTTP 422 for invalid/future dates, empty items, non-positive amounts, blank names/descriptions, invalid currency).
- Added automatic idempotent SQLite migration for `application_date` (backfilling from `substr(created_at, 1, 10)` without losing legacy rows) and `GET /reports/monthly?year=YYYY` computed strictly in SQL.
- Added `GET /documents/{id}/download` returning `.docx` or HTTP 404 when the ID or file is missing.
- **Bonus implemented:** Optional `?include_pdf=true` on `POST /generate` (via LibreOffice) and `scripts/repair_legacy_db.py` for historical data-quality cleanup.

## Known Limitations & Remaining Items

- **AI Summary bonus:** Not implemented (prioritized core bugs, all 5 required features, PDF export, and legacy data repair).
- **Cross-currency reporting:** As noted above, `documents` does not yet store a `currency` column, so `GET /reports/monthly` sums `total_amount` directly per month as requested.
- **Offline sandbox verification note:** During offline execution, `docxtpl` and `pytest` were not pre-installed in the offline sandbox environment; all 19 tests (12 original + 7 new) and the live Uvicorn HTTP endpoints were executed and verified using a local Jinja2/OOXML `docxtpl`-compatible test harness outside the repository. Run `pip install -r requirements.txt && pytest -v` in your local environment with official `docxtpl` and `pytest` installed before final submission.
