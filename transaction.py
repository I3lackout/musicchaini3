# blockchain_transaction.py
from datetime import datetime
import json
from utils import calculate_hash
from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock
import blockchain_models
from extensions import db
from tx_blockchain import TxBlockchain

class BlockchainTransaction:
    def __init__(self, from_user, to_user, track_id, amount, tx_type, user_id, data, timestamp=None, tx_id=None):
        self.from_user = from_user
        self.to_user = to_user
        self.track_id = track_id
        self.amount = amount
        self.tx_type = tx_type
        self.user_id = user_id
        self.data = data or {}
        self.timestamp = timestamp or datetime.utcnow().isoformat()
        self.tx_id = tx_id or self.compute_tx_id()

    def compute_tx_id(self):
        content = {
            'from_user': self.from_user,
            'to_user': self.to_user,
            'track_id': self.track_id,
            'amount': self.amount,
            'tx_type': self.tx_type,
            'user_id': self.user_id,
            'data': self.data,
            'timestamp': self.timestamp
        }
        return calculate_hash(content)

    def log_to_db(self):
        tx_model = blockchain_models.TransactionModel(
            from_user=self.from_user,
            to_user=self.to_user,
            track_id=self.track_id,
            amount=self.amount,
            tx_type=self.tx_type,
            user_id=self.user_id,
            data=self.data,
            timestamp=self.timestamp,
            tx_id=self.tx_id
        )
        db.session.add(tx_model)
        db.session.commit()

    def to_dict(self):
        return {
            'tx_id': self.tx_id,
            'from_user': self.from_user,
            'to_user': self.to_user,
            'track_id': self.track_id,
            'amount': self.amount,
            'tx_type': self.tx_type,
            'user_id': self.user_id,
            'data': self.data,
            'timestamp': self.timestamp
        }
