-- Rollback & Reconciliation for 20261118_01_phase1_security_and_eventchain.sql (MariaDB/MySQL)
-- Run ONLY after taking a logical mysqldump/mariadb-dump of the affected tables.
-- Reconciliation before rollback:
--   1. Verify no unresolved account_fusion_audits or active i3_guardian_sanctions require archival.
--   2. Export reward_idempotency_keys and event_badge_audit_journal for audit continuity.

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS i3_guardian_audit_log;
DROP TABLE IF EXISTS i3_guardian_appeals;
DROP TABLE IF EXISTS i3_guardian_sanctions;
DROP TABLE IF EXISTS trading_event_participations;
DROP TABLE IF EXISTS event_badge_audit_journal;
DROP TABLE IF EXISTS event_badge_awards;
DROP TABLE IF EXISTS account_fusion_audits;
DROP TABLE IF EXISTS reward_idempotency_keys;

SET FOREIGN_KEY_CHECKS = 1;
