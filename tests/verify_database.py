"""Verify MySQL-backed data loading and prediction-history persistence.

Run from the project root:
    python tests/verify_database.py
"""

import sys
import warnings
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import main as main_module  # noqa: E402
from database import SessionLocal, get_settings, init_database  # noqa: E402
from forecaster import Forecaster  # noqa: E402
from main import app  # noqa: E402
from models import PredictionHistory  # noqa: E402


EXPECTED_PRODUCTS = 2193
EXPECTED_WEEKLY_ROWS = 30548
PAYLOAD = {
    "stock_code": "22085",
    "forecast_week": "2011-12-05",
    "is_holiday": False,
    "stock_on_hand": 45.0,
    "avg_temperature": 5.2,
    "total_rainfall": 15.0,
    "rainy_days": 2.0,
}


def _csv_frame() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "model" / "recent_history.csv")
    df.columns = [column.strip() for column in df.columns]
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["description"] = (
        df["description"].fillna("Unknown Product").astype(str).str.strip()
    )
    df["week"] = df["week"].astype(str).str.strip()
    for column in ("demand", "orders", "customers", "price"):
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0.0)
    df["is_holiday"] = (
        pd.to_numeric(df["is_holiday"], errors="coerce").fillna(0).astype(int)
    )
    return df.sort_values(["StockCode", "week"]).reset_index(drop=True)


def _count(model) -> int:
    with SessionLocal() as session:
        return int(session.scalar(select(func.count()).select_from(model)))


def main() -> None:
    db_status = init_database()
    settings = get_settings()
    print(
        f"Database connection OK: {db_status['active_source']} "
        f"({settings.host}:{settings.port}/{settings.database})"
    )

    forecaster = Forecaster(model_dir=ROOT / "model")
    if forecaster.history_df is None:
        raise AssertionError("Forecaster history was not loaded from MySQL.")

    csv_df = _csv_frame()
    pd.testing.assert_frame_equal(forecaster.history_df, csv_df, check_dtype=False)
    if len(forecaster.history_df) != EXPECTED_WEEKLY_ROWS:
        raise AssertionError(
            f"Expected {EXPECTED_WEEKLY_ROWS} history rows, "
            f"found {len(forecaster.history_df)}."
        )
    if forecaster.history_df["StockCode"].nunique() != EXPECTED_PRODUCTS:
        raise AssertionError("Unexpected product count in MySQL history.")

    print("CSV/MySQL history is identical after normalization.")
    print(
        f"Verified {len(forecaster.history_df)} history records and "
        f"{forecaster.history_df['StockCode'].nunique()} products."
    )

    before = _count(PredictionHistory)
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200, health.text
        assert health.json()["database_status"]["active_source"] == "mysql"
        assert health.json()["database_status"]["connection"] == "connected"

        response = client.post("/api/predict", json=PAYLOAD)
        assert response.status_code == 200, response.text
        result = response.json()

    after = _count(PredictionHistory)
    if after != before + 1:
        raise AssertionError(
            f"Expected one new prediction-history row, found {after - before}."
        )

    try:
        with SessionLocal() as session:
            row = session.scalar(
                select(PredictionHistory).order_by(PredictionHistory.id.desc())
            )
            if row is None:
                raise AssertionError("Prediction-history row was not saved.")
            assert row.stock_code == result["stock_code"]
            assert row.forecast_week.isoformat() == result["forecast_week"]
            assert abs(row.predicted_demand - result["predicted_demand"]) < 1e-9
            assert abs(row.stock_on_hand - 45.0) < 1e-9
            assert row.risk_level == result["risk_analysis"]["risk_level"]
            assert row.request_json["stock_code"] == "22085"
            assert row.response_json["stock_code"] == "22085"
    except SQLAlchemyError as exc:
        raise AssertionError(
            f"Failed to verify prediction history ({type(exc).__name__})."
        ) from exc

    print("Prediction history saved correctly with request/response JSON.")

    # Verify the strict failure path: a failed write must roll back and return 503.
    before_failure = _count(PredictionHistory)
    original_session_factory = main_module.SessionLocal

    def failing_session_factory():
        raise SQLAlchemyError("simulated prediction-history write failure")

    try:
        main_module.SessionLocal = failing_session_factory
        with TestClient(app) as client:
            failed = client.post("/api/predict", json=PAYLOAD)
            assert failed.status_code == 503, failed.text
            assert "could not be saved" in failed.json()["detail"]
    finally:
        main_module.SessionLocal = original_session_factory

    after_failure = _count(PredictionHistory)
    if after_failure != before_failure:
        raise AssertionError("Failed prediction-history write was not rolled back.")

    print("Failed history write rolled back and returned HTTP 503.")
    print("Database verification completed successfully.")


if __name__ == "__main__":
    main()
