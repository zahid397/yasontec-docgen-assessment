# Changelog & Engineering Summary

All existing tests in `tests/` were kept unmodified. Each distinct bug was fixed in a separate Git commit.

## Part 2: Bug Fixes (11 Confirmed Bugs)

### 1. Server fails to start on import (`7b64405`)
- **Where:** `app/services.py` (module import)
- **Why (Root Cause):** Typo in package name (`from docx_tpl import DocxTemplate` instead of `docxtpl`), raising `ModuleNotFoundError` at startup.
- **How Fixed:** Changed import to `from docxtpl import DocxTemplate`.
- **Verification:** `tests/test_context.py`, `tests/test_template.py`, and `uvicorn app.main:app` import cleanly.

### 2. Document total omits the last item (`81e7362`)
- **Where:** `app/utils.py` — `calculate_total()`
- **Why (Root Cause):** Off-by-one loop bound `for i in range(len(items) - 1):` skipped the final fee item.
- **How Fixed:** Iterated over every item in `items`.
- **Verification:** `tests/test_utils.py::test_calculate_total_includes_every_item` passes.

### 3. Floating-point precision drift in monetary totals (Hidden Bug) (`ae39a19`)
- **Where:** `app/utils.py` — `calculate_total()`
- **Why (Root Cause):** Binary floating-point addition accumulated rounding artifacts (e.g., `0.1 + 0.2 = 0.30000000000000004`), which also corrupted historical totals in `legacy_documents.db` (row 5).
- **How Fixed:** Switched summation to `decimal.Decimal(str(item["amount"]))` and converted the exact sum to `float`.
- **Verification:** `tests/test_utils.py::test_calculate_total_is_exact_for_money` passes.

### 4. Amounts lose decimal paisa/cents (`e755b14`)
- **Where:** `app/utils.py` — `format_amount()`
- **Why (Root Cause):** Casting with `int(amount)` truncated all fractional digits (`2500.50` became `2,500`).
- **How Fixed:** Quantized with `Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` and formatted as `f"{quantized:,.2f}"`.
- **Verification:** `tests/test_utils.py::test_format_amount_keeps_two_decimals` passes.

### 5. Document date displays minutes instead of month (`6765576`)
- **Where:** `app/utils.py` — `format_date()`
- **Why (Root Cause):** Used `%M` (minutes, always `00` for a parsed date) instead of `%m` (month) in `strftime("%d/%M/%Y")`.
- **How Fixed:** Changed format string to `"%d/%m/%Y"`.
- **Verification:** `tests/test_utils.py::test_format_date_day_month_year` passes.

### 6. Bangla applicant names collapse to `.docx` and overwrite each other (`a2cb027`)
- **Where:** `app/utils.py` — `safe_filename()`
- **Why (Root Cause):** Regex `re.sub(r"[^A-Za-z0-9]+", "_", applicant_name)` stripped all Unicode/Bangla characters, producing an empty base name (`".docx"`), and lacked a uniqueness suffix so repeated or Bangla names overwrote existing files.
- **How Fixed:** Added `"application"` fallback when sanitized name is empty and appended an 8-character `uuid.uuid4().hex[:8]` suffix (`<base>_<hex>.docx`).
- **Verification:** `tests/test_utils.py::test_safe_filename_for_english_name` and `test_safe_filename_never_empty_and_unique_for_bangla_names` pass.

### 7. Server crashes when optional `address` is `None` (`bbe2f99`)
- **Where:** `app/services.py` — `build_context()`
- **Why (Root Cause):** Called `data["address"].strip()` unconditionally even though `address` is `Optional[str] = None`, raising `AttributeError`.
- **How Fixed:** Changed to `(data.get("address") or "").strip()`.
- **Verification:** `tests/test_context.py::test_context_without_address_does_not_crash` passes.

### 8. Cross-request data leakage via mutable default dict (Hidden Bug) (`df7c87b`)
- **Where:** `app/services.py` — `build_context(data, context={})`
- **Why (Root Cause):** Python evaluates default mutable arguments once at function definition time. Every call without an explicit `context` shared the same dictionary, causing optional keys like `remarks` from one applicant to persist onto subsequent applicants' documents.
- **How Fixed:** Changed signature to `def build_context(data, context=None):` and initialized `context = {}` per call.
- **Verification:** `tests/test_context.py::test_one_applicant_does_not_affect_the_next` passes.

### 9. Swapped `applicant_name` and `file_path` in database inserts (`fbc944b`)
- **Where:** `app/db.py` — `save_document()`
- **Why (Root Cause):** Positional parameters in `INSERT INTO documents (applicant_name, file_path, ...)` passed `(file_path, applicant_name, ...)`.
- **How Fixed:** Corrected tuple order to `(applicant_name, file_path, total_amount, ...)`.
- **Verification:** `tests/test_db.py::test_saved_record_has_correct_fields` and `test_list_documents_newest_first` pass.

### 10. SQL injection & apostrophe crash in `search_documents` (Hidden Security Bug) (`2aec412`)
- **Where:** `app/db.py` — `search_documents()`
- **Why (Root Cause):** Directly interpolated user input into SQL via f-string (`WHERE applicant_name LIKE '%{name}%'`). Searching for `"O'Brien"` (`sample_data/request_obrien.json`) raised `sqlite3.OperationalError` and allowed SQL injection.
- **How Fixed:** Replaced with a parameterized query using `?` placeholder and `(f"%{name}%",)`.
- **Verification:** `tests/test_features.py::test_search_documents_handles_apostrophe_and_sql_injection` passes.

### 11. Empty Amount column in generated Word documents (`01a7fd3`)
- **Where:** `templates/application_template.docx` (fee table row 2)
- **Why (Root Cause):** Typo in template placeholder: `{{ item.amount_dispaly }}` instead of `{{ item.amount_display }}`. Jinja2 silently rendered the undefined key as empty.
- **How Fixed:** Updated `word/document.xml` in `templates/application_template.docx` to `{{ item.amount_display }}`.
- **Verification:** `tests/test_template.py::test_every_template_variable_exists_in_context` passes and generated `.docx` table displays all amounts.

---

## Part 3: Implemented Features

1. **Optional `reference_number` (`eaff443`):**
   - Added `reference_number: Optional[str] = None` to `ApplicationRequest` (`app/models.py`), populated `context["reference_number"]` in `app/services.py`, and added `{%p if reference_number %}Reference No: {{ reference_number }}{%p endif %}` directly under `Applicant Name` in `templates/application_template.docx`. When omitted, no blank line or `"None"` appears.
2. **Optional `currency` defaulting to `"BDT"` (`816663e`):**
   - Added `currency: str = "BDT"` to `ApplicationRequest`, passed normalized `context["currency"]`, added optional `currency` arg to `format_amount()`, and updated `templates/application_template.docx` to render `{{ currency }} {{ item.amount_display }}` and `{{ currency }} {{ total_display }}`. Preserves full backward compatibility with existing tests (`amount_display` / `total_display` remain numeric formatted strings).
3. **Strict Input Validation (`5120916`):**
   - Added Pydantic validators in `app/models.py` (Pydantic v2 `@field_validator` with v1 fallback) rejecting empty `items`, non-positive or non-finite `amount`, invalid calendar dates (`2026-02-30`), non-ISO dates, future dates, blank `applicant_name` / item `description`, and invalid currency codes with HTTP 422. Verified against `sample_data/request_invalid.json`.
4. **Automatic Database Migration & SQL Monthly Report (`d52f528`):**
   - Updated `db.init_db()` to detect legacy schemas via `PRAGMA table_info(documents)`, add `application_date TEXT` when missing, and backfill existing rows using `substr(created_at, 1, 10)` without losing data.
   - Updated `db.save_document()` to store `application_date` while keeping it optional for backward compatibility with existing tests.
   - Added `db.get_monthly_report(year)` using SQL `GROUP BY substr(application_date, 1, 7)` and `ROUND(SUM(total_amount), 2)`, exposed via `GET /reports/monthly?year=YYYY`.
5. **Document Download Endpoint (`d52f528`):**
   - Added `GET /documents/{id}/download` in `app/main.py` returning `FileResponse` for valid `.docx` files and HTTP 404 when the record ID does not exist or the file is missing on disk.

## Bonus Features & Legacy Data Quality Analysis

- **Optional PDF Export (`d52f528`):** Added `?include_pdf=true` query parameter on `POST /generate`, invoking `convert_to_pdf()` (LibreOffice) and returning `pdf_path`. Verified with `sample_data/request_new_fields.json`.
- **Legacy Database Data Quality Findings & Repair Script (`8e118c9`):**
  Inspecting `sample_data/legacy_documents.db` revealed three historical data defects left by earlier bugs:
  1. **All 6 rows** have `applicant_name` and `file_path` swapped (e.g., `applicant_name = 'output/Tanvir_Ahmed.docx'`, `file_path = 'Tanvir Ahmed'`).
  2. **Row 4 (`রহিম উদ্দিন`)** has a corrupted empty filename `'output/.docx'`.
  3. **Row 5 (`Nusrat Jahan`)** has floating-point drift `total_amount = 0.30000000000000004` instead of `0.3`.
  Added `scripts/repair_legacy_db.py`, a safe, idempotent one-time repair script with `--dry-run` support and automatic `.bak` backup creation.
- **Not Implemented (Bonus):** LLM-generated "Summary" paragraph was skipped to keep focus on core reliability and verified deliverables.

## Verification Summary

- **Automated tests (`5877e90`):** 19 passed, 0 failed (12 original unmodified tests + 7 new tests in `tests/test_features.py`).
- **Live HTTP verification:** Tested `GET /health`, `POST /generate?include_pdf=true` with `sample_data/request_new_fields.json`, `POST /generate` with `sample_data/request_invalid.json` (422), `GET /documents/{id}/download` (200 & 404), and `GET /reports/monthly?year=2026` on migrated `legacy_documents.db`.
