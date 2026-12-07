import sys
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))

from main import app

client = TestClient(app)

def test_health_endpoint():
    with TestClient(app) as c:
        response = c.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["model_loaded"] is True
        assert data["features_count"] == 26
        assert data["products_count"] > 1000
        assert data["artifacts_status"]["demand_model.joblib"] is True
        assert data["artifacts_status"]["model_info.json"] is True
        assert data["artifacts_status"]["recent_history.csv"] is True

def test_list_products():
    with TestClient(app) as c:
        response = c.get("/api/products?limit=10")
        assert response.status_code == 200
        products = response.json()
        assert len(products) == 10
        first = products[0]
        assert "stock_code" in first
        assert "description" in first
        assert "avg_demand_4w" in first
        assert "latest_price" in first

def test_search_products():
    with TestClient(app) as c:
        # Search for SKULLS
        response = c.get("/api/products?q=SKULLS")
        assert response.status_code == 200
        products = response.json()
        assert len(products) > 0
        assert any("SKULLS" in p["description"].upper() for p in products)

def test_product_history():
    with TestClient(app) as c:
        response = c.get("/api/products/22085/history")
        assert response.status_code == 200
        data = response.json()
        assert data["stock_code"] == "22085"
        assert len(data["history"]) > 0
        assert "recent_defaults" in data
        assert data["recent_defaults"]["suggested_stock"] > 0

def test_prediction_with_actual_stock():
    with TestClient(app) as c:
        payload = {
            "stock_code": "22085",
            "forecast_week": "2011-12-05",
            "is_holiday": False,
            "stock_on_hand": 50.0,
            "avg_temperature": 5.0,
            "total_rainfall": 12.0,
            "rainy_days": 2.0
        }
        response = c.post("/api/predict", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["stock_code"] == "22085"
        assert data["predicted_demand"] >= 0
        assert data["is_trained_model"] is True
        assert data["risk_analysis"]["is_assumed_stock"] is False
        assert data["risk_analysis"]["stock_on_hand"] == 50.0
        assert data["risk_analysis"]["risk_level"] in ["LOW", "MEDIUM", "HIGH"]
        assert len(data["history_points"]) > 0
        assert "key_inputs_used" in data
        assert len(data["key_inputs_used"]) >= 15

def test_prediction_with_assumed_stock():
    with TestClient(app) as c:
        payload = {
            "stock_code": "22085",
            "forecast_week": "2011-12-05",
            "is_holiday": False,
            "stock_on_hand": None  # Omitted
        }
        response = c.post("/api/predict", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["risk_analysis"]["is_assumed_stock"] is True
        assert any("assumed" in a.lower() for a in data["assumptions"])

def test_product_not_found():
    with TestClient(app) as c:
        response = c.get("/api/products/NONEXISTENT99999/history")
        assert response.status_code == 404

def test_predict_not_found():
    with TestClient(app) as c:
        response = c.post("/api/predict", json={"stock_code": "NONEXISTENT99999"})
        assert response.status_code == 404

if __name__ == "__main__":
    print("Running backend tests directly...")
    test_health_endpoint()
    print("Health OK!")
    test_list_products()
    print("Products OK!")
    test_search_products()
    print("Search OK!")
    test_product_history()
    print("History OK!")
    test_prediction_with_actual_stock()
    print("Predict with actual stock OK!")
    test_prediction_with_assumed_stock()
    print("Predict with assumed stock OK!")
    test_product_not_found()
    print("Product 404 OK!")
    test_predict_not_found()
    print("Predict 404 OK!")
    print("\nAll tests passed successfully!")
