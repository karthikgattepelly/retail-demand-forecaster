"""Verify the MySQL-backed prediction-history API.

Run from the project root:

    python tests/verify_history_api.py

The test only reads and appends audit rows through the public API. It never
edits or deletes existing history, and it checks that failed predictions do
not create history rows.
"""

import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import main as main_module  # noqa: E402
from database import SessionLocal, init_database  # noqa: E402
from main import app  # noqa: E402
from models import PredictionHistory  # noqa: E402

PAYLOAD = {
    "stock_code": "22085",
    "forecast_week": "2011-12-05",
    "is_holiday": False,
    "stock_on_hand": 45.0,
    "avg_temperature": 5.2,
    "total_rainfall": 15.0,
    "rainy_days": 2.0,
}


def _count() -> int:
    with SessionLocal() as session:
        return int(session.scalar(select(func.count()).select_from(PredictionHistory)) or 0)


def _newest_id() -> int:
    with SessionLocal() as session:
        value = session.scalar(select(func.max(PredictionHistory.id)))
    return int(value or 0)


def main() -> None:
    init_database()
    before = _count()

    with TestClient(app) as client:
        # Health remains the same fast, model-backed endpoint.
        health = client.get("/api/health")
        assert health.status_code == 200, health.text
        assert health.json()["database_status"]["active_source"] == "mysql"

        # A successful prediction is persisted and becomes the newest record.
        predicted = client.post("/api/predict", json=PAYLOAD)
        assert predicted.status_code == 200, predicted.text
        result = predicted.json()
        created_id = _newest_id()

        assert _count() == before + 1, "Successful prediction was not saved once."

        page = client.get("/api/history", params={"page": 1, "page_size": 5})
        assert page.status_code == 200, page.text
        page_data = page.json()
        assert page_data["page"] == 1
        assert page_data["page_size"] == 5
        assert page_data["total"] == before + 1
        assert page_data["total_pages"] >= 1
        assert 1 <= len(page_data["items"]) <= 5

        newest = page_data["items"][0]
        assert newest["id"] == created_id
        assert newest["stock_code"] == result["stock_code"]
        assert newest["forecast_week"] == result["forecast_week"]
        assert abs(newest["predicted_demand"] - result["predicted_demand"]) < 1e-9
        assert abs(newest["stock_on_hand"] - 45.0) < 1e-9
        assert newest["risk_level"] == result["risk_analysis"]["risk_level"]
        assert newest["request_json"]["stock_code"] == "22085"
        assert isinstance(newest["request_json"], dict)
        assert isinstance(datetime.fromisoformat(newest["created_at"]), datetime)

        # The newest-first ordering is stable across the full first page.
        ids = [item["id"] for item in page_data["items"]]
        assert ids == sorted(ids, reverse=True), "History is not newest first."

        # Pagination reports a consistent total and never exceeds page_size.
        small = client.get("/api/history", params={"page": 1, "page_size": 2})
        assert small.status_code == 200, small.text
        small_data = small.json()
        expected_pages = (small_data["total"] + 1) // 2
        assert small_data["total_pages"] == expected_pages
        assert len(small_data["items"]) == min(2, small_data["total"])

        beyond = client.get(
            "/api/history",
            params={"page": small_data["total_pages"] + 1, "page_size": 2},
        )
        assert beyond.status_code == 200, beyond.text
        beyond_data = beyond.json()
        assert beyond_data["items"] == []
        assert beyond_data["total"] == small_data["total"]

        # Detail returns the exact stored request and response JSON.
        detail = client.get(f"/api/history/{created_id}")
        assert detail.status_code == 200, detail.text
        detail_data = detail.json()
        assert detail_data["id"] == created_id
        assert detail_data["request_json"] == PAYLOAD | {
            "custom_price": None,
            "custom_orders": None,
            "custom_customers": None,
            "high_risk_threshold": 1.0,
            "medium_risk_threshold": 1.25,
        }
        assert detail_data["response_json"]["stock_code"] == "22085"
        assert abs(
            detail_data["response_json"]["predicted_demand"] - result["predicted_demand"]
        ) < 1e-9

        # Missing records produce a clean 404; invalid query values are 422.
        missing = client.get("/api/history/999999999")
        assert missing.status_code == 404, missing.text
        assert "not found" in missing.json()["detail"].lower()

        for params in ({"page": 0}, {"page_size": 0}, {"page_size": 101}):
            invalid = client.get("/api/history", params=params)
            assert invalid.status_code == 422, (params, invalid.text)

        # A rejected prediction (unknown product) must not add a history row.
        rejected = client.post("/api/predict", json={"stock_code": "NONEXISTENT99999"})
        assert rejected.status_code == 404, rejected.text
        assert _count() == before + 1, "Failed prediction created a history row."

        # A genuine history-write failure returns 503 and rolls back.
        original_session_factory = main_module.SessionLocal

        def failing_session_factory():
            raise SQLAlchemyError("simulated prediction-history write failure")

        try:
            main_module.SessionLocal = failing_session_factory
            failed = client.post("/api/predict", json=PAYLOAD)
            assert failed.status_code == 503, failed.text
            assert "could not be saved" in failed.json()["detail"]
        finally:
            main_module.SessionLocal = original_session_factory

        assert _count() == before + 1, "Failed history write was not rolled back."

    created_at = datetime.now(timezone.utc)
    print(f"History API verified at {created_at.isoformat()}.")
    print(f"Successful prediction #{created_id} saved exactly once and read back.")
    print("Newest-first ordering, pagination, detail payloads, 404, and 422 verified.")
    print("Rejected and failed predictions created no history rows.")
    print("Prediction-history API verification completed successfully.")


if __name__ == "__main__":
    main()
