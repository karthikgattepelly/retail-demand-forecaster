import os
import sys
import logging
from datetime import date
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
sys.path.insert(0, str(Path(__file__).parent))

from schemas import (
    ProductSummary,
    ProductHistoryResponse,
    PredictRequest,
    PredictionResponse,
    HealthResponse,
    RecentDefaults,
    ProductHistoryPoint,
    PredictionHistoryItem,
    PredictionHistoryPage,
    PredictionHistoryDetail,
)
from forecaster import Forecaster
from database import SessionLocal, init_database
from models import PredictionHistory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger("retail_api")

# Determine model directory
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "model"

forecaster_instance: Optional[Forecaster] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global forecaster_instance
    logger.info(f"Starting Retail Demand & Stockout API (Model dir: {MODEL_DIR})...")
    try:
        init_database()
        forecaster_instance = Forecaster(model_dir=MODEL_DIR)
    except Exception as exc:
        logger.error("Application startup failed (%s)", type(exc).__name__)
        raise
    yield
    logger.info("Shutting down Retail Demand & Stockout API...")

app = FastAPI(
    title="Retail Product Demand Forecasting & Stockout Risk API",
    description="Production-grade FastAPI backend utilizing an Ensemble (HGB + ET) model for demand estimation and stockout risk analysis.",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def get_health():
    """Reports service, model artifact, and MySQL data-source health."""
    if forecaster_instance is None:
        raise HTTPException(status_code=503, detail="Forecaster engine is not initialized.")

    f = forecaster_instance
    notes = []
    if f.is_trained_model:
        notes.append("Trained ensemble model (HistGradientBoosting + ExtraTrees) is active.")
    else:
        notes.append("WARNING: Trained model artifact not available or failed to load. Heuristic fallback will be used.")

    if f.history_df is not None:
        notes.append(f"Loaded {len(f.history_df)} historical records covering {f.history_df['week'].nunique()} calendar weeks.")
    else:
        notes.append("WARNING: Recent product history is missing.")

    db_status = f.database_status
    if db_status.get("active_source") == "mysql" and db_status.get("connection") == "connected":
        notes.append(
            "Active historical data source: MySQL database "
            f"'{db_status.get('database')}' (CSV files remain as untouched backups)."
        )
        notes.append(
            "artifacts_status['recent_history.csv'] is retained for backward "
            "compatibility and now confirms the MySQL history load."
        )
    else:
        notes.append("WARNING: MySQL historical data source is not connected.")

    db_ok = db_status.get("connection") == "connected"
    return HealthResponse(
        status="healthy" if (f.is_trained_model and f.history_df is not None and db_ok) else "degraded",
        service="Retail Demand Forecasting & Stockout Risk Analysis",
        model_loaded=f.is_trained_model,
        model_name=f.model_info.get("model_name", "None"),
        features_count=len(f.model_info.get("features", [])),
        products_count=len(f.products_df) if f.products_df is not None else 0,
        history_weeks_count=f.history_df["week"].nunique() if f.history_df is not None else 0,
        artifacts_status=f.artifacts_status,
        database_status=db_status,
        notes=notes
    )

@app.get("/api/products", response_model=List[ProductSummary], tags=["Products"])
def list_products(
    q: Optional[str] = Query(None, description="Search query by StockCode or Description"),
    limit: int = Query(100, ge=1, le=500, description="Max products to return")
):
    """
    Search and retrieve products with recent-history demand, pricing, and volume stats.
    """
    if forecaster_instance is None:
        raise HTTPException(status_code=503, detail="Forecaster engine is not initialized.")

    products = forecaster_instance.get_products(query=q, limit=limit)
    return products

@app.get("/api/products/{stock_code}/history", response_model=ProductHistoryResponse, tags=["Products"])
def get_product_history(stock_code: str):
    """
    Retrieves historical weekly demand data points and default forecast inputs for a specific product.
    """
    if forecaster_instance is None:
        raise HTTPException(status_code=503, detail="Forecaster engine is not initialized.")

    result = forecaster_instance.get_product_history(stock_code=stock_code)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with StockCode '{stock_code}' was not found in recent history records."
        )

    prod_info, history_pts, defaults = result
    return ProductHistoryResponse(
        stock_code=prod_info["stock_code"],
        description=prod_info["description"],
        history=[ProductHistoryPoint(**pt) for pt in history_pts],
        recent_defaults=RecentDefaults(**defaults)
    )

def _save_prediction_history(req: PredictRequest, result: Dict[str, Any]) -> None:
    """Persist a successful prediction in a single database transaction."""
    risk = result["risk_analysis"]
    record = PredictionHistory(
        stock_code=str(result["stock_code"]),
        forecast_week=date.fromisoformat(str(result["forecast_week"])),
        description=result.get("description"),
        is_holiday=bool(req.is_holiday),
        stock_on_hand=float(risk["stock_on_hand"]),
        is_assumed_stock=bool(risk["is_assumed_stock"]),
        predicted_demand=float(result["predicted_demand"]),
        rolling_mean_4=float(result["rolling_mean_4"]),
        raw_model_delta=float(result["raw_model_delta"]),
        demand_trend=result.get("demand_trend"),
        risk_level=str(risk["risk_level"]),
        weeks_of_cover=float(risk["weeks_of_cover"]),
        high_risk_threshold=float(risk["high_threshold"]),
        medium_risk_threshold=float(risk["medium_threshold"]),
        model_name=result.get("model_name"),
        is_trained_model=bool(result.get("is_trained_model", False)),
        request_json=req.model_dump(mode="json"),
        response_json=result,
    )

    try:
        with SessionLocal() as db:
            with db.begin():
                db.add(record)
    except SQLAlchemyError as exc:
        logger.error("Prediction history write failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction was generated but could not be saved to prediction history.",
        ) from exc
    except Exception as exc:
        logger.error("Prediction history write failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction was generated but could not be saved to prediction history.",
        ) from exc


@app.post("/api/predict", response_model=PredictionResponse, tags=["Forecasting"])
def predict_demand(req: PredictRequest):
    """
    Generates a retail demand forecast and stockout risk assessment using the exact 26 model features.
    """
    if forecaster_instance is None:
        raise HTTPException(status_code=503, detail="Forecaster engine is not initialized.")

    try:
        prediction_result = forecaster_instance.predict(
            stock_code=req.stock_code,
            forecast_week=req.forecast_week,
            is_holiday=req.is_holiday,
            stock_on_hand=req.stock_on_hand,
            avg_temperature=req.avg_temperature,
            total_rainfall=req.total_rainfall,
            rainy_days=req.rainy_days,
            custom_price=req.custom_price,
            custom_orders=req.custom_orders,
            custom_customers=req.custom_customers,
            high_risk_threshold=req.high_risk_threshold,
            medium_risk_threshold=req.medium_risk_threshold
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    except Exception as e:
        logger.exception("Prediction failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Prediction error: {str(e)}")

    _save_prediction_history(req, prediction_result)
    return prediction_result


def _history_item_from_row(row: PredictionHistory) -> PredictionHistoryItem:
    """Map a prediction_history ORM row to the public summary schema."""
    return PredictionHistoryItem(
        id=int(row.id),
        stock_code=str(row.stock_code),
        description=row.description,
        forecast_week=row.forecast_week.isoformat(),
        created_at=row.created_at,
        is_holiday=bool(row.is_holiday),
        stock_on_hand=float(row.stock_on_hand),
        is_assumed_stock=bool(row.is_assumed_stock),
        predicted_demand=float(row.predicted_demand),
        rolling_mean_4=float(row.rolling_mean_4),
        raw_model_delta=float(row.raw_model_delta),
        demand_trend=row.demand_trend,
        risk_level=str(row.risk_level),
        weeks_of_cover=float(row.weeks_of_cover),
        high_risk_threshold=float(row.high_risk_threshold),
        medium_risk_threshold=float(row.medium_risk_threshold),
        model_name=row.model_name,
        is_trained_model=bool(row.is_trained_model),
        request_json=row.request_json or {},
    )


@app.get("/api/history", response_model=PredictionHistoryPage, tags=["History"])
def get_prediction_history(
    page: int = Query(1, ge=1, description="1-based page number"),
    page_size: int = Query(10, ge=1, le=100, description="Records per page"),
):
    """Return saved successful predictions, newest first, from MySQL."""
    offset = (page - 1) * page_size

    try:
        with SessionLocal() as db:
            total = int(
                db.scalar(select(func.count()).select_from(PredictionHistory)) or 0
            )
            rows = db.scalars(
                select(PredictionHistory)
                .order_by(
                    PredictionHistory.created_at.desc(),
                    PredictionHistory.id.desc(),
                )
                .offset(offset)
                .limit(page_size)
            ).all()
    except SQLAlchemyError as exc:
        logger.error("Prediction history read failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction history is temporarily unavailable.",
        ) from exc
    except Exception as exc:
        logger.error("Prediction history read failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction history is temporarily unavailable.",
        ) from exc

    total_pages = (total + page_size - 1) // page_size if total else 0
    return PredictionHistoryPage(
        items=[_history_item_from_row(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get(
    "/api/history/{prediction_id}",
    response_model=PredictionHistoryDetail,
    tags=["History"],
)
def get_prediction_history_detail(prediction_id: int):
    """Return one stored prediction with its original request and response JSON."""
    try:
        with SessionLocal() as db:
            row = db.get(PredictionHistory, prediction_id)
    except SQLAlchemyError as exc:
        logger.error("Prediction history read failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction history is temporarily unavailable.",
        ) from exc
    except Exception as exc:
        logger.error("Prediction history read failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction history is temporarily unavailable.",
        ) from exc

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction history record '{prediction_id}' was not found.",
        )

    summary = _history_item_from_row(row)
    return PredictionHistoryDetail(
        **summary.model_dump(),
        response_json=row.response_json or {},
    )


# Serve the vanilla-frontend static files from the same origin as the API.
# Registered last so all /api routes, /docs and /openapi.json keep priority.
FRONTEND_DIR = BASE_DIR / "frontend"
if (FRONTEND_DIR / "index.html").is_file():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    logger.info(f"Serving frontend static files from {FRONTEND_DIR}")
else:
    logger.warning(f"Frontend index.html not found at {FRONTEND_DIR}; API-only mode.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
