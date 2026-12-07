# File Change List

This is the complete source change set for the recreated application. Paths are relative to the project root (`retail-demand-forecaster/`).

The local `.env` file is intentionally excluded: it contains this machine's MySQL credentials, is listed in `.gitignore`, and must not be committed or shared. Use `.env.example` as the template.

## Added files

| File | Purpose |
|---|---|
| `frontend/js/graph.js` | Dedicated graph layout. Renders context metrics and a large version of the existing SVG chart from the prediction already held in memory. Includes an empty state when no prediction exists. |
| `frontend/js/history.js` | Dedicated prediction-history layout. Renders loading, error/retry, empty, paginated list, and full detail views using only data returned by the API. |
| `tests/verify_history_api.py` | End-to-end verification of the new history endpoints: persistence, newest-first ordering, pagination, detail payloads, 404/422 handling, and no rows for rejected/failed predictions. |

## Modified files

| File | Change |
|---|---|
| `backend/main.py` | Added `GET /api/history` and `GET /api/history/{prediction_id}` read-only routes plus a row-to-schema mapper. Existing prediction/save behavior is untouched. |
| `backend/schemas.py` | Added `PredictionHistoryItem`, `PredictionHistoryPage`, and `PredictionHistoryDetail` Pydantic models. Existing request/response models are unchanged. |
| `backend/requirements.txt` | Declared `httpx2` for FastAPI/Starlette `TestClient` only. Runtime application code does not import it. |
| `requirements.txt` | Same test dependency declaration at the project root. |
| `frontend/index.html` | Wrapped the original workflow in `#main-view`; added hidden `#graph-view` and `#history-view` containers; added the header **Prediction History** link. Existing markup inside the workspace is unchanged. |
| `frontend/css/style.css` | Added styles for the header navigation link, view toolbars, graph context cards, history list/metrics/pagination, detail tables, and responsive rules. Existing styles were not replaced. |
| `frontend/js/api.js` | Added `fetchPredictionHistory()` and `fetchPredictionHistoryDetail()`. Existing fetch functions are unchanged. |
| `frontend/js/app.js` | Added hash-based view routing (`#/graph`, `#/history`, `#/history/{id}`), history loading/invalidation, and handlers for the new views. The original three-step workflow, search, prediction orchestration, and render sequence are preserved. |
| `frontend/js/charts.js` | Made the existing chart renderer accept optional width/height/padding so the graph view can render larger. Defaults are identical to the original results chart; chart data, series, axes, labels, and tooltip content are unchanged. Unique SVG IDs avoid duplicate gradient/filter IDs when both views are present. |
| `frontend/js/icons.js` | Added `arrowLeft`, `chevronLeft`, and `chevronRight` inline icons used by the new views. |
| `frontend/js/results.js` | Added the **View Graph** button and bound it to `handlers.onViewGraph`. Prediction output markup is otherwise unchanged. |
| `README.md` | Documented the new layouts, endpoints, setup/configuration, checks, and testing commands. |

## Removed files

| File | Reason |
|---|---|
| `check.out`, `check.err` | Empty scratch files from the original folder; no application code references them. |

## Preserved without modification

- `backend/forecaster.py` — feature engineering, inference, fallback, and risk thresholds.
- `backend/models.py` — products / weekly_demand / prediction_history schema.
- `backend/database.py` — MySQL connection and session handling.
- `backend/import_history.py` — CSV-to-MySQL importer.
- `backend/test_backend.py` — original API/model tests.
- `tests/verify_equivalence.py`, `tests/verify_database.py` — original regression checks.
- `sql/*.sql` — existing database schema and verification queries.
- `model/*` — trained model, metadata, and CSV artifacts (never retrained or overwritten).
- `run_app.bat`, `run_app.ps1`, `.env.example`, `.gitignore` — unchanged.

## Database impact

No schema migration is required. Both history endpoints read the existing `prediction_history` table created by `sql/02_create_tables.sql`. The existing successful-prediction write path still appends one row per forecast and returns HTTP 503 if the write fails.
