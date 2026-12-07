"""
MusicChain CLUB Scoring Engine
Transforms micro-economic events into macro prestige scoring system.

Implements BOC/ITC core economics, graph centrality, social signals,
and scarcity multipliers for High-Society ranking system.
"""

import math
import json
from typing import Dict, Any, Optional, List, Tuple
from decimal import Decimal
from datetime import datetime, timedelta


class CLUBScoringEngine:
    """
    CLUB scoring engine that transforms micro-economic events into macro prestige scores.
    
    Core Components:
    - ECON_VALUE: BOC/ITC economic value calculation
    - GRAPH_CENTRALITY: Network influence and connectivity
    - SOCIAL_SIGNAL: Behavioral weighting and interaction patterns
    - SCARCITY_MULTIPLIER: High-society prestige mechanics
    """
    
    def __init__(self):
        # Economic weights (tunable for balance)
        self.ECON_WEIGHTS = {
            "mccc": 1.0,      # Primary economic value
            "fuel": 0.3333,      # Utility value
            "gas": 0.0833,       # Utility value  
            "itc": 3.1          # Premium token value
        }
        
        # Social interaction weights (behavioral importance)
        self.SOCIAL_WEIGHTS = {
            "like": 1.7,        # Basic engagement
            "boost": 2.4,       # High-value support
            "comment": 2.0,      # Content contribution
            "download": 4.3,     # Strong commitment
            "follow": 2.9,       # Social connection
            "collab": 5.0,      # Creative partnership
            "gift": 1.3,        # Generous behavior
            "remix": 4.75,       # Creative contribution
        }
        
        # Scoring coefficients (tunable for game balance)
        self.ALPHA = 0.45        # Economic value weight
        self.BETA = 0.35        # Graph centrality weight
        self.GAMMA = 0.2         # Social signal weight
        self.DELTA = 0.1         # Scarcity multiplier weight
        
        # Decay and activity parameters
        self.ACTIVITY_DECAY_RATE = 0.95  # Daily decay for inactive users
        self.MIN_ACTIVITY_THRESHOLD = 0.1   # Minimum activity to avoid full score decay
        
        # Dual-timescale decay parameters
        self.SHORT_TERM_DECAY_RATE = 0.08  # Fast decay for activity relevance (8% daily)
        self.LONG_TERM_DECAY_RATE = 0.01   # Slow decay for prestige memory (1% daily)
        self.SHORT_TERM_WEIGHT = 0.7        # Weight for recent activity
        self.LONG_TERM_WEIGHT = 0.3         # Weight for historical prestige
        self.ROLLING_WEIGHTS = {          # Final score composition
            "7d": 0.5,              # 50% recent activity
            "30d": 0.3,             # 30% medium-term
            "all": 0.2               # 20% lifetime achievement
        }
        
        # Anti-exploit parameters
        self.MAX_DAILY_BOOSTS = 10      # Prevent boost spam
        self.UNIQUE_INTERACTION_BONUS = 1.5  # Bonus for diverse interactions
        self.TRUST_DECAY_RATE = 0.95      # Trust decay for inactive accounts
        self.MIN_ACCOUNT_AGE_DAYS = 7     # Minimum age for full trust weight
        
        # Asymmetric edge weighting for directional influence
        self.EDGE_WEIGHTS = {
            "like": 1.0,        # Weak connection
            "comment": 2.0,      # Moderate connection
            "boost": 4.0,       # Strong connection
            "follow": 6.0,       # Persistent connection
            "collab": 8.0,       # Creative partnership
            "gift": 5.0,        # Generous behavior
            "remix": 7.0,       # Creative contribution
            "download": 3.0      # Strong commitment
        }
        
    def compute_econ_value(self, rewards: Dict[str, Any]) -> float:
        """
        Calculate BOC/ITC economic value from ECVM rewards.
        
        Uses weighted sum of economic tokens with logarithmic normalization.
        """
        econ_value = 0.0
        
        for token, weight in self.ECON_WEIGHTS.items():
            delta = rewards.get(token, 0)
            if isinstance(delta, (int, float)):
                econ_value += delta * weight
        
        # Apply logarithmic normalization to prevent whale dominance
        if econ_value > 0:
            econ_value = math.log(1 + econ_value)
        else:
            econ_value = -math.log(1 - abs(econ_value))
        
        return econ_value
    
    def compute_graph_centrality(self, user_id: int, interaction_network: Dict[int, Dict]) -> float:
        """
        Calculate graph centrality score based on interaction network.
        
        Combines:
        - Degree centrality (number of unique connections)
        - Weighted edges (interaction importance)
        - Multi-hop influence (2-hop propagation for real influence)
        - PageRank-style recursive influence
        """
        if user_id not in interaction_network:
            return 0.0
        
        user_interactions = interaction_network[user_id]
        
        # Degree centrality: unique interaction partners
        unique_partners = set()
        for target_id, interactions in user_interactions.items():
            unique_partners.add(target_id)
        
        degree_centrality = len(unique_partners)
        
        # Weighted centrality: sum of interaction weights
        weighted_centrality = 0.0
        for target_id, interactions in user_interactions.items():
            target_score = self.get_cached_user_score(target_id)
            interaction_weight = sum(
                self.SOCIAL_WEIGHTS.get(interaction_type, 1.0) 
                for interaction_type in interactions
            )
            weighted_centrality += target_score * interaction_weight * 0.1
        
        # Multi-hop influence: 2-hop propagation for real influence
        first_hop_influence = 0.0
        second_hop_influence = 0.0
        
        for partner_id in unique_partners:
            # First hop: direct connections
            partner_score = self.get_cached_user_score(partner_id)
            first_hop_influence += partner_score * 0.7
            
            # Second hop: connections of direct connections
            if partner_id in interaction_network:
                for second_partner_id in interaction_network[partner_id]:
                    second_partner_score = self.get_cached_user_score(second_partner_id)
                    second_hop_influence += second_partner_score * 0.3
        
        # PageRank-style recursive influence
        damping_factor = 0.85  # Damping factor for PageRank
        recursive_influence = (
            (1 - damping_factor) +
            damping_factor * (first_hop_influence + second_hop_influence) / len(unique_partners)
        ) if len(unique_partners) > 0 else 0.0
        
        # Combine centrality measures with improved influence calculation
        total_centrality = (
            degree_centrality * 0.2 +           # Reduced weight for basic connections
            weighted_centrality * 0.3 +           # Moderate weight for weighted interactions
            first_hop_influence * 0.3 +            # Strong weight for 2-hop influence
            recursive_influence * 0.2                # Strong weight for PageRank-style influence
        )
        
        # Apply logarithmic scaling
        return math.log(1 + total_centrality)
    
    def compute_social_signal(self, user_id: int, interaction_history: List[Dict]) -> float:
        """
        Calculate social signal based on interaction patterns and diversity.
        
        Rewards:
        - Interaction diversity (different types)
        - Consistency (regular activity)
        - Rare interactions (high-weight actions)
        """
        if not interaction_history:
            return 0.0
        
        # Count interaction types
        interaction_counts = {}
        unique_targets = set()
        recent_interactions = []
        
        cutoff_time = datetime.utcnow() - timedelta(days=30)
        
        for interaction in interaction_history:
            if interaction.get('timestamp') and datetime.fromisoformat(interaction['timestamp']) > cutoff_time:
                interaction_type = interaction.get('type', 'unknown')
                interaction_counts[interaction_type] = interaction_counts.get(interaction_type, 0) + 1
                unique_targets.add(interaction.get('target_id'))
                recent_interactions.append(interaction)
        
        # Diversity bonus: different interaction types
        diversity_score = len(interaction_counts) * self.UNIQUE_INTERACTION_BONUS
        
        # Consistency score: regular activity pattern
        consistency_score = len(recent_interactions) * 0.1
        
        # Rare interaction bonus: high-weight actions
        rarity_score = 0.0
        for interaction_type, count in interaction_counts.items():
            weight = self.SOCIAL_WEIGHTS.get(interaction_type, 1.0)
            if weight > 2.0:  # High-value interactions
                rarity_score += count * weight * 0.5
        
        # Social signal combination
        social_signal = (
            diversity_score * 0.4 +
            consistency_score * 0.3 +
            rarity_score * 0.3
        )
        
        return social_signal
    
    def compute_scarcity_multiplier(self, user_id: int, tier: str) -> float:
        """
        Calculate scarcity multiplier based on tier and activity patterns.
        
        Higher tiers get better multipliers, but activity decay applies to all.
        """
        # Base multiplier by tier
        tier_multipliers = {
            "Iron": 1.0,
            "Bronze": 1.2,
            "Silver": 1.5,
            "Gold": 2.0,
            "Platinum": 2.8,
            "Emerald": 3.5,
            "Diamond": 4.2,
            "Saphir": 5.0,
            "Pearl": 6.0
        }
        
        base_multiplier = tier_multipliers.get(tier, 1.0)
        
        # Activity decay: inactive users lose multiplier
        activity_score = self.get_user_activity_score(user_id)
        if activity_score < self.MIN_ACTIVITY_THRESHOLD:
            decay_factor = self.ACTIVITY_DECAY_RATE ** (30 - activity_score)  # Decay based on inactivity days
        else:
            decay_factor = 1.0
        
        return base_multiplier * decay_factor
    
    def compute_dual_timescale_decay(self, interaction_history: List[Dict]) -> Dict[str, float]:
        """
        Compute dual-timescale decay for stable economic system.
        
        Combines short-term activity relevance with long-term prestige memory.
        """
        if not interaction_history:
            return {"short_term": 0.0, "long_term": 0.0}
        
        now = datetime.utcnow()
        short_term_score = 0.0
        long_term_score = 0.0
        
        for interaction in interaction_history:
            interaction_time = datetime.fromisoformat(interaction['timestamp'])
            age_days = (now - interaction_time).days
            
            if age_days > 0:
                # Short-term: fast decay for activity relevance
                short_decay = math.exp(-self.SHORT_TERM_DECAY_RATE * age_days)
                short_term_score += short_decay
                
                # Long-term: slow decay for prestige memory
                long_decay = math.exp(-self.LONG_TERM_DECAY_RATE * age_days)
                long_term_score += long_decay
        
        return {
            "short_term": short_term_score,
            "long_term": long_term_score
        }
    
    def compute_trust_weight(self, user_id: int, account_age_days: int = None, 
                          unique_interactions: int = None) -> float:
        """
        Calculate trust weight for interaction source to prevent exploit vectors.
        
        Combines account age, interaction diversity, and historical performance.
        """
        if account_age_days is None:
            account_age_days = self.MIN_ACCOUNT_AGE_DAYS
        
        if unique_interactions is None:
            unique_interactions = 1  # Fallback minimum
        
        # Age component: older accounts are more trusted
        age_trust = min(1.0, math.log(1 + account_age_days))
        
        # Diversity component: users with diverse interaction patterns are more trusted
        diversity_trust = min(1.0, math.log(1 + unique_interactions) * 0.5)
        
        # Historical performance component: based on existing score with sigmoid normalization
        historical_score = self.get_cached_user_score(user_id)
        
        def sigmoid(x):
            return 1 / (1 + math.exp(-x))
        
        performance_trust = sigmoid(historical_score / 50)  # Normalize around score=50
        
        # Combined trust weight with decay for inactive accounts
        trust_weight = age_trust * diversity_trust * performance_trust
        
        # Apply entropy modifier for advanced exploit detection
        if unique_interactions > 1:
            # Get user's interaction types for entropy calculation
            user_actions = []  # This would need to be passed in or calculated
            if user_actions:
                entropy = self.compute_interaction_entropy(user_actions)
                expected_entropy = math.log(len(set(user_actions)))  # Maximum entropy
                entropy_factor = min(1.0, entropy / expected_entropy) if expected_entropy > 0 else 1.0
                trust_weight *= entropy_factor
        
        # Apply trust decay for inactive accounts
        activity_score = self.get_user_activity_score(user_id)
        if activity_score < self.MIN_ACTIVITY_THRESHOLD:
            trust_weight *= self.TRUST_DECAY_RATE ** (30 - activity_score)
        
        # Clamp trust to prevent runaway elites and zero-value users
        trust_weight = max(0.1, min(1.0, trust_weight))
        
        return trust_weight
    
    def compute_interaction_entropy(self, actions: List[str]) -> float:
        """
        Calculate interaction entropy to detect coordinated behavior patterns.
        
        High entropy = natural, unpredictable behavior (trusted)
        Low entropy = coordinated, predictable behavior (suspicious)
        """
        if not actions:
            return 0.0
        
        total = len(actions)
        if total <= 1:
            return 0.0
        
        # Calculate frequency distribution
        freq = {}
        for action in actions:
            freq[action] = freq.get(action, 0) + 1
        
        # Calculate entropy
        entropy = 0.0
        for count in freq.values():
            probability = count / total
            if probability > 0:
                entropy -= probability * math.log(probability)
        
        return entropy
    
    def compute_time_weighted_econ(self, interaction_history: List[Dict]) -> float:
        """
        Compute time-weighted economic value from interaction history.
        
        Applies dual-timescale decay at event level instead of snapshot calculation.
        """
        if not interaction_history:
            return 0.0
        
        now = datetime.utcnow()
        total = 0.0
        
        for event in interaction_history:
            rewards = event.get("rewards", {})
            event_value = self.compute_econ_value(rewards)
            
            age_days = (now - datetime.fromisoformat(event["timestamp"])).days
            
            # Apply dual-timescale decay
            short_decay = math.exp(-self.SHORT_TERM_DECAY_RATE * age_days)
            long_decay = math.exp(-self.LONG_TERM_DECAY_RATE * age_days)
            
            decay_weight = (
                self.SHORT_TERM_WEIGHT * short_decay +
                self.LONG_TERM_WEIGHT * long_decay
            )
            
            total += event_value * decay_weight
        
        return total
    
    def compute_club_score(self, user_id: int, rewards: Dict[str, Any], 
                         action_type: str, target_id: int, 
                         interaction_network: Dict[int, Dict] = None,
                         interaction_history: List[Dict] = None,
                         user_tier: str = "Iron",
                         time_weighted: bool = True) -> Dict[str, Any]:
        """
        Calculate comprehensive CLUB score combining all components.
        
        Formula:
        CLUB_SCORE = α * ECON_VALUE + β * GRAPH_CENTRALITY + γ * SOCIAL_SIGNAL + δ * SCARCITY
        
        Returns detailed breakdown for transparency and debugging.
        """
        # Component 1: Economic Value (time-weighted)
        if time_weighted and interaction_history:
            econ_value = self.compute_time_weighted_econ(interaction_history)
        else:
            econ_value = self.compute_econ_value(rewards)
        
        # Component 2: Graph Centrality
        if interaction_network:
            graph_centrality = self.compute_graph_centrality(user_id, interaction_network)
        else:
            graph_centrality = 0.0
        
        # Component 3: Social Signal
        if interaction_history:
            social_signal = self.compute_social_signal(user_id, interaction_history)
        else:
            social_signal = self.SOCIAL_WEIGHTS.get(action_type, 1.0)
        
        # Component 4: Scarcity Multiplier
        scarcity_multiplier = self.compute_scarcity_multiplier(user_id, user_tier)
        
        # Component 5: Trust Weighting (prevents exploit vectors)
        trust_weight = self.compute_trust_weight(user_id)
        
        # Apply trust weighting to economic value
        econ_value *= trust_weight
        
        # Final CLUB score calculation
        club_score = (
            self.ALPHA * econ_value +
            self.BETA * graph_centrality +
            self.GAMMA * social_signal +
            self.DELTA * scarcity_multiplier
        )
        
        # Normalize score to prevent overflow
        normalized_score = club_score / (self.ALPHA + self.BETA + self.GAMMA + self.DELTA)
        
        return {
            "club_score": normalized_score,
            "components": {
                "econ_value": econ_value,
                "graph_centrality": graph_centrality,
                "social_signal": social_signal,
                "scarcity_multiplier": scarcity_multiplier
            },
            "weights": {
                "alpha": self.ALPHA,
                "beta": self.BETA,
                "gamma": self.GAMMA,
                "delta": self.DELTA
            },
            "breakdown": {
                "alpha_component": self.ALPHA * econ_value,
                "beta_component": self.BETA * graph_centrality,
                "gamma_component": self.GAMMA * social_signal,
                "delta_component": self.DELTA * scarcity_multiplier
            }
        }
    
    def get_cached_user_score(self, user_id: int) -> float:
        """
        Get cached user score for graph calculations.
        """
        # This would integrate with Redis cache
        # For now, return a simple lookup
        return 1.0  # Placeholder implementation
    
    def get_user_activity_score(self, user_id: int) -> float:
        """
        Calculate user activity score based on recent interactions.
        """
        # This would integrate with Redis cache
        # For now, return a simple activity measure
        return 1.0  # Placeholder implementation
    
    def update_interaction_network(self, interaction_network: Dict[int, Dict], 
                              user_id: int, target_id: int, 
                              interaction_type: str):
        """
        Update interaction network graph for centrality calculations.
        """
        if user_id not in interaction_network:
            interaction_network[user_id] = {}
        
        if target_id not in interaction_network[user_id]:
            interaction_network[user_id][target_id] = []
        
        interaction_network[user_id][target_id].append(interaction_type)
    
    def detect_exploit_patterns(self, user_id: int, interaction_history: List[Dict]) -> Dict[str, Any]:
        """
        Detect potential exploit patterns for anti-abuse measures.
        
        Returns:
        - boost_spam: Too many boosts in short time
        - circular_interactions: Suspicious circular interaction patterns
        - bot_patterns: Automated-like behavior
        """
        if not interaction_history:
            return {"suspicious": False}
        
        recent_interactions = [
            interaction for interaction in interaction_history
            if datetime.fromisoformat(interaction['timestamp']) > datetime.utcnow() - timedelta(days=1)
        ]
        
        # Check for boost spam
        boost_count = sum(1 for interaction in recent_interactions if interaction['type'] == 'boost')
        boost_spam = boost_count > self.MAX_DAILY_BOOSTS
        
        # Check for circular interactions
        targets = [interaction['target_id'] for interaction in recent_interactions]
        unique_targets = len(set(targets))
        circular_ratio = len(targets) / max(unique_targets, 1)
        circular_interactions = circular_ratio > 2.0  # Interacting with same users repeatedly
        
        # Check for bot patterns (consistent timing)
        timestamps = [
            datetime.fromisoformat(interaction['timestamp'])
            for interaction in recent_interactions
        ]
        
        bot_patterns = False
        if len(timestamps) > 5:
            intervals = [
                (timestamps[i+1] - timestamps[i]).total_seconds()
                for i in range(len(timestamps) - 1)
            ]
            # Very consistent intervals suggest bot behavior
            interval_variance = sum(intervals) / len(intervals)
            bot_patterns = interval_variance < 5.0  # Less than 5 seconds variance
        
        suspicious = boost_spam or circular_interactions or bot_patterns
        
        return {
            "suspicious": suspicious,
            "boost_spam": boost_spam,
            "circular_interactions": circular_interactions,
            "bot_patterns": bot_patterns,
            "risk_score": sum([boost_spam, circular_interactions, bot_patterns])
        }
    
    def calculate_rankings(self, user_scores: Dict[int, Dict]) -> List[Dict[str, Any]]:
        """
        Calculate CLUB rankings from user scores.
        
        Returns sorted list with rank positions and score breakdowns.
        """
        ranked_users = []
        
        for user_id, score_data in user_scores.items():
            club_score = score_data.get("club_score", 0.0)
            
            ranked_users.append({
                "user_id": user_id,
                "club_score": club_score,
                "rank": 0,  # Will be calculated below
                "components": score_data.get("components", {}),
                "tier": score_data.get("tier", "Iron")
            })
        
        # Sort by CLUB score (descending)
        ranked_users.sort(key=lambda x: x["club_score"], reverse=True)
        
        # Assign ranks
        for i, user_data in enumerate(ranked_users):
            user_data["rank"] = i + 1
        
        return ranked_users
    
    def get_scoring_config(self) -> Dict[str, Any]:
        """
        Get current scoring configuration for transparency.
        """
        return {
            "econ_weights": self.ECON_WEIGHTS,
            "social_weights": self.SOCIAL_WEIGHTS,
            "scoring_coefficients": {
                "alpha": self.ALPHA,
                "beta": self.BETA,
                "gamma": self.GAMMA,
                "delta": self.DELTA
            },
            "decay_parameters": {
                "activity_decay_rate": self.ACTIVITY_DECAY_RATE,
                "min_activity_threshold": self.MIN_ACTIVITY_THRESHOLD
            },
            "anti_exploit": {
                "max_daily_boosts": self.MAX_DAILY_BOOSTS,
                "unique_interaction_bonus": self.UNIQUE_INTERACTION_BONUS
            }
        }


# Global scoring engine instance
club_scoring_engine = CLUBScoringEngine()
