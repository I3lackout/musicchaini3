"""
MusicChain Economic Cognition System - Non-Circular Flow Equations

This module implements the mathematical foundation of the Tri-Origin Value System (TOVS)
with strict anti-circular design rules to prevent systemic inflation and valuation loops.

Core Design Principles:
1. ITC generates UIS, not reverse (RULE 1)
2. Chunks are analytical + governance layer only (RULE 2) 
3. ITC comes ONLY from IX3 conversion layer (RULE 3)
4. All chunk calculations are snapshot-based (RULE 4)
"""

from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Tuple, Optional
import math

# Economic Constants
ALPHA_ACTIVIST = Decimal("0.4")    # Weight for activist contribution
BETA_CREATOR = Decimal("0.35")     # Weight for creator contribution  
GAMMA_CHAIN = Decimal("0.25")       # Weight for chain contribution
ALPHA_PLUS_BETA_PLUS_GAMMA = ALPHA_ACTIVIST + BETA_CREATOR + GAMMA_CHAIN  # Must equal 1.0

# IX3 Conversion Constants
MC_CC_PER_ITC = Decimal("103.0")    # 103 McCC = 1 ITC (deterministic)
SUBBLOCKS_PER_I3 = 30               # 30 subblocks → 1 I3 block
I3_BLOCKS_PER_MAIN = 13             # 13 I3 blocks → 1 main block

# Decay and Normalization
DAILY_DECAY_RATE = Decimal("0.13") # 13% daily decay
CHUNK_WINDOW_HOURS = 24            # 24-hour chunk windows
MAX_DECAY_DAYS = 30                 # Maximum days before value reaches near-zero

# Resource Flow Weights (from existing MusicChain system)
FUEL_WEIGHT = Decimal("0.0000007")  # Fuel consumption rate per second
GAS_WEIGHT = Decimal("0.0000003")   # Gas generation rate per second
MCCC_WEIGHT = Decimal("0.0000003521316")  # McCC generation rate per second


class EconomicFlowEngine:
    """
    Core mathematical engine for the MusicChain Economic Cognition System
    
    Implements the 6-step non-circular flow:
    A) Raw value aggregation
    B) IX3 conversion  
    C) Chunk formation
    D) Attribution split
    E) User UIS score
    F) System density
    """
    
    def __init__(self):
        self.decay_cache = {}  # Cache for decay calculations
        self.conversion_cache = {}  # Cache for IX3 conversion rates
    
    def step_a_raw_value_aggregation(self, events: List[Dict]) -> Decimal:
        """
        STEP A: Raw value aggregation (OFF-CHAIN → IX3)
        
        V_raw = Σ(mc_cc + λf + μg)_events
        
        Where:
        - mc_cc = McCC from events
        - λ = Fuel weight coefficient  
        - f = Fuel from events
        - μ = Gas weight coefficient
        - g = Gas from events
        """
        total_value = Decimal("0")
        
        for event in events:
            mc_cc = Decimal(str(event.get('mc_cc', 0)))
            fuel = Decimal(str(event.get('fuel', 0)))
            gas = Decimal(str(event.get('gas', 0)))
            
            # Apply resource weights and sum
            event_value = mc_cc + (FUEL_WEIGHT * fuel) + (GAS_WEIGHT * gas)
            total_value += event_value
        
        return total_value
    
    def step_b_ix3_conversion(self, v_raw: Decimal, conversion_rate: Optional[Decimal] = None) -> Decimal:
        """
        STEP B: IX3 conversion (BRIDGE → ITC)
        
        ITC_generated = f(V_raw) * r_bridge
        
        Where:
        - f() = deterministic conversion function
        - r_bridge = IX3 conversion ratio (103 McCC → 1 ITC)
        """
        if conversion_rate is None:
            conversion_rate = MC_CC_PER_ITC
        
        # Deterministic conversion: V_raw / McCC_per_ITC
        try:
            itc_generated = v_raw / conversion_rate
            return max(Decimal("0"), itc_generated)  # Prevent negative values
        except (InvalidOperation, ZeroDivisionError):
            return Decimal("0")
    
    def step_c_chunk_formation(self, itc_system: Decimal, ix3_system: Decimal, 
                              start_time: datetime, end_time: datetime) -> Dict:
        """
        STEP C: Chunk formation (IMPORTANT ANTI-INFLATION STEP)
        
        Chunk_t = g(ITC_system(t), IX3_system(t))
        
        Key rule: Chunk is time-bound snapshot, not accumulation
        """
        # Calculate chunk duration
        duration_hours = (end_time - start_time).total_seconds() / 3600
        
        # System Density Factor (SDF) = IX3_system / ITC_system
        if itc_system > 0:
            sdf = ix3_system / itc_system
        else:
            sdf = Decimal("1.0")
        
        # Chunk value is normalized by system density
        chunk_value = ix3_system * sdf
        
        return {
            'chunk_value': chunk_value,
            'system_density_factor': sdf,
            'duration_hours': duration_hours,
            'start_time': start_time,
            'end_time': end_time,
            'itc_at_snapshot': itc_system,
            'ix3_at_snapshot': ix3_system
        }
    
    def step_d_attribution_split(self, user_contributions: Dict[str, Dict]) -> Dict[str, Decimal]:
        """
        STEP D: Attribution split (3-source model)
        
        C_user = αA + βC + γH
        
        Where:
        - A = Activist contribution
        - C = Creator contribution  
        - H = High-society validation impact
        - α + β + γ = 1 (normalization constraint)
        """
        attributions = {}
        
        for user_id, contrib in user_contributions.items():
            activist = Decimal(str(contrib.get('activist', 0)))
            creator = Decimal(str(contrib.get('creator', 0)))
            chain = Decimal(str(contrib.get('chain', 0)))
            
            # Apply role weights with normalization
            weighted_score = (
                (activist * ALPHA_ACTIVIST) +
                (creator * BETA_CREATOR) +
                (chain * GAMMA_CHAIN)
            )
            
            attributions[user_id] = weighted_score
        
        return attributions
    
    def step_e_user_uis_score(self, user_chunk_attributions: List[Tuple[str, Decimal, datetime]]) -> Decimal:
        """
        STEP E: USER UIS SCORE (final influence)
        
        UIS_u = Σ C_user,chunks
        
        With time decay applied to prevent permanent dominance
        """
        total_uis = Decimal("0")
        current_time = datetime.now(timezone.utc)
        
        for user_id, chunk_score, chunk_time in user_chunk_attributions:
            # Calculate time decay
            days_since_chunk = (current_time - chunk_time).days
            
            if days_since_chunk >= MAX_DECAY_DAYS:
                continue  # Value has decayed to near-zero
            
            decay_factor = self._calculate_decay_factor(days_since_chunk)
            
            # Apply decay to chunk contribution
            decayed_score = chunk_score * decay_factor
            total_uis += decayed_score
        
        return total_uis
    
    def step_f_system_density(self, chunk_total: Decimal, itc_circulating: Decimal) -> Decimal:
        """
        STEP F: SYSTEM DENSITY (prevents inflation collapse)
        
        SDF = Chunk_total / ITC_circulating
        
        Used for:
        - governance weighting
        - reward dampening
        - inflation balancing
        """
        if itc_circulating > 0:
            sdf = chunk_total / itc_circulating
        else:
            sdf = Decimal("1.0")
        
        # Clamp SDF to prevent extreme values
        return max(Decimal("0.1"), min(Decimal("10.0"), sdf))
    
    def _calculate_decay_factor(self, days: int) -> Decimal:
        """
        Calculate exponential decay factor
        
        decay_factor = (1 - daily_decay_rate) ^ days
        """
        if days in self.decay_cache:
            return self.decay_cache[days]
        
        # Exponential decay
        decay_factor = (Decimal("1") - DAILY_DECAY_RATE) ** days
        
        # Cache result
        self.decay_cache[days] = decay_factor
        
        return decay_factor
    
    def calculate_itc_influence_efficiency(self, uis_score: Decimal, itc_balance: Decimal) -> Decimal:
        """
        Calculate ITC Influence Efficiency (IIE)
        
        IIE = ITC_user / UIS
        
        Answers: "How much influence does 1 ITC give this user?"
        """
        if uis_score > 0:
            iie = itc_balance / uis_score
        else:
            iie = Decimal("0")
        
        return iie
    
    def validate_anti_circular_rules(self, calculation_data: Dict) -> List[str]:
        """
        Validate that all anti-circular design rules are followed
        
        Returns list of violations if any
        """
        violations = []
        
        # RULE 1: ITC generates UIS, not reverse
        if 'uis_generating_itc' in calculation_data and calculation_data['uis_generating_itc']:
            violations.append("RULE 1 VIOLATION: UIS being used to generate ITC")
        
        # RULE 2: Chunks must NOT feed back into IX3 production
        if 'chunks_to_ix3' in calculation_data and calculation_data['chunks_to_ix3']:
            violations.append("RULE 2 VIOLATION: Chunks feeding back into IX3 production")
        
        # RULE 3: ITC must not be derived from chunks
        if 'itc_from_chunks' in calculation_data and calculation_data['itc_from_chunks']:
            violations.append("RULE 3 VIOLATION: ITC being derived from chunks")
        
        # RULE 4: All chunk calculations must be snapshot-based
        if 'continuous_revaluation' in calculation_data and calculation_data['continuous_revaluation']:
            violations.append("RULE 4 VIOLATION: Continuous revaluation instead of snapshots")
        
        return violations
    
    def calculate_unified_influence_score(self, user_data: Dict) -> Dict:
        """
        Calculate complete Unified Influence Score (UIS) with all components
        
        UIS = αO + βB + γH
        
        Where:
        - O = off-chain interaction value
        - B = IX3 bridge contribution  
        - H = on-chain high society impact
        """
        # Extract components
        off_chain_value = Decimal(str(user_data.get('off_chain_value', 0)))
        bridge_contribution = Decimal(str(user_data.get('bridge_contribution', 0)))
        high_society_impact = Decimal(str(user_data.get('high_society_impact', 0)))
        
        # Apply scaling constants (could be dynamic in future)
        kappa_1 = Decimal("1.0")  # Off-chain scaling
        kappa_2 = Decimal("1.0")  # Bridge scaling  
        kappa_3 = Decimal("1.0")  # High-society scaling
        
        # Calculate weighted UIS
        uis = (
            kappa_1 * off_chain_value * ALPHA_ACTIVIST +
            kappa_2 * bridge_contribution * BETA_CREATOR +
            kappa_3 * high_society_impact * GAMMA_CHAIN
        )
        
        # Calculate component breakdown for dashboard
        activist_component = kappa_1 * off_chain_value * ALPHA_ACTIVIST
        creator_component = kappa_2 * bridge_contribution * BETA_CREATOR
        chain_component = kappa_3 * high_society_impact * GAMMA_CHAIN
        
        return {
            'uis_total': uis,
            'activist_component': activist_component,
            'creator_component': creator_component,
            'chain_component': chain_component,
            'role_dominance': {
                'activist': float(activist_component / uis * 100) if uis > 0 else 0,
                'creator': float(creator_component / uis * 100) if uis > 0 else 0,
                'chain': float(chain_component / uis * 100) if uis > 0 else 0
            }
        }
    
    def simulate_governance_impact(self, user_id: str, influence_change: Decimal, 
                                  system_state: Dict) -> Dict:
        """
        Simulate governance impact of user influence changes
        
        Used for the High Society Dashboard simulation layer
        """
        current_itc = Decimal(str(system_state.get('total_itc', 0)))
        current_chunks = Decimal(str(system_state.get('total_chunks', 0)))
        current_sdf = self.step_f_system_density(current_chunks, current_itc)
        
        # Simulate influence change
        new_user_influence = influence_change
        new_total_influence = Decimal(str(system_state.get('total_uis', 0))) + new_user_influence
        
        # Calculate new system state
        new_sdf = current_sdf  # SDF unchanged by individual influence change
        
        # Governance weight changes
        governance_weight_change = new_user_influence / new_total_influence if new_total_influence > 0 else Decimal("0")
        
        return {
            'governance_weight_change': float(governance_weight_change * 100),  # As percentage
            'new_sdf': float(new_sdf),
            'influence_percentile': self._calculate_percentile(new_user_influence, system_state),
            'system_stability': self._assess_system_stability(new_sdf, governance_weight_change)
        }
    
    def _calculate_percentile(self, value: Decimal, system_state: Dict) -> float:
        """Calculate percentile rank within system"""
        # Simplified percentile calculation
        total_users = system_state.get('total_users', 1)
        users_below = system_state.get('users_below_current', 0)
        
        return (users_below / total_users) * 100 if total_users > 0 else 0
    
    def _assess_system_stability(self, sdf: Decimal, weight_change: Decimal) -> str:
        """Assess system stability based on SDF and influence changes"""
        if sdf > Decimal("5.0") or sdf < Decimal("0.2"):
            return "UNSTABLE"
        elif abs(weight_change) > Decimal("0.1"):  # 10% change threshold
            return "VOLATILE"
        else:
            return "STABLE"


# Global engine instance
economic_engine = EconomicFlowEngine()


def create_chunk_window(start_time: Optional[datetime] = None, 
                       window_hours: int = CHUNK_WINDOW_HOURS) -> Tuple[datetime, datetime]:
    """
    Create standardized time windows for chunk formation
    """
    if start_time is None:
        start_time = datetime.now(timezone.utc)
    
    end_time = start_time + timedelta(hours=window_hours)
    return start_time, end_time


def validate_normalization_constraint(alpha: Decimal, beta: Decimal, gamma: Decimal) -> bool:
    """
    Validate that α + β + γ = 1 (normalization constraint)
    """
    total = alpha + beta + gamma
    return abs(float(total - 1.0)) < 0.0001  # Allow for floating point precision


def calculate_optimal_chunk_size(system_activity_rate: Decimal, 
                                target_chunks_per_day: int = 1) -> int:
    """
    Calculate optimal chunk size based on system activity
    
    Larger chunks for high activity, smaller for low activity
    """
    base_chunk_size = 1000  # Base number of events per chunk
    
    # Adjust based on activity rate (events per hour)
    activity_multiplier = system_activity_rate / Decimal("100")  # Normalize to 100 events/hour
    
    optimal_size = int(base_chunk_size * activity_multiplier)
    
    # Clamp to reasonable bounds
    return max(100, min(10000, optimal_size))


# Export main functions for easy access
__all__ = [
    'EconomicFlowEngine',
    'economic_engine',
    'create_chunk_window',
    'validate_normalization_constraint',
    'calculate_optimal_chunk_size'
]
