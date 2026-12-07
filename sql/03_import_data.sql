-- Optional SQL-only import template for model/recent_history.csv.
-- The recommended cross-platform importer is:
--   python backend/import_history.py
--
-- Before running this script:
--   1. Replace the LOCAL INFILE path below with the absolute path to recent_history.csv.
--   2. Enable local infile support in the MySQL client (for example, start mysql --local-infile=1).
--   3. Confirm secure_file_priv permits the file location.
--   4. Run 01_create_database.sql and 02_create_tables.sql first.
--
-- INSERT IGNORE is used so re-running this script does not overwrite existing rows.

USE `retail_demand_db`;

DROP TEMPORARY TABLE IF EXISTS `history_import_stage`;

CREATE TEMPORARY TABLE `history_import_stage` (
  `StockCode` VARCHAR(20) NOT NULL,
  `description` VARCHAR(255) NOT NULL,
  `week` DATE NOT NULL,
  `demand` DOUBLE NOT NULL,
  `orders` DOUBLE NOT NULL,
  `customers` DOUBLE NOT NULL,
  `price` DOUBLE NOT NULL,
  `is_holiday` TINYINT(1) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

LOAD DATA LOCAL INFILE 'C:/path/to/recent_history.csv'
  INTO TABLE `history_import_stage`
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n'
  IGNORE 1 LINES
  (`StockCode`, `description`, @week, `demand`, `orders`, `customers`, `price`, @is_holiday)
  SET
    `StockCode` = TRIM(`StockCode`),
    `description` = TRIM(`description`),
    `week` = STR_TO_DATE(REPLACE(@week, '\r', ''), '%Y-%m-%d'),
    `is_holiday` = CAST(REPLACE(@is_holiday, '\r', '') AS UNSIGNED);

INSERT IGNORE INTO `products` (`stock_code`, `description`)
SELECT s.`StockCode`, s.`description`
FROM `history_import_stage` s
JOIN (
  SELECT `StockCode`, MAX(`week`) AS `max_week`
  FROM `history_import_stage`
  GROUP BY `StockCode`
) latest
  ON latest.`StockCode` = s.`StockCode`
 AND latest.`max_week` = s.`week`
GROUP BY s.`StockCode`, s.`description`;

INSERT IGNORE INTO `weekly_demand`
  (`stock_code`, `week`, `demand`, `orders`, `customers`, `price`, `is_holiday`)
SELECT `StockCode`, `week`, `demand`, `orders`, `customers`, `price`, `is_holiday`
FROM `history_import_stage`;

DROP TEMPORARY TABLE IF EXISTS `history_import_stage`;
