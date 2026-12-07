import os
import json
import logging
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from sqlalchemy import text

from database import SessionLocal, get_settings

logger = logging.getLogger("forecaster")

class Forecaster:
    def __init__(self, model_dir: Path):
        self.model_dir = model_dir
        self.model = None
        self.model_info: Dict[str, Any] = {}
        self.history_df: Optional[pd.DataFrame] = None
        self.products_df: Optional[pd.DataFrame] = None
        self.shop_totals: Optional[pd.Series] = None
        self.is_trained_model = False
        self.artifacts_status = {
            "demand_model.joblib": False,
            "model_info.json": False,
            "recent_history.csv": False,
        }
        self.database_status = {
            "active_source": "mysql",
            "connection": "not_connected",
            "database": None,
            "host": None,
            "port": None,
        }
        self.load_artifacts()

    def load_artifacts(self):
        """Loads the trained model, model info, and historical product dataset."""
        logger.info(f"Looking for artifacts in {self.model_dir}...")

        info_path = self.model_dir / "model_info.json"
        if info_path.exists():
            try:
                with open(info_path, "r", encoding="utf-8") as f:
                    self.model_info = json.load(f)
                self.artifacts_status["model_info.json"] = True
                logger.info(f"Loaded model_info.json successfully ({len(self.model_info.get('features', []))} features)")
            except Exception as e:
                logger.error(f"Failed to load model_info.json: {e}")

        model_path = self.model_dir / "demand_model.joblib"
        if model_path.exists():
            try:
                self.model = joblib.load(model_path)
                self.artifacts_status["demand_model.joblib"] = True
                self.is_trained_model = True
                logger.info(f"Loaded trained demand model: {type(self.model).__name__}")
            except Exception as e:
                logger.error(f"Failed to load demand_model.joblib: {e}")
                self.is_trained_model = False

        # 3. Historical product data from MySQL (strict source, no CSV fallback)
        self._load_history_from_database()

    def _load_history_from_database(self):
        """Load weekly history from MySQL into the same frame shape as before."""
        settings = get_settings()
        query = text(
            """
            SELECT
                w.stock_code AS StockCode,
                p.description AS description,
                w.week AS week,
                w.demand AS demand,
                w.orders AS orders,
                w.customers AS customers,
                w.price AS price,
                w.is_holiday AS is_holiday
            FROM weekly_demand w
            INNER JOIN products p ON p.stock_code = w.stock_code
            ORDER BY w.stock_code, w.week
            """
        )

        try:
            with SessionLocal() as session:
                df = pd.read_sql(query, session.connection())
        except Exception as exc:
            logger.error("Failed to load history from MySQL (%s)", type(exc).__name__)
            raise RuntimeError(
                "Strict MySQL mode: historical data could not be loaded from MySQL."
            ) from exc

        if df.empty:
            raise RuntimeError("Strict MySQL mode: weekly_demand table is empty.")

        df.columns = [c.strip() for c in df.columns]
        df["StockCode"] = df["StockCode"].astype(str).str.strip()
        df["description"] = df["description"].fillna("Unknown Product").astype(str).str.strip()
        df["week"] = pd.to_datetime(df["week"]).dt.strftime("%Y-%m-%d")
        df["demand"] = pd.to_numeric(df["demand"], errors="coerce").fillna(0.0)
        df["orders"] = pd.to_numeric(df["orders"], errors="coerce").fillna(0.0)
        df["customers"] = pd.to_numeric(df["customers"], errors="coerce").fillna(0.0)
        df["price"] = pd.to_numeric(df["price"], errors="coerce").fillna(0.0)
        df["is_holiday"] = pd.to_numeric(df["is_holiday"], errors="coerce").fillna(0).astype(int)

        df = df.sort_values(["StockCode", "week"]).reset_index(drop=True)
        self.history_df = df

        self.artifacts_status["recent_history.csv"] = True

        self.shop_totals = df.groupby("week")["demand"].sum().sort_index()
        self._build_product_summary()

        self.database_status = {
            "active_source": "mysql",
            "connection": "connected",
            "database": settings.database,
            "host": settings.host,
            "port": settings.port,
            "history_rows": int(len(df)),
            "products": int(df["StockCode"].nunique()),
            "weeks": int(df["week"].nunique()),
        }
        logger.info(
            f"Loaded history from MySQL: {len(df)} rows, "
            f"{df['StockCode'].nunique()} unique products, {df['week'].nunique()} weeks"
        )

    def _build_product_summary(self):
        """Precomputes summary metrics for every product to enable instant catalog search."""
        if self.history_df is None or self.history_df.empty:
            self.products_df = pd.DataFrame()
            return

        summaries = []
        for code, group in self.history_df.groupby("StockCode"):
            grp_sorted = group.sort_values("week")
            desc = grp_sorted["description"].iloc[-1]
            last_week = grp_sorted["week"].iloc[-1]
            demands = grp_sorted["demand"].tolist()
            latest_demand = demands[-1]
            avg_4w = float(np.mean(demands[-4:])) if len(demands) >= 1 else 0.0
            latest_price = float(grp_sorted["price"].iloc[-1])
            latest_orders = float(grp_sorted["orders"].iloc[-1])
            latest_customers = float(grp_sorted["customers"].iloc[-1])
            total_weeks = len(grp_sorted)

            summaries.append({
                "stock_code": code,
                "description": desc,
                "last_week": last_week,
                "latest_demand": round(latest_demand, 1),
                "avg_demand_4w": round(avg_4w, 1),
                "latest_price": round(latest_price, 2),
                "latest_orders": round(latest_orders, 1),
                "latest_customers": round(latest_customers, 1),
                "total_weeks_history": total_weeks
            })

        self.products_df = pd.DataFrame(summaries)
        self.products_df = self.products_df.sort_values("avg_demand_4w", ascending=False).reset_index(drop=True)

    def get_products(self, query: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Returns products matching search query (StockCode or Description)."""
        if self.products_df is None or self.products_df.empty:
            return []

        df = self.products_df
        if query and query.strip():
            q = query.strip().lower()
            mask = df["stock_code"].str.lower().str.contains(q, na=False) | df["description"].str.lower().str.contains(q, na=False)
            df = df[mask]

        return df.head(limit).to_dict(orient="records")

    def get_product_history(self, stock_code: str) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]], Dict[str, Any]]]:
        """Returns historical data points and default values for the given product."""
        if self.history_df is None:
            return None

        p_df = self.history_df[self.history_df["StockCode"] == str(stock_code)].sort_values("week")
        if p_df.empty:
            return None

        desc = p_df["description"].iloc[-1]
        history = []
        for _, row in p_df.iterrows():
            history.append({
                "week": str(row["week"]),
                "demand": float(row["demand"]),
                "orders": float(row["orders"]),
                "customers": float(row["customers"]),
                "price": float(row["price"]),
                "is_holiday": int(row["is_holiday"])
            })

        # Calculate reasonable next-week defaults
        last_week_dt = pd.to_datetime(p_df["week"].iloc[-1])
        next_week_str = (last_week_dt + pd.Timedelta(weeks=1)).strftime("%Y-%m-%d")

        demands = p_df["demand"].tolist()
        roll_8 = float(np.mean(demands[-8:])) if len(demands) >= 2 else (demands[-1] if demands else 10.0)
        suggested_stock = round(max(5.0, 1.5 * roll_8), 1)

        month = (last_week_dt + pd.Timedelta(weeks=1)).month
        temp_def, rain_def, rdays_def = self._get_seasonal_weather_defaults(month)

        recent_defaults = {
            "stock_code": str(stock_code),
            "description": desc,
            "next_week_date": next_week_str,
            "default_price": round(float(p_df["price"].iloc[-1]), 2),
            "default_orders": round(float(p_df["orders"].iloc[-1]), 1),
            "default_customers": round(float(p_df["customers"].iloc[-1]), 1),
            "suggested_stock": suggested_stock,
            "is_holiday_default": False,
            "default_temperature": temp_def,
            "default_rainfall": rain_def,
            "default_rainy_days": rdays_def
        }

        product_info = {"stock_code": str(stock_code), "description": desc}
        return product_info, history, recent_defaults

    def _get_seasonal_weather_defaults(self, month: int) -> Tuple[float, float, float]:
        """Returns standard UK seasonal weather averages (temp C, rainfall mm, rainy days count)."""
        if month in [12, 1, 2]:    # Winter
            return 5.2, 16.5, 3.0
        elif month in [3, 4, 5]:   # Spring
            return 10.8, 12.0, 2.0
        elif month in [6, 7, 8]:   # Summer
            return 18.2, 11.0, 2.0
        else:                      # Autumn (9, 10, 11)
            return 11.5, 17.0, 3.0

    def predict(
        self,
        stock_code: str,
        forecast_week: Optional[str] = None,
        is_holiday: bool = False,
        stock_on_hand: Optional[float] = None,
        avg_temperature: Optional[float] = None,
        total_rainfall: Optional[float] = None,
        rainy_days: Optional[float] = None,
        custom_price: Optional[float] = None,
        custom_orders: Optional[float] = None,
        custom_customers: Optional[float] = None,
        high_risk_threshold: float = 1.0,
        medium_risk_threshold: float = 1.25,
    ) -> Dict[str, Any]:
        """
        Builds the exact 26 model features without future data leakage,
        executes the model prediction, and performs stockout risk analysis.
        """
        if self.history_df is None:
            raise ValueError("No historical product data loaded.")

        p_df = self.history_df[self.history_df["StockCode"] == str(stock_code)].sort_values("week")
        if p_df.empty:
            raise ValueError(f"Product StockCode '{stock_code}' not found in catalog.")

        description = p_df["description"].iloc[-1]
        last_history_week = p_df["week"].iloc[-1]

        # Determine target forecast week date
        if forecast_week:
            target_dt = pd.to_datetime(forecast_week)
            target_week_str = target_dt.strftime("%Y-%m-%d")
        else:
            target_dt = pd.to_datetime(last_history_week) + pd.Timedelta(weeks=1)
            target_week_str = target_dt.strftime("%Y-%m-%d")

        usable_history = p_df[p_df["week"] < target_week_str].sort_values("week")
        assumptions = []

        if usable_history.empty:
            usable_history = p_df.head(1)
            assumptions.append("Selected week is at or before product inception; used earliest recorded week as basis.")

        demands = usable_history["demand"].tolist()
        num_weeks = len(demands)

        lag_1 = float(demands[-1]) if num_weeks >= 1 else 0.0
        lag_2 = float(demands[-2]) if num_weeks >= 2 else lag_1
        lag_3 = float(demands[-3]) if num_weeks >= 3 else lag_2
        lag_4 = float(demands[-4]) if num_weeks >= 4 else lag_3
        lag_8 = float(demands[-8]) if num_weeks >= 8 else (demands[0] if demands else 0.0)

        if num_weeks >= 4:
            rolling_mean_4 = float(np.mean(demands[-4:]))
            rolling_std_4 = float(np.std(demands[-4:], ddof=1))
            rolling_max_4 = float(np.max(demands[-4:]))
        elif num_weeks >= 2:
            rolling_mean_4 = float(np.mean(demands))
            rolling_std_4 = float(np.std(demands, ddof=1))
            rolling_max_4 = float(np.max(demands))
            assumptions.append(f"Sparse history ({num_weeks} weeks): rolling 4-week mean calculated from available weeks.")
        else:
            rolling_mean_4 = lag_1
            rolling_std_4 = 0.0
            rolling_max_4 = lag_1
            assumptions.append("Single week of history available: used last week demand as rolling mean.")

        if num_weeks >= 8:
            rolling_mean_8 = float(np.mean(demands[-8:]))
            zero_weeks_last_8 = float(sum(1 for x in demands[-8:] if x == 0))
        else:
            rolling_mean_8 = rolling_mean_4
            zero_weeks_last_8 = float(sum(1 for x in demands if x == 0))

        if num_weeks >= 12:
            rolling_mean_12 = float(np.mean(demands[-12:]))
        else:
            rolling_mean_12 = rolling_mean_8

        trend = float(rolling_mean_4 / (rolling_mean_12 + 1.0))
        weeks_on_sale = int(num_weeks)

        last_row = usable_history.iloc[-1]
        previous_orders = float(custom_orders if custom_orders is not None else last_row["orders"])
        previous_customers = float(custom_customers if custom_customers is not None else last_row["customers"])
        previous_price = float(custom_price if custom_price is not None else last_row["price"])
        holiday_last_week = int(last_row["is_holiday"])

        if custom_orders is not None or custom_customers is not None or custom_price is not None:
            assumptions.append("User supplied custom operational overrides (orders/customers/price).")

        month = int(target_dt.month)
        weekofyear = int(target_dt.isocalendar().week)
        is_holiday_flag = 1 if is_holiday else 0

        if self.shop_totals is not None and not self.shop_totals.empty:
            usable_shop = self.shop_totals[self.shop_totals.index < target_week_str]
            if len(usable_shop) >= 2:
                shop_last_week = float(usable_shop.iloc[-1])
                shop_avg_last_4 = float(usable_shop.iloc[-4:].mean()) if len(usable_shop) >= 4 else shop_last_week
                shop_prev_2 = float(usable_shop.iloc[-2])
                shop_change = float(shop_last_week / shop_prev_2) if shop_prev_2 > 0 else 1.0
            else:
                shop_last_week = float(usable_shop.iloc[-1]) if len(usable_shop) == 1 else 100000.0
                shop_avg_last_4 = shop_last_week
                shop_change = 1.0
                assumptions.append("Shop-wide historical demand baseline applied.")
        else:
            shop_last_week = 120000.0
            shop_avg_last_4 = 120000.0
            shop_change = 1.0
            assumptions.append("Default shop-wide activity metrics used.")

        temp_def, rain_def, rdays_def = self._get_seasonal_weather_defaults(month)
        weather_source = "seasonal UK baseline"
        if avg_temperature is not None or total_rainfall is not None or rainy_days is not None:
            avg_temperature_prev = float(avg_temperature if avg_temperature is not None else temp_def)
            total_rainfall_prev = float(total_rainfall if total_rainfall is not None else rain_def)
            rainy_days_prev = float(rainy_days if rainy_days is not None else rdays_def)
            weather_source = "user forecast input"
            assumptions.append(f"Weather inputs ({avg_temperature_prev}°C, {total_rainfall_prev}mm rain, {rainy_days_prev} rainy days) provided by user scenario.")
        else:
            avg_temperature_prev = temp_def
            total_rainfall_prev = rain_def
            rainy_days_prev = rdays_def
            assumptions.append(f"Model used standard {weather_source} for previous-week weather ({avg_temperature_prev}°C, {total_rainfall_prev}mm rain, {rainy_days_prev:.0f} rainy days).")

        feature_dict = {
            "lag_1": lag_1,
            "lag_2": lag_2,
            "lag_4": lag_4,
            "rolling_mean_4": rolling_mean_4,
            "rolling_mean_8": rolling_mean_8,
            "previous_orders": previous_orders,
            "previous_customers": previous_customers,
            "previous_price": previous_price,
            "month": month,
            "weekofyear": weekofyear,
            "is_holiday": is_holiday_flag,
            "lag_3": lag_3,
            "lag_8": lag_8,
            "rolling_mean_12": rolling_mean_12,
            "rolling_std_4": rolling_std_4,
            "rolling_max_4": rolling_max_4,
            "zero_weeks_last_8": zero_weeks_last_8,
            "trend": trend,
            "weeks_on_sale": weeks_on_sale,
            "holiday_last_week": holiday_last_week,
            "shop_last_week": shop_last_week,
            "shop_avg_last_4": shop_avg_last_4,
            "shop_change": shop_change,
            "avg_temperature_prev": avg_temperature_prev,
            "total_rainfall_prev": total_rainfall_prev,
            "rainy_days_prev": rainy_days_prev
        }

        features_order = self.model_info.get("features", list(feature_dict.keys()))
        X_df = pd.DataFrame([feature_dict])[features_order]

        if self.is_trained_model and self.model is not None:
            try:
                raw_model_delta = float(self.model.predict(X_df)[0])
                predicted_demand = max(0.0, float(raw_model_delta + rolling_mean_4))
                model_name = self.model_info.get("model_name", "Ensemble (HGB + ET)")
            except Exception as e:
                logger.error(f"Error executing model prediction: {e}")
                raw_model_delta = 0.0
                predicted_demand = max(0.0, rolling_mean_4)
                model_name = "Baseline Fallback (4-Week Moving Average)"
                assumptions.append(f"Trained model execution error: {e}. Reverted to 4-week moving average.")
        else:
            raw_model_delta = 0.0
            predicted_demand = max(0.0, rolling_mean_4)
            model_name = "Baseline Fallback (4-Week Moving Average)"
            assumptions.append("Trained model artifact not active; using transparent 4-week moving average baseline.")

        predicted_demand = round(predicted_demand, 1)

        if rolling_mean_4 > 0:
            pct_diff = (predicted_demand - rolling_mean_4) / rolling_mean_4
        else:
            pct_diff = 0.0

        if pct_diff > 0.15:
            demand_trend = "increasing"
            trend_text = f"increasing (+{pct_diff*100:.1f}% over the 4-week average)"
        elif pct_diff < -0.15:
            demand_trend = "decreasing"
            trend_text = f"contracting ({pct_diff*100:.1f}% below the 4-week average)"
        elif rolling_std_4 > (rolling_mean_4 * 0.6 + 1.0):
            demand_trend = "volatile"
            trend_text = "showing high weekly volatility"
        else:
            demand_trend = "stable"
            trend_text = "holding steady near recent averages"

        holiday_text = " This week is marked as a holiday, which is factored into the seasonal model." if is_holiday else ""
        explanation = (
            f"Forecasted demand for {description} in week {target_week_str} is {predicted_demand} units. "
            f"Compared to the 4-week moving average of {rolling_mean_4:.1f} units, demand is {trend_text}. "
            f"Previous week recorded {lag_1:.0f} units sold across {previous_orders:.0f} orders at £{previous_price:.2f}.{holiday_text}"
        )

        if stock_on_hand is not None:
            actual_stock = float(stock_on_hand)
            is_assumed_stock = False
        else:
            actual_stock = round(max(5.0, 1.5 * (rolling_mean_8 if rolling_mean_8 > 0 else rolling_mean_4)), 1)
            is_assumed_stock = True
            assumptions.append("Actual stock on hand was not provided; risk analysis uses an assumed stock estimate of 1.5× recent 8-week average demand.")

        effective_demand = max(1.0, predicted_demand)
        weeks_of_cover = round(actual_stock / effective_demand, 2)

        if weeks_of_cover < high_risk_threshold:
            risk_level = "HIGH"
            risk_summary = f"Critical Stockout Risk ({weeks_of_cover:.2f} weeks of cover)"
            risk_explanation = (
                f"Available inventory of {actual_stock:.0f} units covers only {weeks_of_cover:.1f} weeks of predicted demand ({predicted_demand} units). "
                f"Below the safe threshold of {high_risk_threshold:.1f} weeks. Immediate stock replenishment is required before {target_week_str}."
            )
        elif weeks_of_cover < medium_risk_threshold:
            risk_level = "MEDIUM"
            risk_summary = f"Moderate Risk Buffer ({weeks_of_cover:.2f} weeks of cover)"
            risk_explanation = (
                f"Inventory of {actual_stock:.0f} units provides {weeks_of_cover:.1f} weeks of cover. "
                f"This buffer is tight (below {medium_risk_threshold:.2f} weeks) and vulnerable to unexpected demand spikes or supplier transit delays."
            )
        else:
            risk_level = "LOW"
            risk_summary = f"Adequate Inventory Buffer ({weeks_of_cover:.2f} weeks of cover)"
            risk_explanation = (
                f"Inventory of {actual_stock:.0f} units comfortably covers {weeks_of_cover:.1f} weeks of predicted demand. "
                f"Stock levels exceed the safety threshold of {medium_risk_threshold:.2f} weeks."
            )

        history_points = []
        for _, row in usable_history.iterrows():
            history_points.append({
                "week": str(row["week"]),
                "demand": float(row["demand"]),
                "orders": float(row["orders"]),
                "customers": float(row["customers"]),
                "price": float(row["price"]),
                "is_holiday": int(row["is_holiday"])
            })

        forecast_point = {
            "week": target_week_str,
            "predicted_demand": predicted_demand,
            "stock_on_hand": actual_stock,
            "weeks_of_cover": weeks_of_cover,
            "is_holiday": is_holiday_flag,
            "risk_level": risk_level
        }

        return {
            "stock_code": str(stock_code),
            "description": description,
            "forecast_week": target_week_str,
            "predicted_demand": predicted_demand,
            "rolling_mean_4": round(rolling_mean_4, 1),
            "raw_model_delta": round(raw_model_delta, 2),
            "explanation": explanation,
            "demand_trend": demand_trend,
            "risk_analysis": {
                "risk_level": risk_level,
                "weeks_of_cover": weeks_of_cover,
                "stock_on_hand": actual_stock,
                "is_assumed_stock": is_assumed_stock,
                "risk_summary": risk_summary,
                "explanation": risk_explanation,
                "high_threshold": high_risk_threshold,
                "medium_threshold": medium_risk_threshold,
            },
            "key_inputs_used": {
                "lag_1": lag_1,
                "lag_2": lag_2,
                "lag_4": lag_4,
                "rolling_mean_4": round(rolling_mean_4, 1),
                "rolling_mean_8": round(rolling_mean_8, 1),
                "previous_orders": previous_orders,
                "previous_customers": previous_customers,
                "previous_price": previous_price,
                "is_holiday": is_holiday_flag,
                "month": month,
                "weekofyear": weekofyear,
                "shop_last_week": round(shop_last_week, 0),
                "shop_change": round(shop_change, 3),
                "avg_temperature_prev": round(avg_temperature_prev, 1),
                "total_rainfall_prev": round(total_rainfall_prev, 1),
                "rainy_days_prev": round(rainy_days_prev, 1),
            },
            "assumptions": assumptions,
            "is_trained_model": self.is_trained_model,
            "model_name": model_name,
            "history_points": history_points,
            "forecast_point": forecast_point,
        }
