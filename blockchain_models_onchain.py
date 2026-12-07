# blockchain_models_onchain.py
import hashlib
from datetime import datetime
from decimal import Decimal

from extensions import db


class BaseChainBlock:
    id = db.Column(db.BigInteger, primary_key=True)
    block_index = db.Column(db.Integer, nullable=False)
    previous_hash = db.Column(db.String(128), nullable=True)
    block_hash = db.Column(db.String(128), nullable=True)
    event_count = db.Column(db.Integer, nullable=False, default=0)
    totals_mccc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    totals_fuel = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    totals_gas = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    event_types = db.Column(db.JSON, default=dict)
    chunk_record_id = db.Column(db.Integer, nullable=False, index=True)
    proof_ref = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def compute_hash(self):
        payload = (
            f"{self.block_index}|{self.previous_hash}|{self.event_count}|"
            f"{self.totals_mccc}|{self.totals_fuel}|{self.totals_gas}|{self.proof_ref}"
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def to_dict(self):
        return {
            "id": self.id,
            "block_index": self.block_index,
            "previous_hash": self.previous_hash,
            "block_hash": self.block_hash,
            "event_count": self.event_count,
            "totals_mccc": str(self.totals_mccc or 0),
            "totals_fuel": str(self.totals_fuel or 0),
            "totals_gas": str(self.totals_gas or 0),
            "event_types": self.event_types or {},
            "chunk_record_id": self.chunk_record_id,
            "proof_ref": self.proof_ref,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UserActiveChainBlock(BaseChainBlock, db.Model):
    __tablename__ = "user_active_chain_block"
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)


class UserPassiveChainBlock(BaseChainBlock, db.Model):
    __tablename__ = "user_passive_chain_block"
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)


class MusicChainGlobalBlock(BaseChainBlock, db.Model):
    __tablename__ = "musicchain_global_chain_block"
    role_source = db.Column(db.String(16), nullable=False, default="musicchain")
    user_id = db.Column(db.BigInteger, nullable=True, index=True)
