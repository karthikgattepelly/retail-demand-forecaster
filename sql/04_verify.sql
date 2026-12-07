USE `retail_demand_db`;

-- Final table definitions.
SHOW CREATE TABLE `products`;
SHOW CREATE TABLE `weekly_demand`;
SHOW CREATE TABLE `prediction_history`;

-- Expected after a successful import: 2,193 products and 30,548 weekly records.
SELECT 'products' AS `table_name`, COUNT(*) AS `row_count` FROM `products`
UNION ALL
SELECT 'weekly_demand', COUNT(*) FROM `weekly_demand`
UNION ALL
SELECT 'prediction_history', COUNT(*) FROM `prediction_history`;

-- Indexes and foreign keys.
SELECT
  `TABLE_NAME`,
  `INDEX_NAME`,
  `COLUMN_NAME`,
  `SEQ_IN_INDEX`
FROM `information_schema`.`STATISTICS`
WHERE `TABLE_SCHEMA` = DATABASE()
ORDER BY `TABLE_NAME`, `INDEX_NAME`, `SEQ_IN_INDEX`;

SELECT
  `TABLE_NAME`,
  `CONSTRAINT_NAME`,
  `COLUMN_NAME`,
  `REFERENCED_TABLE_NAME`,
  `REFERENCED_COLUMN_NAME`
FROM `information_schema`.`KEY_COLUMN_USAGE`
WHERE `TABLE_SCHEMA` = DATABASE()
  AND `REFERENCED_TABLE_NAME` IS NOT NULL
ORDER BY `TABLE_NAME`, `CONSTRAINT_NAME`;

-- Most recent saved forecasts.
SELECT
  `id`,
  `stock_code`,
  `forecast_week`,
  `created_at`,
  `predicted_demand`,
  `stock_on_hand`,
  `risk_level`,
  `model_name`
FROM `prediction_history`
ORDER BY `id` DESC
LIMIT 10;
