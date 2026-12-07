"""Verify that the migrated FastAPI app still produces the original predictions.

Run from the project root:
    python tests/verify_equivalence.py

The expected hashes were captured from the original backend code and model
artifacts before the frontend migration. The migrated backend returns identical
JSON for each payload.
"""

import hashlib
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

BASE = {
    "stock_code": "22085",
    "forecast_week": "2011-12-05",
    "is_holiday": False,
}

CASES = {
    "api-sample-no-overrides": {
        **BASE,
        "stock_on_hand": 45.0,
        "avg_temperature": 5.2,
        "total_rainfall": 15.0,
        "rainy_days": 2.0,
    },
    "frontend-equivalent-assumed-stock": {
        **BASE,
        "stock_on_hand": None,
        "avg_temperature": 5.2,
        "total_rainfall": 16.5,
        "rainy_days": 3.0,
        "custom_price": 2.95,
        "custom_orders": 2.0,
        "custom_customers": 2.0,
    },
    "assumed-stock-no-scenario": {
        **BASE,
        "stock_on_hand": None,
    },
}

EXPECTED = {
    "api-sample-no-overrides": {
        "hash": "0a98b72ccee62fb3ce408bd0e2c2ec44be45c8a0cf049b778075d917dced7e86",
        "predicted_demand": 9.6,
        "rolling_mean_4": 5.5,
        "raw_model_delta": 4.09,
        "weeks_of_cover": 4.69,
        "risk_level": "LOW",
    },
    "frontend-equivalent-assumed-stock": {
        "hash": "cdbcfa6bafd60ce1cb5efab3d2044dee78464373e66f1ff9bc837b298a00b754",
        "predicted_demand": 9.6,
        "rolling_mean_4": 5.5,
        "raw_model_delta": 4.12,
        "weeks_of_cover": 0.84,
        "risk_level": "HIGH",
    },
    "assumed-stock-no-scenario": {
        "hash": "e28f25587299142ed86e4ca7454c90108e1f19d4c75668475d77284b087c7f10",
        "predicted_demand": 9.6,
        "rolling_mean_4": 5.5,
        "raw_model_delta": 4.12,
        "weeks_of_cover": 0.84,
        "risk_level": "HIGH",
    },
}


def response_hash(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def compare(name, actual, expected):
    digest = response_hash(actual)
    if digest != expected["hash"]:
        raise AssertionError(f"{name}: full response hash changed ({digest})")

    checks = {
        "predicted_demand": actual["predicted_demand"],
        "rolling_mean_4": actual["rolling_mean_4"],
        "raw_model_delta": actual["raw_model_delta"],
        "weeks_of_cover": actual["risk_analysis"]["weeks_of_cover"],
        "risk_level": actual["risk_analysis"]["risk_level"],
    }
    for key, want in expected.items():
        if key == "hash":
            continue
        if checks[key] != want:
            raise AssertionError(f"{name}: {key} was {checks[key]!r}, expected {want!r}")

    print(
        f"{name}: OK | demand={checks['predicted_demand']} "
        f"cover={checks['weeks_of_cover']} risk={checks['risk_level']}"
    )


def main():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200, health.text
        assert health.json()["model_loaded"] is True
        assert client.get("/").status_code == 200
        assert client.get("/js/app.js").status_code == 200
        assert client.get("/css/style.css").status_code == 200

        for name, payload in CASES.items():
            response = client.post("/api/predict", json=payload)
            assert response.status_code == 200, response.text
            compare(name, response.json(), EXPECTED[name])

    print("\nPrediction equivalence verified: no behavior drift detected.")


if __name__ == "__main__":
    main()
