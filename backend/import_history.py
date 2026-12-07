"""Create the retail demand database and import historical CSV data.

Run from the project root:
    python backend/import_history.py

Credentials are read from .env/environment variables. This script never prints
or stores credential values. By default it refuses to import into a database
that already contains product or weekly-demand rows.
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Iterator, List

import pandas as pd
from sqlalchemy import insert, text

sys.path.insert(0, str(Path(__file__).parent))

from database import Base, SessionLocal, get_engine, get_settings, get_admin_engine  # noqa: E402
from models import Product, WeeklyDemand  # noqa: E402

logger = logging.getLogger("import_history")

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT_DIR / "sql"
CSV_PATH = ROOT_DIR / "model" / "recent_history.csv"
EXPECTED_PRODUCTS = 2193
EXPECTED_WEEKLY_ROWS = 30548


def _sql_statements(sql: str) -> List[str]:
    statements = []
    for block in sql.split(";"):
        lines = [
            line
            for line in block.strip().splitlines()
            if line.strip() and not line.strip().startswith("--")
        ]
        statement = "\n".join(lines).strip()
        if statement:
            statements.append(statement)
    return statements


def _execute_sql_file(connection, path: Path) -> None:
    statements = _sql_statements(path.read_text(encoding="utf-8"))
    for statement in statements:
        connection.execute(text(statement))


def _create_database_if_missing() -> None:
    settings = get_settings()
    admin_engine = get_admin_engine()
    with admin_engine.connect() as connection:
        exists = connection.execute(
            text(
                "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA "
                "WHERE SCHEMA_NAME = :db_name"
            ),
            {"db_name": settings.database},
        ).first()
        if exists is None:
            connection.execute(
                text(
                    f"CREATE DATABASE `{settings.database}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            logger.info("Created database %s", settings.database)
        else:
            logger.info("Database %s already exists", settings.database)


def _create_tables_if_missing() -> None:
    engine = get_engine()
    with engine.begin() as connection:
        _execute_sql_file(connection, SQL_DIR / "02_create_tables.sql")
    logger.info("Verified application tables")


def _validate_schema() -> None:
    engine = get_engine()
    with engine.connect() as connection:
        for table_name, table in Base.metadata.tables.items():
            actual = {
                row[0]
                for row in connection.execute(
                    text(f"SHOW COLUMNS FROM `{table_name}`")
                )
            }
            expected = {column.name for column in table.columns}
            missing = sorted(expected - actual)
            if missing:
                raise RuntimeError(
                    f"Table '{table_name}' is missing expected column(s): "
                    + ", ".join(missing)
                )


def _inspect_counts() -> dict:
    engine = get_engine()
    with engine.connect() as connection:
        return {
            table_name: int(
                connection.execute(
                    text(f"SELECT COUNT(*) FROM `{table_name}`")
                ).scalar_one()
            )
            for table_name in ("products", "weekly_demand", "prediction_history")
        }


def _check_only() -> None:
    """Verify connectivity and inspect the target without modifying anything."""
    settings = get_settings()
    admin_engine = get_admin_engine()
    with admin_engine.connect() as connection:
        exists = connection.execute(
            text(
                "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA "
                "WHERE SCHEMA_NAME = :db_name"
            ),
            {"db_name": settings.database},
        ).first() is not None

    print(f"MySQL server connection OK ({settings.host}:{settings.port}).")
    print(f"Target database exists: {exists}")
    if not exists:
        print("No tables to inspect; the importer will create the database and tables.")
        return

    engine = get_engine()
    with engine.connect() as connection:
        tables = {row[0] for row in connection.execute(text("SHOW TABLES"))}
    print("Existing tables: " + (", ".join(sorted(tables)) if tables else "(none)"))
    for table_name in ("products", "weekly_demand", "prediction_history"):
        if table_name in tables:
            engine = get_engine()
            with engine.connect() as connection:
                count = int(
                    connection.execute(
                        text(f"SELECT COUNT(*) FROM `{table_name}`")
                    ).scalar_one()
                )
            print(f"{table_name}: {count} row(s)")


def _load_csv() -> pd.DataFrame:
    if not CSV_PATH.is_file():
        raise RuntimeError(f"Historical CSV not found: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)
    df.columns = [column.strip() for column in df.columns]
    required = {
        "StockCode",
        "description",
        "week",
        "demand",
        "orders",
        "customers",
        "price",
        "is_holiday",
    }
    missing = sorted(required - set(df.columns))
    if missing:
        raise RuntimeError(
            "Historical CSV is missing column(s): " + ", ".join(missing)
        )

    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["description"] = (
        df["description"].fillna("Unknown Product").astype(str).str.strip()
    )
    df["week"] = pd.to_datetime(
        df["week"].astype(str).str.strip(), format="%Y-%m-%d"
    )
    for column in ("demand", "orders", "customers", "price"):
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0.0).astype(float)
    df["is_holiday"] = (
        pd.to_numeric(df["is_holiday"], errors="coerce").fillna(0).astype(int)
    )
    return df.sort_values(["StockCode", "week"]).reset_index(drop=True)


def _chunks(rows: List[dict], size: int = 1000) -> Iterator[List[dict]]:
    for start in range(0, len(rows), size):
        yield rows[start : start + size]


def _import_rows(df: pd.DataFrame) -> None:
    latest = df.groupby("StockCode", sort=False).tail(1)
    product_rows = [
        {"stock_code": str(row.StockCode), "description": str(row.description)}
        for row in latest.itertuples(index=False)
    ]

    weekly_rows = [
        {
            "stock_code": str(row.StockCode),
            "week": row.week.date() if hasattr(row.week, "date") else row.week,
            "demand": float(row.demand),
            "orders": float(row.orders),
            "customers": float(row.customers),
            "price": float(row.price),
            "is_holiday": int(row.is_holiday),
        }
        for row in df.itertuples(index=False)
    ]

    with SessionLocal() as session:
        with session.begin():
            for chunk in _chunks(product_rows):
                session.execute(
                    insert(Product).prefix_with("IGNORE"),
                    chunk,
                )
            for chunk in _chunks(weekly_rows):
                session.execute(
                    insert(WeeklyDemand).prefix_with("IGNORE"),
                    chunk,
                )

            product_count = int(
                session.execute(text("SELECT COUNT(*) FROM products")).scalar_one()
            )
            weekly_count = int(
                session.execute(
                    text("SELECT COUNT(*) FROM weekly_demand")
                ).scalar_one()
            )
            if product_count != EXPECTED_PRODUCTS:
                raise RuntimeError(
                    f"Expected {EXPECTED_PRODUCTS} products, found {product_count}."
                )
            if weekly_count != EXPECTED_WEEKLY_ROWS:
                raise RuntimeError(
                    f"Expected {EXPECTED_WEEKLY_ROWS} weekly records, found {weekly_count}."
                )

    logger.info("Imported %s products", len(product_rows))
    logger.info("Imported %s weekly demand records", len(weekly_rows))


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Verify the connection and inspect the target database without changing it.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "Allow running when product/weekly tables already contain rows. "
            "Existing rows are still never overwritten."
        ),
    )
    args = parser.parse_args()

    settings = get_settings()
    if args.check_only:
        _check_only()
        return

    logger.info("Starting historical import for database %s", settings.database)

    _create_database_if_missing()
    _create_tables_if_missing()
    _validate_schema()

    before = _inspect_counts()
    logger.info(
        "Existing rows: products=%s weekly_demand=%s prediction_history=%s",
        before["products"],
        before["weekly_demand"],
        before["prediction_history"],
    )
    if not args.force and (before["products"] > 0 or before["weekly_demand"] > 0):
        raise RuntimeError(
            "Target database already contains product or weekly-demand rows; "
            "import aborted to avoid overwriting existing data. "
            "Use --force only if you intentionally want an idempotent re-import."
        )

    df = _load_csv()
    if len(df) != EXPECTED_WEEKLY_ROWS:
        raise RuntimeError(
            f"CSV row count changed: expected {EXPECTED_WEEKLY_ROWS}, found {len(df)}."
        )

    _import_rows(df)

    after = _inspect_counts()
    logger.info(
        "Final rows: products=%s weekly_demand=%s prediction_history=%s",
        after["products"],
        after["weekly_demand"],
        after["prediction_history"],
    )
    logger.info("Historical import completed successfully.")


if __name__ == "__main__":
    main()
