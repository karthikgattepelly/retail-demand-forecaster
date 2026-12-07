# Retail Product Demand Forecaster & Stockout Risk Analyzer

A full-stack retail analytics application that estimates next-week product demand with a trained Python ensemble model and evaluates stockout risk from inventory coverage.

The original React + TypeScript + Vite frontend has been replaced with **HTML5, CSS3, and vanilla JavaScript**. The **FastAPI** backend and the original Python machine-learning pipeline are preserved.

The application includes two additional layouts on top of the original three-stage workflow:

- **Graph View** (`#/graph`): a dedicated full-width version of the demand-trajectory chart built from the prediction already in memory. Opening it does not rerun the model.
- **Prediction History** (`#/history`): a MySQL-backed, paginated list of successful predictions with per-record details and stored request/response JSON.

---

## 1. Architecture & Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript ES modules (no frameworks, no build step) |
| Backend | Python, FastAPI, Pydantic v2, Uvicorn |
| Machine learning | Python, pandas, NumPy, scikit-learn, joblib |
| Data storage | MySQL 8.0 database `retail_demand_db` via SQLAlchemy + PyMySQL; original CSV files retained untouched as backups/import source |
| Serving | FastAPI serves both `/api/*` and the static frontend from the same origin on port 8000 |

```text
Browser  ──  Fetch('/api/...')  ──▶  FastAPI (port 8000)
   ▲                                      │
   └──  HTML/CSS/JS from '/'  ────────────┘

FastAPI  ──▶  Forecaster  ──▶  model artifacts + MySQL products/weekly_demand
                        └──▶  MySQL prediction_history (on every successful forecast)
```

---

## 2. Folder Structure

```text
project/
├── frontend/
│   ├── index.html              # Single-page HTML shell
│   ├── css/
│   │   └── style.css           # Dark analytics design system
│   └── js/
│       ├── app.js              # State, workflow, view routing, rendering orchestration
│       ├── api.js              # Fetch API client (predictions + history)
│       ├── products.js         # Search, dropdown, quick picks, product hero
│       ├── forecast.js         # Forecast form, accordions, payload builder
│       ├── results.js          # Prediction summary and risk card
│       ├── graph.js            # Dedicated graph layout for the current prediction
│       ├── history.js          # Dedicated prediction-history list/detail layout
│       ├── charts.js           # SVG demand trajectory chart
│       └── icons.js            # Inline SVG icons (no icon dependency)
├── backend/
│   ├── main.py                 # FastAPI routes + static frontend mount
│   ├── forecaster.py           # Feature engineering, inference, risk logic
│   ├── database.py             # SQLAlchemy engine/session and env configuration
│   ├── models.py               # products / weekly_demand / prediction_history ORM
│   ├── import_history.py       # Transactional CSV-to-MySQL importer
│   ├── schemas.py              # Pydantic request/response models
│   ├── test_backend.py         # API and model integration tests
│   └── requirements.txt
├── model/
│   ├── demand_model.joblib     # Trained VotingRegressor (HGB + ExtraTrees)
│   ├── model_info.json         # Feature order, prediction rule, metrics
│   ├── recent_history.csv      # 30,548 weekly product records
│   ├── recent_history.xls      # Byte-identical legacy-named copy
│   ├── stockout_risk_test.xls  # Historical risk evaluation
│   └── test_results.xls        # Model comparison benchmark
├── part3_model_training_evaluation (2).ipynb
├── sql/
│   ├── 01_create_database.sql  # Creates retail_demand_db
│   ├── 02_create_tables.sql    # Three normalized tables, keys, indexes
│   ├── 03_import_data.sql      # Optional LOAD DATA import template
│   └── 04_verify.sql           # Schema/count verification queries
├── tests/
│   ├── verify_equivalence.py   # Prediction equivalence checks
│   ├── verify_database.py      # MySQL source + prediction-history checks
│   └── verify_history_api.py   # History list/detail/pagination/failure checks
├── run_app.bat
├── run_app.ps1
├── requirements.txt
├── .env.example
├── .gitignore
├── CHANGES.md
├── TESTING_REPORT.md
└── README.md
```

The suggested `backend/routes`, `backend/services`, `backend/models`, `backend/schemas`, and `ml/` folders were not created as empty scaffolding: the working backend modules and root-level `model/` artifacts are kept exactly where the original application expects them.

---

## 3. Installation

### Prerequisites

- Python 3.10+ (verified on Python 3.14)
- pip
- MySQL 8.0 server running locally (observed port: `3307`) with an account that can create `retail_demand_db`

> On this machine the default `python` resolves to Python 3.15, which crashes on `import pandas`. Use `py -3.14` for every command in this README. On a normal installation, plain `python` is fine.

Node.js, npm, TypeScript, Vite, React, and charting libraries are **not required**.

### Setup

1. Install Python dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill in your local MySQL credentials. `.env` is ignored by Git. Never commit or paste real credentials.

   ```text
   DB_HOST=127.0.0.1
   DB_PORT=3307
   DB_USER=<your-user>
   DB_PASSWORD=<your-password>
   DB_NAME=retail_demand_db
   DB_CHARSET=utf8mb4
   DB_ECHO=false
   ```

3. Verify the connection and inspect the target database before importing:

   ```bash
   python backend/import_history.py --check-only
   ```

   This prints only host, port, database existence, table names, and row counts. It makes no changes.

4. Create the database/tables and import `model/recent_history.csv` (read-only):

   ```bash
   python backend/import_history.py
   ```

   The importer refuses to run if `products` or `weekly_demand` already contain rows. Re-running with `--force` remains idempotent (`INSERT IGNORE`) and never overwrites existing values.

requirements.txt contains:

```text
fastapi>=0.110.0
uvicorn>=0.28.0
pydantic>=2.0.0
pandas>=2.0.0
numpy>=1.24.0
scikit-learn>=1.3.0
joblib>=1.3.0
SQLAlchemy>=2.0.0
PyMySQL>=1.1.0
python-dotenv>=1.0.0
httpx2>=2.0.0     # TestClient only; not imported by the running application
```

The trained model was serialized with scikit-learn 1.9.0. Loading it under 1.9.1 emits an `InconsistentVersionWarning`; predictions were verified to be equivalent under the installed environment. The model is never retrained by the application.

---

## 4. Running the Application

### One-click launcher (Windows)

Double-click `run_app.bat`, or run:

```powershell
.\run_app.ps1
```

The launcher uses the default `python` command. If that interpreter is the broken Python 3.15 on this machine, use the manual command below with `py -3.14` instead.

### Manual start

From the project root:

```bash
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Then open:

- Frontend UI: <http://localhost:8000>
- Health check: <http://localhost:8000/api/health>
- Swagger docs: <http://localhost:8000/docs>

`backend/main.py` mounts `frontend/` at `/` after registering the API routes, so browser requests for `/css/style.css`, `/js/app.js`, and `/` are served by FastAPI while `/api/*` continues to hit the API.

---

## 5. REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service status, model-loaded flag, artifact status, product/week counts. |
| `GET` | `/api/products?q={query}&limit={n}` | Search catalog by StockCode or description; limit 1–500, default 100. |
| `GET` | `/api/products/{stock_code}/history` | Weekly history plus next-week defaults and suggested stock. |
| `POST` | `/api/predict` | Demand forecast, trend narrative, assumptions, and stockout-risk analysis. |
| `GET` | `/api/history?page={n}&page_size={n}` | Saved successful predictions from MySQL, newest first. |
| `GET` | `/api/history/{prediction_id}` | One saved prediction with its original request and response JSON. |

### Example prediction request

```json
{
  "stock_code": "22085",
  "forecast_week": "2011-12-05",
  "is_holiday": false,
  "stock_on_hand": 45.0,
  "avg_temperature": 5.2,
  "total_rainfall": 15.0,
  "rainy_days": 2.0,
  "high_risk_threshold": 1.0,
  "medium_risk_threshold": 1.25
}
```

### Verified response excerpt for that request

```json
{
  "stock_code": "22085",
  "forecast_week": "2011-12-05",
  "predicted_demand": 9.6,
  "rolling_mean_4": 5.5,
  "raw_model_delta": 4.09,
  "demand_trend": "increasing",
  "risk_analysis": {
    "risk_level": "LOW",
    "weeks_of_cover": 4.69,
    "stock_on_hand": 45.0,
    "is_assumed_stock": false
  },
  "model_name": "Ensemble (HGB + ET)"
}
```

The earlier README sample (`9.5`, `4.03`, `4.74`) was stale; the values above come from the current model artifact and are used for equivalence verification.

### Prediction-history requests

```text
GET /api/history?page=1&page_size=10
```

```json
{
  "items": [
    {
      "id": 42,
      "stock_code": "22085",
      "description": "PAPER CHAIN KIT SKULLS",
      "forecast_week": "2011-12-05",
      "created_at": "2026-12-03T19:25:11.123456",
      "predicted_demand": 9.6,
      "risk_level": "LOW",
      "weeks_of_cover": 4.69,
      "request_json": { "stock_code": "22085", "stock_on_hand": 45.0 },
      "model_name": "Ensemble (HGB + ET)"
    }
  ],
  "total": 13,
  "page": 1,
  "page_size": 10,
  "total_pages": 2
}
```

- `page` is 1-based; `page_size` accepts 1–100 and defaults to 10.
- Both endpoints return HTTP 503 with a generic message if MySQL is unavailable.
- `GET /api/history/{id}` returns HTTP 404 for an unknown record.
- Only successful predictions are stored. A rejected request or a failed history write never adds a row.

---

## 6. Frontend → Backend Communication

`frontend/js/api.js` uses the browser Fetch API with same-origin relative paths:

- `GET /api/health`
- `GET /api/products?q=...&limit=100`
- `GET /api/products/<encoded stock code>/history`
- `POST /api/predict` with `Content-Type: application/json`
- `GET /api/history?page=...&page_size=...`
- `GET /api/history/<prediction id>`

All DOM updates are performed with plain JavaScript (`innerHTML`, query selectors, and event listeners). Loading states, validation, error banners, accordions, and the SVG chart are implemented without any frontend framework.

### New layouts (hash-routed, no page reload)

The original three-stage workspace is still the default `#/` view. Two additional layouts reuse the same design system and data:

| Route | Layout | Data source |
|---|---|---|
| `#/graph` | Full-width demand-trajectory graph for the prediction currently in memory | The existing `/api/predict` response |
| `#/history` | Paginated list of saved predictions, newest first | `GET /api/history` |
| `#/history/{id}` | Full stored request/response detail for one record | `GET /api/history/{id}` |

- The results page has a **View Graph** button. Opening or leaving the graph does **not** call `/api/predict` again; it re-renders the prediction already held in `state.prediction`. **Back to Results** restores the results page and its previous scroll position.
- A **Prediction History** link in the header opens the history list. It has explicit loading, error (with retry), empty, and paginated states. **View Details** opens the stored configuration, outputs, assumptions, calculated inputs, and raw JSON.
- A newly successful prediction invalidates the cached history list, so the next visit shows the new row. Failed predictions do not appear.
- Browser back/forward and direct URLs such as `http://localhost:8000/#/history/42` work without extra server routes because only the URL fragment changes. The FastAPI static mount serves the single `index.html` for `/`, and assets are requested by path.

### Preserved UI behavior

- Server-side catalog search on every input change, limited to 100 results.
- Top-5 quick-pick chips on the landing screen.
- Three-step workflow: Select Product → Forecast Inputs → Results & Risk Analysis.
- Forecast form prefills `next_week_date`, seasonal weather, price, orders, and customers from history. Because those fields are populated by default, normal submissions include them as scenario inputs, exactly as in the original React app.
- Stock on hand starts blank; leaving it blank produces an explicitly flagged assumption-based risk estimate.
- Results include trend badge, projected demand, explanation, assumptions, all 16 displayed model inputs, risk tag, coverage meter, thresholds, and the 12-week actual + forecast SVG chart with hover tooltip.

---

## 7. Machine Learning Pipeline

The ML feature-engineering, preprocessing, inference, and risk logic are unchanged from the original project; only the historical data source is now MySQL.

- `backend/forecaster.py` loads `model_info.json` and `demand_model.joblib` from `model/`, but loads historical records strictly from MySQL `weekly_demand` joined to `products`.
- The CSV files remain untouched as backups/import source only; there is no CSV fallback at startup.
- `products` stores only `stock_code` and `description`. All catalog summaries (`avg_demand_4w`, `latest_demand`, `total_weeks_history`, etc.) are still computed from historical records by the existing Python summary function.
- History is normalized to the same DataFrame shape and sorted by `StockCode` and `week`; shop-wide weekly demand totals are precomputed exactly as before.
- For a prediction, only rows with `week < forecast_week` are used, preventing future-data leakage.
- The exact 26 features listed in `model_info.json` are constructed in order: lag values, rolling means/std/max, zero-sales count, trend, weeks on sale, holiday flags, shop-wide activity, and previous-week weather.
- Prediction rule:
  ```text
  predicted_demand = max(0, model.predict(X) + rolling_mean_4)
  ```
- Fallback: if the trained model cannot be used, the application transparently uses `rolling_mean_4` and reports the fallback in `model_name` and `assumptions`.
- Stockout risk:
  ```text
  weeks_of_cover = stock_on_hand / max(1, predicted_demand)
  HIGH   if cover < high_risk_threshold   (default 1.0)
  MEDIUM if cover < medium_risk_threshold (default 1.25)
  LOW    otherwise
  ```

Training/evaluation details and artifact export are documented in `part3_model_training_evaluation (2).ipynb`.

---

## 8. Testing

### Backend integration tests

```bash
cd backend
python test_backend.py
```

Covers health, product listing/search, history, predictions with actual and assumed stock, and 404 handling.

### Prediction equivalence checks

From the project root:

```bash
python tests/verify_equivalence.py
```

This sends identical payloads to the running FastAPI app through `TestClient` and verifies predicted demand, raw model delta, rolling mean, risk values/classifications, and a normalized full-response hash against baselines captured from the original implementation.

### Database verification

From the project root:

```bash
python tests/verify_database.py
```

This verifies the MySQL connection, confirms 30,548 history rows and 2,193 products, compares the CSV and MySQL DataFrames after normalization, and confirms that a successful prediction writes exactly one `prediction_history` row with request/response JSON. It also simulates a write failure and verifies the transaction rolls back with HTTP 503.

### Prediction-history API verification

From the project root:

```bash
python tests/verify_history_api.py
```

This checks the new endpoints end to end: successful save, newest-first ordering, pagination totals and bounds, full request/response detail, 404 for missing records, 422 for invalid paging values, and the guarantee that rejected or failed predictions add no history rows.

### Manual UI checklist

1. Health badge shows `Live (2,193 Products)`.
2. Searching `SKULLS` returns matching products.
3. Selecting `22085 - PAPER CHAIN KIT SKULLS` shows history defaults.
4. Forecast week defaults to `2011-12-05`.
5. Leaving stock blank produces an `Assumption-Based Estimate` risk badge.
6. Entering stock `45` changes risk to `LOW` with about `4.69` weeks of cover.
7. Weather and operational accordions open/close and retain values.
8. Prediction renders the chart, trend badge, assumptions, feature table, and risk meter.
9. `Modify Forecast Inputs` returns to Step 2; `Select Another Product` resets to Step 1.
10. `View Graph` opens `#/graph` with the same prediction. The network tab shows no second `POST /api/predict`; `Back to Results` restores the results and scroll position.
11. Header `Prediction History` opens `#/history` with real MySQL rows, newest first.
12. `View Details` opens `#/history/{id}` and shows the submitted inputs, stored outputs, assumptions, calculated model inputs, and raw request/response JSON.
13. `Back to History`, browser back/forward, and refresh on a detail URL all work.
14. Pagination (Previous/Next) and Refresh work; invalid/empty/error states are explicit and retryable.
15. Layout remains usable at narrow/mobile widths.

---

## 9. Migration Notes

- No dataset, model artifact, feature, threshold, rounding rule, or existing endpoint behavior was changed. The original CSV files remain untouched as backups.
- API routes, schemas, CORS settings, the three-stage forecasting workflow, and all forecasting logic remain intact. The backend requires MySQL at startup and persists every successful forecast to `prediction_history`.
- The frontend additions are isolated to new modules (`graph.js`, `history.js`), two new layout containers in `index.html`, a `View Graph` button in `results.js`, history fetch functions in `api.js`, and hash routing in `app.js`. The existing render functions, form behavior, chart data, and prediction calls are preserved.
- The backend additions are two read-only endpoints (`GET /api/history`, `GET /api/history/{prediction_id}`) and Pydantic response models. The existing `_save_prediction_history` write path, transaction handling, and HTTP 503 failure behavior are unchanged.
- The app uses hash routing (`#/graph`, `#/history`, `#/history/{id}`), so no server-side catch-all route or frontend build step is required.
- `artifacts_status["recent_history.csv"]` is retained for backward-compatible tests but now signals a successful MySQL history load. `/api/health` also exposes `database_status` with the active source set to `mysql`.
- MySQL runs as a separate service; FastAPI remains the only application server. Credentials are read only from `.env`/environment variables and are never logged or committed.
