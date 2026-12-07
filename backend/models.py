"""SQLAlchemy ORM models for the retail demand database."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
    func,
)

from database import Base


class Product(Base):
    """Normalized product catalog.

    Derived summaries are intentionally not stored here; they are computed from
    weekly_demand by the existing Python summary functions.
    """

    __tablename__ = "products"

    stock_code = Column(String(20), primary_key=True)
    description = Column(String(255), nullable=False)


class WeeklyDemand(Base):
    """Historical weekly demand observations imported from recent_history.csv."""

    __tablename__ = "weekly_demand"
    __table_args__ = (
        UniqueConstraint("stock_code", "week", name="uq_weekly_demand_stock_week"),
        Index("ix_weekly_demand_week_demand", "week", "demand"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    stock_code = Column(
        String(20),
        ForeignKey("products.stock_code", name="fk_weekly_demand_product"),
        nullable=False,
    )
    week = Column(Date, nullable=False)
    demand = Column(Double, nullable=False, default=0.0)
    orders = Column(Double, nullable=False, default=0.0)
    customers = Column(Double, nullable=False, default=0.0)
    price = Column(Double, nullable=False, default=0.0)
    is_holiday = Column(Boolean, nullable=False, default=False)


class PredictionHistory(Base):
    """Audit record for every successful forecast request."""

    __tablename__ = "prediction_history"
    __table_args__ = (
        Index("ix_prediction_history_stock_week", "stock_code", "forecast_week"),
        Index("ix_prediction_history_created_at", "created_at"),
        Index("ix_prediction_history_risk_level", "risk_level"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    stock_code = Column(
        String(20),
        ForeignKey("products.stock_code", name="fk_prediction_history_product"),
        nullable=False,
    )
    forecast_week = Column(Date, nullable=False)
    created_at = Column(
        DateTime(6), nullable=False, server_default=func.current_timestamp(6)
    )
    description = Column(String(255), nullable=True)
    is_holiday = Column(Boolean, nullable=False, default=False)
    stock_on_hand = Column(Double, nullable=False)
    is_assumed_stock = Column(Boolean, nullable=False, default=False)
    predicted_demand = Column(Double, nullable=False)
    rolling_mean_4 = Column(Double, nullable=False)
    raw_model_delta = Column(Double, nullable=False)
    demand_trend = Column(String(50), nullable=True)
    risk_level = Column(String(10), nullable=False)
    weeks_of_cover = Column(Double, nullable=False)
    high_risk_threshold = Column(Double, nullable=False)
    medium_risk_threshold = Column(Double, nullable=False)
    model_name = Column(String(255), nullable=True)
    is_trained_model = Column(Boolean, nullable=False, default=False)
    request_json = Column(JSON, nullable=False)
    response_json = Column(JSON, nullable=False)
