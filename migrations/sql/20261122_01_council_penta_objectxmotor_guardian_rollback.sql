-- Rollback script for 20261122_01_council_penta_objectxmotor_guardian.sql
-- DO NOT run without explicit authorization. Preserves musicchain_level_idea, governance_proposal, governance_vote.

DROP TABLE IF EXISTS council_voting_eligibility_snapshots;
DROP TABLE IF EXISTS council_progress_snapshots;
DROP TABLE IF EXISTS community_maturity_snapshots;
DROP TABLE IF EXISTS penta_evaluations;
DROP TABLE IF EXISTS penta_fields;
DROP TABLE IF EXISTS penta_dimensions;
DROP TABLE IF EXISTS thermodynamic_snapshots;
DROP TABLE IF EXISTS thermodynamic_objects;
DROP TABLE IF EXISTS guardian_decision_audits;
DROP TABLE IF EXISTS council_idea_analyses;
DROP TABLE IF EXISTS council_idea_relationships;
DROP TABLE IF EXISTS council_idea_versions;
DROP TABLE IF EXISTS council_idea_metadata;
