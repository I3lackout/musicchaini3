"""Persistent store for ITC Birth Certificates and economic history."""

from __future__ import annotations

from datetime import date, datetime

from extensions import db
from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column


class EthereumSettlementEpoch(db.Model):
    """31-day Berlin-calendar settlement window anchored to Ethereum."""

    __tablename__ = "ethereum_settlement_epoch"
    __table_args__ = (
        Index("idx_settlement_epoch_index", "epoch_index"),
        Index("idx_settlement_epoch_root", "settlement_root_hash"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    epoch_index: Mapped[int] = mapped_column(db.Integer, nullable=False, unique=True)
    epoch_start: Mapped[date] = mapped_column(db.Date, nullable=False)
    epoch_end: Mapped[date] = mapped_column(db.Date, nullable=False)
    certificate_ids: Mapped[list] = mapped_column(db.JSON, nullable=False, default=list)
    certificate_count: Mapped[int] = mapped_column(db.Integer, nullable=False, default=0)
    settlement_root_hash: Mapped[str | None] = mapped_column(db.String(66), nullable=True)
    manifest_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    lifecycle_state: Mapped[str] = mapped_column(db.String(32), nullable=False, default="created")
    anchor_status: Mapped[str] = mapped_column(db.String(24), nullable=False, default="pending")
    ethereum_tx_hash: Mapped[str | None] = mapped_column(db.String(66), nullable=True)
    ethereum_block_number: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    anchor_error: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)
    anchored_at: Mapped[datetime | None] = mapped_column(db.DateTime, nullable=True)

    def to_summary(self) -> dict:
        from musicchain.economics.settlement_lifecycle import display_label, normalize_lifecycle_state

        manifest = self.manifest_json or {}
        state = normalize_lifecycle_state(self.lifecycle_state, self.anchor_status)
        end_inclusive = self.epoch_end
        if end_inclusive:
            from datetime import timedelta
            end_inclusive = self.epoch_end - timedelta(days=1)
        return {
            "id": self.id,
            "epoch_index": self.epoch_index,
            "epoch_start": self.epoch_start.isoformat() if self.epoch_start else None,
            "epoch_end": self.epoch_end.isoformat() if self.epoch_end else None,
            "epoch_end_inclusive": end_inclusive.isoformat() if end_inclusive else None,
            "duration_days": manifest.get("epoch_days") or 31,
            "certificate_count": self.certificate_count,
            "merkle_leaves": len(manifest.get("snapshot_hashes") or []),
            "settlement_root_hash": self.settlement_root_hash,
            "lifecycle_state": state,
            "lifecycle_label": display_label(state),
            "anchor_status": state,
            "ethereum_tx_hash": self.ethereum_tx_hash,
            "ethereum_block_number": self.ethereum_block_number,
            "anchored_at": self.anchored_at.isoformat() if self.anchored_at else None,
            "totals": manifest.get("totals") or {},
            "lineage": manifest.get("lineage") or {},
        }

    def to_detail(self) -> dict:
        payload = self.to_summary()
        payload["manifest"] = self.manifest_json or {}
        payload["certificate_ids"] = self.certificate_ids or []
        payload["anchor_error"] = self.anchor_error
        return payload


class ITCBirthCertificate(db.Model):
    """Immutable birth record for each ITC Main Block."""

    __tablename__ = "itc_birth_certificate"
    __table_args__ = (
        Index("idx_itc_birth_main_index", "main_index"),
        Index("idx_itc_birth_snapshot", "snapshot_hash"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(db.BigInteger, primary_key=True, autoincrement=True)
    main_block_id: Mapped[int] = mapped_column(db.BigInteger, nullable=False, unique=True)
    main_index: Mapped[int] = mapped_column(db.Integer, nullable=False)
    certificate_number: Mapped[int] = mapped_column(db.Integer, nullable=False)
    certificate_serial: Mapped[str | None] = mapped_column(db.String(32), nullable=True, unique=True)
    manifest_json: Mapped[dict] = mapped_column(db.JSON, nullable=False, default=dict)
    snapshot_hash: Mapped[str | None] = mapped_column(db.String(64), nullable=True)
    mainblock_hash: Mapped[str | None] = mapped_column(db.String(64), nullable=True)
    replay_hash: Mapped[str | None] = mapped_column(db.String(64), nullable=True)
    settlement_hash: Mapped[str | None] = mapped_column(db.String(64), nullable=True)
    settlement_epoch_id: Mapped[int | None] = mapped_column(db.BigInteger, nullable=True)
    state_before_json: Mapped[dict | None] = mapped_column(db.JSON, nullable=True)
    state_after_json: Mapped[dict | None] = mapped_column(db.JSON, nullable=True)
    operations_json: Mapped[list | None] = mapped_column(db.JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_summary(self) -> dict:
        manifest = self.manifest_json or {}
        lineage = manifest.get("lineage") or {}
        triad = manifest.get("triad") or {}
        network = manifest.get("network") or {}
        resources = manifest.get("resources") or {}
        return {
            "id": self.id,
            "certificate_serial": self.certificate_serial,
            "certificate_number": self.certificate_number,
            "main_index": self.main_index,
            "main_block_id": self.main_block_id,
            "born_at": manifest.get("born_at") or (self.created_at.isoformat() if self.created_at else None),
            "snapshot_hash": self.snapshot_hash,
            "mainblock_hash": self.mainblock_hash,
            "replay_hash": self.replay_hash,
            "settlement_hash": self.settlement_hash,
            "settlement_epoch_id": self.settlement_epoch_id,
            "lineage": lineage,
            "triad": triad,
            "network": network,
            "resources": resources,
        }

    def to_detail(self) -> dict:
        payload = self.to_summary()
        payload["manifest"] = self.manifest_json or {}
        payload["state_transition"] = {
            "state_before": self.state_before_json,
            "operations": self.operations_json,
            "state_after": self.state_after_json,
        }
        return payload
