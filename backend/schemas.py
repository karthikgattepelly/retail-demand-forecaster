from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ProductSummary(BaseModel):
    stock_code: str
    description: str
    last_week: str
    latest_demand: float
    avg_demand_4w: float
    latest_price: float
    latest_orders: float
    latest_customers: float
    total_weeks_history: int

class ProductHistoryPoint(BaseModel):
    week: str
    demand: float
    orders: float
    customers: float
    price: float
    is_holiday: int

class RecentDefaults(BaseModel):
    stock_code: str
    description: str
    next_week_date: str
    default_price: float
    default_orders: float
    default_customers: float
    suggested_stock: float
    is_holiday_default: bool
    default_temperature: float
    default_rainfall: float
    default_rainy_days: float

class ProductHistoryResponse(BaseModel):
    stock_code: str
    description: str
    history: List[ProductHistoryPoint]
    recent_defaults: RecentDefaults

class PredictRequest(BaseModel):
    stock_code: str = Field(..., description="StockCode of the product to forecast")
    forecast_week: Optional[str] = Field(None, description="Forecast date in YYYY-MM-DD format (must be Monday)")
    is_holiday: bool = Field(False, description="Whether the forecast week is a calendar holiday")
    stock_on_hand: Optional[float] = Field(None, ge=0, description="Current stock on hand in units. If omitted, an assumed estimate is used.")
    avg_temperature: Optional[float] = Field(None, description="Forecast average temperature in Celsius (optional scenario input)")
    total_rainfall: Optional[float] = Field(None, ge=0, description="Forecast total rainfall in mm (optional scenario input)")
    rainy_days: Optional[float] = Field(None, ge=0, le=7, description="Forecast rainy days count (0 to 7) (optional scenario input)")
    custom_price: Optional[float] = Field(None, ge=0, description="Optional override for previous-week unit price")
    custom_orders: Optional[float] = Field(None, ge=0, description="Optional override for previous-week order count")
    custom_customers: Optional[float] = Field(None, ge=0, description="Optional override for previous-week unique customers")
    high_risk_threshold: float = Field(1.0, gt=0, description="Threshold for HIGH risk (weeks of cover < this value)")
    medium_risk_threshold: float = Field(1.25, gt=0, description="Threshold for MEDIUM risk (weeks of cover < this value)")

class RiskAnalysis(BaseModel):
    risk_level: str  # "LOW", "MEDIUM", "HIGH"
    weeks_of_cover: float
    stock_on_hand: float
    is_assumed_stock: bool
    risk_summary: str
    explanation: str
    high_threshold: float
    medium_threshold: float

class PredictionResponse(BaseModel):
    stock_code: str
    description: str
    forecast_week: str
    predicted_demand: float
    rolling_mean_4: float
    raw_model_delta: float
    explanation: str
    demand_trend: str
    risk_analysis: RiskAnalysis
    key_inputs_used: Dict[str, Any]
    assumptions: List[str]
    is_trained_model: bool
    model_name: str
    history_points: List[ProductHistoryPoint]
    forecast_point: Dict[str, Any]

class HealthResponse(BaseModel):
    status: str
    service: str
    model_loaded: bool
    model_name: Optional[str]
    features_count: int
    products_count: int
    history_weeks_count: int
    artifacts_status: Dict[str, bool]
    database_status: Dict[str, Any] = Field(default_factory=dict)
    notes: List[str]

class PredictionHistoryItem(BaseModel):
    """One stored successful prediction, as shown in the history list."""

    id: int
    stock_code: str
    description: Optional[str] = None
    forecast_week: str
    created_at: datetime
    is_holiday: bool
    stock_on_hand: float
    is_assumed_stock: bool
    predicted_demand: float
    rolling_mean_4: float
    raw_model_delta: float
    demand_trend: Optional[str] = None
    risk_level: str
    weeks_of_cover: float
    high_risk_threshold: float
    medium_risk_threshold: float
    model_name: Optional[str] = None
    is_trained_model: bool
    request_json: Dict[str, Any] = Field(default_factory=dict)

class PredictionHistoryPage(BaseModel):
    items: List[PredictionHistoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int

class PredictionHistoryDetail(PredictionHistoryItem):
    """Full stored request and response for one prediction-history record."""

    response_json: Dict[str, Any]
