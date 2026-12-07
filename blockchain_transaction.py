import json
from datetime import datetime
from extensions import db

class BlockchainTransaction(db.Model):
    __tablename__ = 'blockchain_transaction'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    from_user = db.Column(db.String(255))
    to_user = db.Column(db.String(255))
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'))  # keep only this one
    amount = db.Column(db.Float)
    tx_type = db.Column(db.String(64))
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    data = db.Column(db.JSON)
    tx_id = db.Column(db.String(255), unique=True)  # optional unique field

    def __init__(self, from_user=None, to_user=None, track_id=None, amount=0, tx_type=None, user_id=None, data=None, timestamp=None, **kwargs):
        self.from_user = from_user or kwargs.get('from_user')
        self.to_user = to_user or kwargs.get('to_user')
        self.track_id = track_id if track_id is not None else kwargs.get('track_id')
        self.amount = amount if amount is not None else kwargs.get('amount', 0)
        self.tx_type = tx_type or kwargs.get('tx_type')
        self.user_id = user_id or kwargs.get('user_id')
        self.data = data if data is not None else kwargs.get('data')
        raw_ts = timestamp or kwargs.get('timestamp')
        if isinstance(raw_ts, str):
            try:
                raw_ts = datetime.fromisoformat(raw_ts.replace('Z', '+00:00')).replace(tzinfo=None)
            except Exception:
                raw_ts = None
        elif isinstance(raw_ts, datetime) and raw_ts.tzinfo is not None:
            raw_ts = raw_ts.replace(tzinfo=None)
        self.timestamp = raw_ts or datetime.utcnow()
        self.tx_id = kwargs.get('tx_id') or self.compute_tx_id()

    def compute_tx_id(self):
        """Generate a unique TX ID based on sender, receiver, tx_type, timestamp, and unique component."""
        import uuid
        ts = self.timestamp.isoformat() if hasattr(self.timestamp, 'isoformat') else str(self.timestamp)
        return f"{self.from_user}-{self.to_user}-{self.tx_type or 'tx'}-{ts}-{uuid.uuid4().hex[:8]}"

    def to_dict(self):
        """Return a dict representation of the transaction."""
        return {
            "from_user": self.from_user,
            "to_user": self.to_user,
            "track_id": self.track_id,
            "amount": self.amount,
            "tx_type": self.tx_type,
            "user_id": self.user_id,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
            "tx_id": self.tx_id
        }

    def compute_tx_id(self):
        return f"{self.from_user}-{self.to_user}-{self.timestamp}"

    def to_dict(self):
        return {
            "from_user": self.from_user,
            "to_user": self.to_user,
            "track_id": self.track_id,
            "amount": self.amount,
            "tx_type": self.tx_type,
            "user_id": self.user_id,
            "data": self.data,
            "timestamp": self.timestamp,
            "tx_id": self.tx_id
        }

    def compute_hash(index, transactions, previous_hash, nonce=0, timestamp=None):
        import hashlib, json
        block_string = json.dumps({
            "index": index,
            "transactions": transactions,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "timestamp": str(timestamp) if timestamp else "",
        }, sort_keys=True).encode()

        return hashlib.sha256(block_string).hexdigest(), timestamp or datetime.utcnow()
