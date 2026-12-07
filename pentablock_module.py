# pentablock_module.py

from collections import defaultdict
from datetime import datetime
from blockchain_transaction import BlockchainTransaction
from blockchain_base import Blockchaini3

VALUE_WEIGHTS = {
    'listenings': {
        'listener_reward': 0.00031,
        'artist_reward': 0.00013,
        'musicchain_fee': 0.000076,
    },
    'interactions': {
        'tia_value': 0.0035,
        'pia_value': 0.0017,
    },
    'generations': {
        'mccc_per_user': 0.00031,
        'pia_per_user': 0.00015,
        'tia_per_user': 0.00018,
        'fuel_per_user': 0.00019,
        'gas_per_user': 0.00016,
    },
    'trades': {
        'energy_per_trade_unit': 0.0066,
        'money_per_trade_unit': 0.0067,
    },
    'shop': {
        'mccc_per_purchase': 0.0081,
        'pia_per_purchase': 0.0052,
        'tia_per_purchase': 0.0057,
        'fuel_per_purchase': 0.0081,
        'gas_per_purchase': 0.0081,
    }
}

PENTABLOCK_THRESHOLDS = {
    "listenings": 1300,
    "interactions": 5,
    "generations": 1,
    "trades": 1,
    "shop": 1,
}


class Pentablock:
    def __init__(self, listenings=None, interactions=None, generations=None, trades=None, shop=None):
        self.listenings = listenings or []
        self.interactions = interactions or []
        self.generations = generations or []
        self.trades = trades or []
        self.shop = shop or []

        self.itc_totals = defaultdict(float)
        self.user_contributions = defaultdict(int)
        self.reward_transactions = []

    def build_itcs_and_contributions(self):
        """Calculate total ITC pool and count contributions per user"""
        # --- Listenings ---
        for tx in self.listenings:
            self.itc_totals["listener_reward"] += VALUE_WEIGHTS["listenings"]["listener_reward"]
            self.itc_totals["artist_reward"] += VALUE_WEIGHTS["listenings"]["artist_reward"]
            self.itc_totals["musicchain_fee"] += VALUE_WEIGHTS["listenings"]["musicchain_fee"]
            self.user_contributions[tx.user_id] += 1

        # --- Interactions ---
        for tx in self.interactions:
            self.itc_totals["tia"] += VALUE_WEIGHTS["interactions"]["tia_value"]
            self.itc_totals["pia"] += VALUE_WEIGHTS["interactions"]["pia_value"]
            self.user_contributions[tx.user_id] += 1

        # --- Generations ---
        for tx in self.generations:
            self.itc_totals["mccc"] += VALUE_WEIGHTS["generations"]["mccc_per_user"]
            self.itc_totals["pia"]  += VALUE_WEIGHTS["generations"]["pia_per_user"]
            self.itc_totals["tia"]  += VALUE_WEIGHTS["generations"]["tia_per_user"]
            self.itc_totals["fuel"] += VALUE_WEIGHTS["generations"]["fuel_per_user"]
            self.itc_totals["gas"]  += VALUE_WEIGHTS["generations"]["gas_per_user"]
            self.user_contributions[tx.user_id] += 1

        # --- Trades ---
        for tx in self.traded:
            self.itc_totals["energy"] += VALUE_WEIGHTS["trades"]["energy_per_trade_unit"]
            self.itc_totals["money"]  += VALUE_WEIGHTS["trades"]["money_per_trade_unit"]
            self.user_contributions[tx.user_id] += 1

        # --- Shop ---
        for tx in self.shop:
            self.itc_totals["mccc"] += VALUE_WEIGHTS["shop"]["mccc_per_purchase"]
            self.itc_totals["pia"]  += VALUE_WEIGHTS["shop"]["pia_per_purchase"]
            self.itc_totals["tia"]  += VALUE_WEIGHTS["shop"]["tia_per_purchase"]
            self.itc_totals["fuel"] += VALUE_WEIGHTS["shop"]["fuel_per_purchase"]
            self.itc_totals["gas"]  += VALUE_WEIGHTS["shop"]["gas_per_purchase"]
            self.user_contributions[tx.user_id] += 1

    def create_reward_transactions(self):
        """Distribute total ITC to users based on contribution share"""
        self.build_itcs_and_contributions()
        total_contributions = sum(self.user_contributions.values())
        if total_contributions == 0:
            return

        for user_id, contrib_count in self.user_contributions.items():
            share = contrib_count / total_contributions

            reward_breakdown = {k: round(v * share, 8) for k, v in self.itc_totals.items()}
            tx = BlockchainTransaction(
                from_user="0xMusicChainTreasury",
                to_user=f"user:{user_id}",
                amount=reward_breakdown.get("mccc", 0.0),  # Highlight MCCC as base "amount"
                tx_type="itc_reward",
                user_id=user_id,
                data={
                    "reward_share": round(share, 5),
                    "rewards": reward_breakdown
                },
                timestamp=datetime.utcnow().isoformat()
            )
            self.reward_transactions.append(tx)

