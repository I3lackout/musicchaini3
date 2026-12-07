-- Rollback for 20261124_02_trade_offer_expiry.sql (IMP-023)
-- Target: MariaDB 10.5+

DROP INDEX IF EXISTS ix_trade_offer_status_expires_at ON trade_offer;
ALTER TABLE trade_offer DROP COLUMN IF EXISTS expires_at;
