-- Additive column & index for TradeOffer EXPIRED lifecycle (IMP-023)
-- Status: PREPARED LOCAL MIGRATION — DO NOT RUN ON PRODUCTION WITHOUT EXPLICIT APPROVAL
-- Target: MariaDB 10.5+

ALTER TABLE trade_offer
    ADD COLUMN IF NOT EXISTS expires_at DATETIME NULL;

CREATE INDEX IF NOT EXISTS ix_trade_offer_status_expires_at
    ON trade_offer (status, expires_at);
