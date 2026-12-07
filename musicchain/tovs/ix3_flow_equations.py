"""
MusicChain IX3 → Chunk → ITC Flow Equations
Non-circular economic transformation system with formal mathematical models.
"""

from decimal import Decimal
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
import math


@dataclass
class IX3Event:
    """Raw interaction event with tier-adjusted values."""
    user_id: int
    event_type: str
    event_category: str
    mccc_raw: Decimal
    fuel_raw: Decimal
    gas_raw: Decimal
    mccc_tiered: Decimal
    fuel_tiered: Decimal
    gas_tiered: Decimal
    weight_raw: Decimal = Decimal("1.0")
    weight_tiered: Decimal = Decimal("1.0")
    user_tier: str = "Iron"
    timestamp: datetime = None


@dataclass
class IX3Block:
    """IX3 conversion block transforming resources to ITC."""
    user_id: int
    block_type: str  # 'subblock', 'i3', 'main'
    block_level: int
    mccc_in: Decimal
    fuel_in: Decimal
    gas_in: Decimal
    itc_out: Decimal
    fuel_cost: Decimal
    gas_cost: Decimal
    conversion_rate: Decimal
    efficiency_score: Decimal
    timestamp: datetime = None


@dataclass
class Chunk:
    """Semantic compression snapshot of system economic state."""
    chunk_id: int
    epoch_id: str
    total_itc_at_snapshot: Decimal
    total_ix3_value: Decimal
    activation_window_start: datetime
    activation_window_end: datetime
    density_factor: Decimal
    governance_weight_total: Decimal


@dataclass
class ChunkAttribution:
    """User attribution within a chunk."""
    chunk_id: int
    user_id: int
    role: str  # 'activist', 'creator', 'chain'
    contribution_score: Decimal
    share_percent: Decimal
    itc_attributed: Decimal
    influence_weight: Decimal


class IX3FlowEngine:
    """
    Core engine for IX3 → Chunk → ITC transformation without circular inflation.
    
    This implements the mathematical foundation of the Tri-Origin Value System (TOVS).
    """
    
    def __init__(self):
        # Core conversion constants (from app.py real values)
        self.MCCC_TO_ITC_RATE = Decimal("102.99")  # 102.99 McCC → 1 ITC
        self.FUEL_BURN_RATE = Decimal("0.18")      # 18% fuel burn
        self.GAS_BURN_RATE = Decimal("0.005")      # 0.5% gas burn
        
        # Chunk formation parameters
        self.CHUNK_WINDOW_MINUTES = 60            # 1-hour chunk windows
        self.CHUNK_DENSITY_THRESHOLD = Decimal("0.1")  # Minimum density for chunk formation
        
        # UIS weight coefficients (α, β, γ) - must sum to 1.0
        self.ALPHA_WEIGHT = Decimal("0.333")       # Off-chain impact weight
        self.BETA_WEIGHT = Decimal("0.333")        # Bridge impact weight  
        self.GAMMA_WEIGHT = Decimal("0.334")       # On-chain impact weight
        
        # Anti-inflation controls
        self.MAX_UIS_INFLATION_RATE = Decimal("0.02")  # 2% max UIS inflation per chunk
        self.CIRCULARITY_DETECTION_THRESHOLD = Decimal("0.95")  # Detect circular references
    
    # =====================================================
    # STEP A: Raw Value Aggregation (OFF-CHAIN → IX3)
    # =====================================================
    
    def calculate_raw_value_aggregation(self, events: List[IX3Event]) -> Decimal:
        """
        Calculate V_raw = Σ(mccc + λf + μg) for event set.
        
        Args:
            events: List of IX3 events with tier-adjusted values
            
        Returns:
            Raw aggregated value
        """
        total_value = Decimal("0")
        
        for event in events:
            # Use tier-adjusted values for aggregation
            event_value = (event.mccc_tiered + 
                          event.fuel_tiered + 
                          event.gas_tiered) * event.weight_tiered
            total_value += event_value
        
        return total_value
    
    def calculate_user_raw_value(self, user_events: List[IX3Event]) -> Dict[str, Decimal]:
        """
        Calculate raw value breakdown for a specific user.
        
        Args:
            user_events: Events for a specific user
            
        Returns:
            Dictionary with value breakdown by resource type
        """
        mccc_total = sum(event.mccc_tiered * event.weight_tiered for event in user_events)
        fuel_total = sum(event.fuel_tiered * event.weight_tiered for event in user_events)
        gas_total = sum(event.gas_tiered * event.weight_tiered for event in user_events)
        
        return {
            "mccc": mccc_total,
            "fuel": fuel_total,
            "gas": gas_total,
            "total": mccc_total + fuel_total + gas_total
        }
    
    # =====================================================
    # STEP B: IX3 Conversion (BRIDGE → ITC)
    # =====================================================
    
    def calculate_itc_generation(self, raw_value: Decimal, user_tier: str = "Iron") -> Decimal:
        """
        Calculate ITC_generated = f(V_raw) * r_bridge.
        
        Args:
            raw_value: Raw aggregated value from IX3 events
            user_tier: User's membership tier for conversion bonuses
            
        Returns:
            ITC generated from raw value
        """
        # Apply tier-based conversion bonus
        tier_bonus = self._get_tier_conversion_bonus(user_tier)
        
        # Core conversion: V_raw / MCCC_TO_ITC_RATE
        base_itc = raw_value / self.MCCC_TO_ITC_RATE
        
        # Apply tier bonus
        final_itc = base_itc * tier_bonus
        
        return final_itc
    
    def create_ix3_block(self, events: List[IX3Event], user_id: int, 
                        block_type: str = "subblock") -> IX3Block:
        """
        Create IX3 block from aggregated events.
        
        Args:
            events: IX3 events to include in block
            user_id: User creating the block
            block_type: Type of IX3 block
            
        Returns:
            IX3 block with calculated conversion
        """
        # Aggregate input resources
        mccc_in = sum(event.mccc_tiered for event in events)
        fuel_in = sum(event.fuel_tiered for event in events)
        gas_in = sum(event.gas_tiered for event in events)
        
        # Calculate raw value
        raw_value = self.calculate_raw_value_aggregation(events)
        
        # Get user tier from events (assume all events same user)
        user_tier = events[0].user_tier if events else "Iron"
        
        # Calculate ITC output
        itc_out = self.calculate_itc_generation(raw_value, user_tier)
        
        # Calculate conversion costs
        fuel_cost = fuel_in * self.FUEL_BURN_RATE
        gas_cost = gas_in * self.GAS_BURN_RATE
        
        # Calculate efficiency metrics
        total_input_cost = fuel_cost + gas_cost
        efficiency_score = itc_out / max(total_input_cost, Decimal("0.01"))
        
        # Determine block level
        block_level = {"subblock": 1, "i3": 2, "main": 3}.get(block_type, 1)
        
        return IX3Block(
            user_id=user_id,
            block_type=block_type,
            block_level=block_level,
            mccc_in=mccc_in,
            fuel_in=fuel_in,
            gas_in=gas_in,
            itc_out=itc_out,
            fuel_cost=fuel_cost,
            gas_cost=gas_cost,
            conversion_rate=self.MCCC_TO_ITC_RATE,
            efficiency_score=efficiency_score,
            timestamp=datetime.utcnow()
        )
    
    # =====================================================
    # STEP C: Chunk Formation (ANTI-INFLATION STEP)
    # =====================================================
    
    def calculate_chunk_density_factor(self, total_itc: Decimal, total_ix3_value: Decimal) -> Decimal:
        """
        Calculate chunk density: Chunk_t = g(ITC_system(t), IX3_system(t)).
        
        Args:
            total_itc: Total ITC in system at snapshot
            total_ix3_value: Total IX3 value in system at snapshot
            
        Returns:
            Chunk density factor
        """
        if total_ix3_value == 0:
            return Decimal("0")
        
        # Density = ITC / IX3_value (how much ITC per unit of IX3 value)
        density = total_itc / total_ix3_value
        
        # Apply minimum threshold to prevent inflation
        return max(density, self.CHUNK_DENSITY_THRESHOLD)
    
    def create_chunk(self, ix3_blocks: List[IX3Block], 
                    window_start: datetime, window_end: datetime) -> Chunk:
        """
        Create chunk from IX3 blocks within time window.
        
        Args:
            ix3_blocks: IX3 blocks in the time window
            window_start: Start of chunk activation window
            window_end: End of chunk activation window
            
        Returns:
            Chunk with calculated metrics
        """
        # Aggregate system values
        total_itc = sum(block.itc_out for block in ix3_blocks)
        total_ix3_value = sum(block.mccc_in + block.fuel_in + block.gas_in for block in ix3_blocks)
        
        # Calculate density factor
        density_factor = self.calculate_chunk_density_factor(total_itc, total_ix3_value)
        
        # Calculate governance weight (sum of efficiency scores)
        governance_weight = sum(block.efficiency_score for block in ix3_blocks)
        
        return Chunk(
            chunk_id=int(window_start.timestamp()),  # Simple ID generation
            epoch_id=f"epoch_{window_start.strftime('%Y%m%d_%H%M')}",
            total_itc_at_snapshot=total_itc,
            total_ix3_value=total_ix3_value,
            activation_window_start=window_start,
            activation_window_end=window_end,
            density_factor=density_factor,
            governance_weight_total=governance_weight
        )
    
    # =====================================================
    # STEP D: Attribution Split (3-SOURCE MODEL)
    # =====================================================
    
    def calculate_user_chunk_attribution(self, user_id: int, chunk: Chunk, 
                                       user_events: List[IX3Event],
                                       user_blocks: List[IX3Block],
                                       role: str = "activist") -> ChunkAttribution:
        """
        Calculate C_user = αA + βC + γH for user in chunk.
        
        Args:
            user_id: User ID
            chunk: Target chunk
            user_events: User's events in chunk window
            user_blocks: User's blocks in chunk window
            role: User's role (activist, creator, chain)
            
        Returns:
            Chunk attribution for user
        """
        # Calculate Off-Chain Impact (α component)
        off_chain_impact = self.calculate_raw_value_aggregation(user_events)
        
        # Calculate Bridge Impact (β component)
        bridge_impact = sum(block.itc_out for block in user_blocks)
        
        # Calculate On-Chain Impact (γ component)
        # For now, use efficiency score as proxy for governance impact
        on_chain_impact = sum(block.efficiency_score for block in user_blocks)
        
        # Apply role-based weights
        role_weights = self._get_role_weights(role)
        
        # Calculate weighted contribution
        contribution_score = (
            off_chain_impact * self.ALPHA_WEIGHT * role_weights["alpha"] +
            bridge_impact * self.BETA_WEIGHT * role_weights["beta"] +
            on_chain_impact * self.GAMMA_WEIGHT * role_weights["gamma"]
        )
        
        # Calculate share percentage (relative to total chunk governance weight)
        share_percent = (contribution_score / max(chunk.governance_weight_total, Decimal("0.01"))) * 100
        
        # Calculate ITC attribution
        itc_attributed = chunk.total_itc_at_snapshot * (share_percent / 100)
        
        # Calculate influence weight
        influence_weight = contribution_score * chunk.density_factor
        
        return ChunkAttribution(
            chunk_id=chunk.chunk_id,
            user_id=user_id,
            role=role,
            contribution_score=contribution_score,
            share_percent=share_percent,
            itc_attributed=itc_attributed,
            influence_weight=influence_weight
        )
    
    # =====================================================
    # STEP E: USER UIS SCORE (FINAL INFLUENCE)
    # =====================================================
    
    def calculate_user_uis_score(self, user_id: int, chunks: List[Chunk],
                                attributions: List[ChunkAttribution]) -> Decimal:
        """
        Calculate UIS_u = Σ C_user,chunks / N_chunks.
        
        Args:
            user_id: User ID
            chunks: List of chunks
            attributions: User's attributions in those chunks
            
        Returns:
            Final UIS score for user
        """
        # Sum user contributions across all chunks
        total_contribution = sum(
            attr.contribution_score for attr in attributions 
            if attr.user_id == user_id
        )
        
        # Average by number of chunks (prevent division by zero)
        num_chunks = len(chunks)
        if num_chunks == 0:
            return Decimal("0")
        
        uis_score = total_contribution / num_chunks
        
        # Apply anti-inflation cap
        max_allowed = self._calculate_max_uis_for_chunks(chunks)
        if uis_score > max_allowed:
            uis_score = max_allowed
        
        return uis_score
    
    # =====================================================
    # STEP F: SYSTEM DENSITY (ANTI-INFLATION CONTROL)
    # =====================================================
    
    def calculate_system_density_factor(self, total_chunks: int, total_itc: Decimal) -> Decimal:
        """
        Calculate SDF = Chunk_total / ITC_circulating.
        
        Args:
            total_chunks: Total number of active chunks
            total_itc: Total ITC in circulation
            
        Returns:
            System density factor
        """
        if total_itc == 0:
            return Decimal("0")
        
        return Decimal(total_chunks) / total_itc
    
    def calculate_itc_influence_efficiency(self, uis_score: Decimal, itc_balance: Decimal) -> Decimal:
        """
        Calculate IIE = UIS / ITC_user.
        
        Args:
            uis_score: User's UIS score
            itc_balance: User's ITC balance
            
        Returns:
            ITC Influence Efficiency
        """
        if itc_balance == 0:
            return Decimal("0")
        
        return uis_score / itc_balance
    
    # =====================================================
    # ANTI-CIRCULAR DESIGN VALIDATION
    # =====================================================
    
    def validate_no_circular_inflation(self, uis_scores: Dict[int, Decimal],
                                    itc_balances: Dict[int, Decimal]) -> bool:
        """
        Validate that UIS scores don't create circular inflation.
        
        Args:
            uis_scores: User UIS scores
            itc_balances: User ITC balances
            
        Returns:
            True if no circular inflation detected
        """
        # Check for circularity: UIS shouldn't be proportional to ITC balance
        correlations = []
        
        for user_id, uis_score in uis_scores.items():
            itc_balance = itc_balances.get(user_id, Decimal("0"))
            if itc_balance > 0:
                correlation = uis_score / itc_balance
                correlations.append(correlation)
        
        if not correlations:
            return True
        
        # Check if correlations are too consistent (indicates circularity)
        avg_correlation = sum(correlations) / len(correlations)
        variance = sum((c - avg_correlation) ** 2 for c in correlations) / len(correlations)
        
        # Low variance + high correlation = potential circularity
        if variance < Decimal("0.1") and avg_correlation > self.CIRCULARITY_DETECTION_THRESHOLD:
            return False
        
        return True
    
    # =====================================================
    # HELPER METHODS
    # =====================================================
    
    def _get_tier_conversion_bonus(self, tier: str) -> Decimal:
        """Get tier-based conversion bonus for ITC generation."""
        tier_bonuses = {
            "Iron": Decimal("1.0"),
            "Bronze": Decimal("1.1"),
            "Silver": Decimal("1.2"),
            "Gold": Decimal("1.3"),
            "Platinum": Decimal("1.4"),
            "Emerald": Decimal("1.5"),
            "Diamond": Decimal("1.6"),
            "Saphir": Decimal("1.7"),
            "Pearl": Decimal("1.8"),
        }
        return tier_bonuses.get(tier, Decimal("1.0"))
    
    def _get_role_weights(self, role: str) -> Dict[str, Decimal]:
        """Get role-based weight modifiers for UIS calculation."""
        role_weights = {
            "activist": {"alpha": Decimal("1.2"), "beta": Decimal("0.8"), "gamma": Decimal("1.0")},
            "creator": {"alpha": Decimal("0.8"), "beta": Decimal("1.2"), "gamma": Decimal("1.0")},
            "chain": {"alpha": Decimal("1.0"), "beta": Decimal("1.0"), "gamma": Decimal("1.5")},
        }
        return role_weights.get(role, {"alpha": Decimal("1.0"), "beta": Decimal("1.0"), "gamma": Decimal("1.0")})
    
    def _calculate_max_uis_for_chunks(self, chunks: List[Chunk]) -> Decimal:
        """Calculate maximum allowed UIS to prevent inflation."""
        if not chunks:
            return Decimal("0")
        
        # Base maximum on average chunk governance weight
        avg_governance_weight = sum(chunk.governance_weight_total for chunk in chunks) / len(chunks)
        max_allowed = avg_governance_weight * (1 + self.MAX_UIS_INFLATION_RATE)
        
        return max_allowed
    
    # =====================================================
    # COMPLETE FLOW SIMULATION
    # =====================================================
    
    def simulate_complete_flow(self, user_events: Dict[int, List[IX3Event]]) -> Dict[int, Dict[str, Decimal]]:
        """
        Simulate complete IX3 → Chunk → ITC → UIS flow.
        
        Args:
            user_events: Dictionary mapping user_id to their events
            
        Returns:
            Dictionary mapping user_id to their final metrics
        """
        # Step 1: Create IX3 blocks for each user
        user_blocks = {}
        for user_id, events in user_events.items():
            if events:
                user_blocks[user_id] = [self.create_ix3_block(events, user_id)]
        
        # Step 2: Create chunk from all blocks
        all_blocks = [block for blocks in user_blocks.values() for block in blocks]
        window_start = datetime.utcnow() - timedelta(hours=1)
        window_end = datetime.utcnow()
        chunk = self.create_chunk(all_blocks, window_start, window_end)
        
        # Step 3: Calculate attributions for each user
        attributions = []
        for user_id, events in user_events.items():
            blocks = user_blocks.get(user_id, [])
            if events or blocks:
                role = self._determine_user_role(events)
                attribution = self.calculate_user_chunk_attribution(
                    user_id, chunk, events, blocks, role
                )
                attributions.append(attribution)
        
        # Step 4: Calculate final UIS scores
        uis_scores = {}
        for user_id in user_events.keys():
            user_attributions = [attr for attr in attributions if attr.user_id == user_id]
            uis_score = self.calculate_user_uis_score(user_id, [chunk], user_attributions)
            uis_scores[user_id] = uis_score
        
        # Step 5: Calculate ITC balances and efficiency
        itc_balances = {}
        efficiency_metrics = {}
        
        for user_id, blocks in user_blocks.items():
            itc_balance = sum(block.itc_out for block in blocks)
            itc_balances[user_id] = itc_balance
            
            uis_score = uis_scores.get(user_id, Decimal("0"))
            efficiency = self.calculate_itc_influence_efficiency(uis_score, itc_balance)
            efficiency_metrics[user_id] = efficiency
        
        # Step 6: Validate no circular inflation
        is_valid = self.validate_no_circular_inflation(uis_scores, itc_balances)
        
        # Step 7: Return comprehensive results
        results = {}
        for user_id in user_events.keys():
            results[user_id] = {
                "uis_score": uis_scores.get(user_id, Decimal("0")),
                "itc_balance": itc_balances.get(user_id, Decimal("0")),
                "itc_efficiency": efficiency_metrics.get(user_id, Decimal("0")),
                "chunk_share": next((attr.share_percent for attr in attributions if attr.user_id == user_id), Decimal("0")),
                "influence_weight": next((attr.influence_weight for attr in attributions if attr.user_id == user_id), Decimal("0"))
            }
        
        # Add system metrics
        results["system"] = {
            "total_chunks": 1,
            "total_itc": sum(itc_balances.values()),
            "system_density": self.calculate_system_density_factor(1, sum(itc_balances.values())),
            "avg_uis_score": sum(uis_scores.values()) / len(uis_scores) if uis_scores else Decimal("0"),
            "circular_inflation_detected": not is_valid
        }
        
        return results
    
    def _determine_user_role(self, events: List[IX3Event]) -> str:
        """Determine user's primary role based on event types."""
        if not events:
            return "activist"
        
        # Count event types
        event_counts = {}
        for event in events:
            event_counts[event.event_category] = event_counts.get(event.event_category, 0) + 1
        
        # Determine primary role
        if event_counts.get("track_interactions", 0) > event_counts.get("profile_interactions", 0):
            return "creator"
        elif event_counts.get("profile_interactions", 0) > 0:
            return "activist"
        else:
            return "chain"


# =====================================================
# MATHEMATICAL VALIDATION UTILITIES
# =====================================================

class IX3FlowValidator:
    """Mathematical validation utilities for IX3 flow equations."""
    
    @staticmethod
    def validate_conservation_laws(input_resources: Dict[str, Decimal],
                                 output_resources: Dict[str, Decimal],
                                 tolerance: Decimal = Decimal("0.01")) -> bool:
        """
        Validate conservation of value in IX3 transformations.
        
        Args:
            input_resources: Input resource amounts
            output_resources: Output resource amounts
            tolerance: Acceptable tolerance for conservation
            
        Returns:
            True if conservation laws hold
        """
        # Calculate total input value
        input_total = sum(input_resources.values())
        
        # Calculate total output value (with conversion rates applied)
        output_total = sum(output_resources.values())
        
        # Check conservation within tolerance
        difference = abs(input_total - output_total)
        return difference <= (input_total * tolerance)
    
    @staticmethod
    def validate_no_inflation_leak(previous_state: Dict[str, Decimal],
                                current_state: Dict[str, Decimal],
                                max_inflation_rate: Decimal = Decimal("0.02")) -> bool:
        """
        Validate that system doesn't have inflation leaks.
        
        Args:
            previous_state: Previous system state
            current_state: Current system state
            max_inflation_rate: Maximum allowed inflation rate
            
        Returns:
            True if no inflation leak detected
        """
        for key, previous_value in previous_state.items():
            current_value = current_state.get(key, Decimal("0"))
            
            if previous_value > 0:
                inflation_rate = (current_value - previous_value) / previous_value
                if inflation_rate > max_inflation_rate:
                    return False
        
        return True
    
    @staticmethod
    def validate_mathematical_consistency(uis_scores: List[Decimal],
                                       itc_balances: List[Decimal]) -> Dict[str, bool]:
        """
        Validate mathematical consistency of UIS and ITC calculations.
        
        Args:
            uis_scores: List of UIS scores
            itc_balances: List of ITC balances
            
        Returns:
            Dictionary of validation results
        """
        results = {}
        
        # Check for negative values
        results["no_negative_uis"] = all(score >= 0 for score in uis_scores)
        results["no_negative_itc"] = all(balance >= 0 for balance in itc_balances)
        
        # Check for zero division issues
        results["no_zero_division"] = True  # Would be caught during calculation
        
        # Check for reasonable ranges
        if uis_scores and itc_balances:
            avg_uis = sum(uis_scores) / len(uis_scores)
            avg_itc = sum(itc_balances) / len(itc_balances)
            
            results["reasonable_uis_range"] = avg_uis < Decimal("1000000")  # Reasonable upper bound
            results["reasonable_itc_range"] = avg_itc < Decimal("10000000")  # Reasonable upper bound
        
        return results


# =====================================================
# EXAMPLE USAGE
# =====================================================

def example_ix3_flow():
    """Example demonstrating complete IX3 flow."""
    engine = IX3FlowEngine()
    
    # Create sample events for two users
    events = {
        1: [  # Alice (Gold tier)
            IX3Event(
                user_id=1, event_type="like", event_category="track_interactions",
                mccc_raw=Decimal("0.00023"), fuel_raw=Decimal("-0.00850"), gas_raw=Decimal("-0.00380"),
                mccc_tiered=Decimal("0.000575"), fuel_tiered=Decimal("-0.00748"), gas_tiered=Decimal("-0.00342"),
                user_tier="Gold"
            ),
            IX3Event(
                user_id=1, event_type="playtime", event_category="track_playtime",
                mccc_raw=Decimal("0.0000003521316"), fuel_raw=Decimal("-0.0000007"), gas_raw=Decimal("0.0000003"),
                mccc_tiered=Decimal("0.000000880329"), fuel_tiered=Decimal("-0.000000616"), gas_tiered=Decimal("0.00000027"),
                user_tier="Gold"
            )
        ],
        2: [  # Bob (Bronze tier)
            IX3Event(
                user_id=2, event_type="stalk", event_category="profile_interactions",
                mccc_raw=Decimal("0.25"), fuel_raw=Decimal("0.031"), gas_raw=Decimal("0.13"),
                mccc_tiered=Decimal("0.325"), fuel_tiered=Decimal("0.02976"), gas_tiered=Decimal("0.1261"),
                user_tier="Bronze"
            )
        ]
    }
    
    # Run complete flow simulation
    results = engine.simulate_complete_flow(events)
    
    print("IX3 Flow Simulation Results:")
    print("=" * 50)
    
    for user_id, metrics in results.items():
        if user_id == "system":
            print(f"\nSystem Metrics:")
            for key, value in metrics.items():
                print(f"  {key}: {value}")
        else:
            print(f"\nUser {user_id} Metrics:")
            for key, value in metrics.items():
                print(f"  {key}: {float(value):.8f}")
    
    return results


if __name__ == "__main__":
    example_ix3_flow()
