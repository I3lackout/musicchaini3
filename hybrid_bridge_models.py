# musicchaini3/models/hybrid_bridge_models.py
from extensions import db
from datetime import datetime
from decimal import Decimal

# ==============================================================
# 🪩  Bridge Transaction Log
# ==============================================================
class BridgeTransaction(db.Model):
    __tablename__ = "bridge_transaction"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    direction = db.Column(db.String(16), nullable=False)  # "ascend" or "return"
    mccc_used = db.Column(db.Numeric(24, 10), default=0)
    fuel_used = db.Column(db.Numeric(24, 10), default=0)
    gas_used = db.Column(db.Numeric(24, 10), default=0)
    itc_generated = db.Column(db.Numeric(24, 10), default=0)
    mc_generated = db.Column(db.Numeric(24, 10), default=0)
    bonus_factor = db.Column(db.Numeric(8, 4), default=1)
    tunnel_hash = db.Column(db.String(64), index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    proof_meta = db.Column(db.JSON, default={})

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "direction": self.direction,
            "mccc_used": str(self.mccc_used),
            "fuel_used": str(self.fuel_used),
            "gas_used": str(self.gas_used),
            "itc_generated": str(self.itc_generated),
            "mc_generated": str(self.mc_generated),
            "bonus_factor": str(self.bonus_factor),
            "tunnel_hash": self.tunnel_hash,
            "created_at": self.created_at.isoformat(),
        }


# ==============================================================
# 💱  AMM Swap Log
# ==============================================================
class IX3SwapLog(db.Model):
    __tablename__ = "ix3_swap_log"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    from_symbol = db.Column(db.String(8), nullable=False)
    to_symbol = db.Column(db.String(8), nullable=False)
    amount_in = db.Column(db.Numeric(24, 10), nullable=False)
    amount_out = db.Column(db.Numeric(24, 10), nullable=False)
    fee_bps = db.Column(db.Numeric(6, 2), default=30)
    pool_itc_reserve = db.Column(db.Numeric(30, 12))
    pool_mc_reserve = db.Column(db.Numeric(30, 12))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "pair": f"{self.from_symbol}/{self.to_symbol}",
            "amount_in": str(self.amount_in),
            "amount_out": str(self.amount_out),
            "fee_bps": str(self.fee_bps),
            "pool_itc_reserve": str(self.pool_itc_reserve),
            "pool_mc_reserve": str(self.pool_mc_reserve),
            "created_at": self.created_at.isoformat(),
        }


class IX3ChunkAuditLog(db.Model):
    __tablename__ = "ix3_chunk_audit_log"

    block_id = db.Column(db.BigInteger, primary_key=True)
    processed_at = db.Column(db.DateTime, default=datetime.utcnow)


# ==============================================================
# ⚙️  iX3 RuleSet (tunnel config)
# ==============================================================
class IX3RuleSet(db.Model):
    __tablename__ = "ix3_ruleset"

    id = db.Column(db.Integer, primary_key=True)
    alpha_ratio = db.Column(db.Numeric(10, 6), default=Decimal("0.45"))  # MCCC→ITC
    beta_ratio = db.Column(db.Numeric(10, 6), default=Decimal("0.35"))   # Fuel→ITC
    gamma_ratio = db.Column(db.Numeric(10, 6), default=Decimal("0.20"))  # Gas→ITC
    mc_mint_ratio = db.Column(db.Numeric(10, 6), default=Decimal("1.00"))
    itc_to_mccc_rate = db.Column(db.Numeric(10, 6), default=Decimal("0.65"))
    max_bonus = db.Column(db.Numeric(10, 6), default=Decimal("1.50"))
    updated_by = db.Column(db.Integer, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "alpha_ratio": str(self.alpha_ratio),
            "beta_ratio": str(self.beta_ratio),
            "gamma_ratio": str(self.gamma_ratio),
            "mc_mint_ratio": str(self.mc_mint_ratio),
            "itc_to_mccc_rate": str(self.itc_to_mccc_rate),
            "max_bonus": str(self.max_bonus),
            "updated_by": self.updated_by,
            "updated_at": self.updated_at.isoformat(),
        }


# ==============================================================
# 🧩  Governance Proposal (for ITC-based voting)
# ==============================================================
class IX3GovernanceProposal(db.Model):
    __tablename__ = "ix3_governance_proposal"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text)
    proposed_by = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(24), default="active")  # active, passed, failed, executed
    for_votes = db.Column(db.Numeric(24, 8), default=0)
    against_votes = db.Column(db.Numeric(24, 8), default=0)
    quorum_pct = db.Column(db.Numeric(8, 4), default=10.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "for_votes": str(self.for_votes),
            "against_votes": str(self.against_votes),
            "quorum_pct": str(self.quorum_pct),
            "created_at": self.created_at.isoformat(),
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
        }


# ==============================================================
# 🧱  Smart Contracts & Consensus (PoW + PoS)
# ==============================================================
class IX3SmartContract(db.Model):
    __tablename__ = "ix3_smart_contract"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, nullable=False, index=True)
    contract_type = db.Column(db.String(32), nullable=False)
    tunnel_address = db.Column(db.String(96), unique=True, nullable=False)
    pow_difficulty = db.Column(db.Integer, default=1)
    pos_requirement = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    status = db.Column(db.String(24), default="active", index=True)
    contract_meta = db.Column(db.JSON, default=dict)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "contract_type": self.contract_type,
            "tunnel_address": self.tunnel_address,
            "pow_difficulty": self.pow_difficulty,
            "pos_requirement": str(self.pos_requirement or 0),
            "status": self.status,
            "metadata": self.contract_meta or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class IX3ConsensusNode(db.Model):
    __tablename__ = "ix3_consensus_node"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("ix3_smart_contract.id"), nullable=False, index=True)
    mode = db.Column(db.String(8), nullable=False)  # pow | pos
    work_submitted = db.Column(db.BigInteger, default=0)
    stake_amount = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    last_heartbeat = db.Column(db.DateTime, default=datetime.utcnow)
    reward_share = db.Column(db.Numeric(10, 6), default=Decimal("0"))

    contract = db.relationship("IX3SmartContract", backref=db.backref("nodes", lazy=True))

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "contract_id": self.contract_id,
            "mode": self.mode,
            "work_submitted": int(self.work_submitted or 0),
            "stake_amount": str(self.stake_amount or 0),
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "reward_share": str(self.reward_share or 0),
        }


class IX3ConsensusEvent(db.Model):
    __tablename__ = "ix3_consensus_event"

    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("ix3_smart_contract.id"), nullable=False)
    node_id = db.Column(db.Integer, db.ForeignKey("ix3_consensus_node.id"), nullable=False)
    event_type = db.Column(db.String(32), nullable=False)
    payload = db.Column(db.JSON, default=dict)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    contract = db.relationship("IX3SmartContract", backref=db.backref("consensus_events", lazy=True))
    node = db.relationship("IX3ConsensusNode", backref=db.backref("events", lazy=True))

    def to_dict(self):
        return {
            "id": self.id,
            "contract_id": self.contract_id,
            "node_id": self.node_id,
            "event_type": self.event_type,
            "payload": self.payload or {},
            "created_at": self.created_at.isoformat(),
        }


# ==============================================================
# 🔁  Tunnel Exchange Records (ITC Exchange inside IX3)
# ==============================================================
class IX3TunnelExchange(db.Model):
    __tablename__ = "ix3_tunnel_exchange"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    direction = db.Column(db.String(16), nullable=False)  # convert | offramp
    amount_mccc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    amount_itc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    asset = db.Column(db.String(24), nullable=True)
    contact = db.Column(db.String(128), nullable=True)
    status = db.Column(db.String(24), default="pending")
    proof_ref = db.Column(db.String(64), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    meta = db.Column(db.JSON, default=dict)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "direction": self.direction,
            "amount_mccc": str(self.amount_mccc or 0),
            "amount_itc": str(self.amount_itc or 0),
            "asset": self.asset,
            "contact": self.contact,
            "status": self.status,
            "proof_ref": self.proof_ref,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class MusicChainLevelIdea(db.Model):
    __tablename__ = "musicchain_level_idea"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    level_target = db.Column(db.Integer, nullable=False, default=1)
    idea_text = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(24), default="pending", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "level_target": self.level_target,
            "idea_text": self.idea_text,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class GovernanceProposal(db.Model):
    __tablename__ = "governance_proposal"

    id = db.Column(db.BigInteger, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(50), default="core")
    description = db.Column(db.Text, default="")
    budget_mccc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    budget_fuel = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    budget_gas = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    budget_itc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    status = db.Column(db.String(20), default="active", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    voting_starts_at = db.Column(db.DateTime, nullable=True)
    voting_ends_at = db.Column(db.DateTime, nullable=True)
    for_votes = db.Column(db.Numeric(30, 10), default=Decimal("0"))
    against_votes = db.Column(db.Numeric(30, 10), default=Decimal("0"))
    abstain_votes = db.Column(db.Numeric(30, 10), default=Decimal("0"))

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "budget": {
                "mccc": str(self.budget_mccc or 0),
                "fuel": str(self.budget_fuel or 0),
                "gas": str(self.budget_gas or 0),
                "itc": str(self.budget_itc or 0),
            },
            "status": self.status,
            "for_votes": str(self.for_votes or 0),
            "against_votes": str(self.against_votes or 0),
            "abstain_votes": str(self.abstain_votes or 0),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class GovernanceVote(db.Model):
    __tablename__ = "governance_vote"

    id = db.Column(db.BigInteger, primary_key=True)
    proposal_id = db.Column(db.BigInteger, db.ForeignKey("governance_proposal.id"), nullable=False, index=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False, index=True)
    choice = db.Column(db.String(10), nullable=False)
    weight = db.Column(db.Numeric(30, 10), default=Decimal("0"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("proposal_id", "user_id", name="uq_gov_vote_once"),)


class IX3ChunkTracker(db.Model):
    __tablename__ = "ix3_chunk_tracker"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=True, index=True)
    role = db.Column(db.String(16), nullable=False, index=True)  # activist | artist | musicchain
    current_count = db.Column(db.Integer, default=0)
    chunks_completed = db.Column(db.Integer, default=0)
    totals_mccc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    totals_fuel = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    totals_gas = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    event_types = db.Column(db.JSON, default=dict)
    interaction_hashes_json = db.Column(db.JSON, default=list)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("user_id", "role", name="uq_chunk_tracker_user_role"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "role": self.role,
            "current_count": self.current_count,
            "chunks_completed": self.chunks_completed,
            "totals_mccc": str(self.totals_mccc or 0),
            "totals_fuel": str(self.totals_fuel or 0),
            "totals_gas": str(self.totals_gas or 0),
            "event_types": self.event_types or {},
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class IX3ChunkRecord(db.Model):
    __tablename__ = "ix3_chunk_record"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=True, index=True)
    role = db.Column(db.String(16), nullable=False)
    chunk_index = db.Column(db.Integer, nullable=False)
    event_count = db.Column(db.Integer, nullable=False)
    totals_mccc = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    totals_fuel = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    totals_gas = db.Column(db.Numeric(24, 10), default=Decimal("0"))
    event_types = db.Column(db.JSON, default=dict)
    proof_ref = db.Column(db.String(64), nullable=True, index=True)
    previous_chunk_hash = db.Column(db.String(64), nullable=True)
    chunk_hash = db.Column(db.String(64), nullable=True, index=True)
    state_before_json = db.Column(db.JSON, nullable=True)
    state_after_json = db.Column(db.JSON, nullable=True)
    operations_json = db.Column(db.JSON, nullable=True)
    interaction_hashes_json = db.Column(db.JSON, default=list)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "role": self.role,
            "chunk_index": self.chunk_index,
            "event_count": self.event_count,
            "totals_mccc": str(self.totals_mccc or 0),
            "totals_fuel": str(self.totals_fuel or 0),
            "totals_gas": str(self.totals_gas or 0),
            "event_types": self.event_types or {},
            "proof_ref": self.proof_ref,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
