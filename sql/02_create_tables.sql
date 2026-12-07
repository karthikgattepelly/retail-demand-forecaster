USE `retail_demand_db`;

CREATE TABLE IF NOT EXISTS `products` (
  `stock_code` VARCHAR(20) NOT NULL,
  `description` VARCHAR(255) NOT NULL,
  PRIMARY KEY (`stock_code`),
  KEY `ix_products_description` (`description`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `weekly_demand` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `stock_code` VARCHAR(20) NOT NULL,
  `week` DATE NOT NULL,
  `demand` DOUBLE NOT NULL DEFAULT 0,
  `orders` DOUBLE NOT NULL DEFAULT 0,
  `customers` DOUBLE NOT NULL DEFAULT 0,
  `price` DOUBLE NOT NULL DEFAULT 0,
  `is_holiday` TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_weekly_demand_stock_week` (`stock_code`, `week`),
  KEY `ix_weekly_demand_week_demand` (`week`, `demand`),
  CONSTRAINT `fk_weekly_demand_product`
    FOREIGN KEY (`stock_code`) REFERENCES `products` (`stock_code`)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `prediction_history` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `stock_code` VARCHAR(20) NOT NULL,
  `forecast_week` DATE NOT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `description` VARCHAR(255) DEFAULT NULL,
  `is_holiday` TINYINT(1) NOT NULL DEFAULT 0,
  `stock_on_hand` DOUBLE NOT NULL,
  `is_assumed_stock` TINYINT(1) NOT NULL DEFAULT 0,
  `predicted_demand` DOUBLE NOT NULL,
  `rolling_mean_4` DOUBLE NOT NULL,
  `raw_model_delta` DOUBLE NOT NULL,
  `demand_trend` VARCHAR(50) DEFAULT NULL,
  `risk_level` VARCHAR(10) NOT NULL,
  `weeks_of_cover` DOUBLE NOT NULL,
  `high_risk_threshold` DOUBLE NOT NULL,
  `medium_risk_threshold` DOUBLE NOT NULL,
  `model_name` VARCHAR(255) DEFAULT NULL,
  `is_trained_model` TINYINT(1) NOT NULL DEFAULT 0,
  `request_json` JSON NOT NULL,
  `response_json` JSON NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_prediction_history_stock_week` (`stock_code`, `forecast_week`),
  KEY `ix_prediction_history_created_at` (`created_at`),
  KEY `ix_prediction_history_risk_level` (`risk_level`),
  CONSTRAINT `fk_prediction_history_product`
    FOREIGN KEY (`stock_code`) REFERENCES `products` (`stock_code`)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
