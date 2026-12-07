"""
In-memory Economy Digital Twin — clones ledger state, never writes DB or blockchain.

    economy = deepcopy(current_ledger)
    sim = EconomySimulator(economy, baseline, multipliers)
    result = sim.run(recommendation, days=30)  # memory only
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class EconomySimulator:
    """Memory-only parameter projection using the protocol digital twin."""

    def __init__(
        self,
        *,
        ledger: Dict[str, Any],
        baseline: Dict[str, Any],
        knob_multipliers: Dict[str, float],
    ):
        self.ledger = copy.deepcopy(ledger)
        self.baseline = copy.deepcopy(baseline)
        self.knob_multipliers = copy.deepcopy(knob_multipliers)

    @classmethod
    def from_session(cls, session) -> "EconomySimulator":
        from musicchain.economics.balance_equivalence import build_balance_equivalence
        from musicchain.economics.economic_policy import get_active_multipliers
        from musicchain.economics.protocol_twin import collect_live_baseline

        ledger = build_balance_equivalence(session)
        try:
            baseline = collect_live_baseline(session)
        except Exception as exc:
            logger.warning("twin baseline fallback: %s", exc)
            treas = ledger.get("treasury") or {}
            baseline = {
                "users": max(1, int((ledger.get("member_users") or {}).get("wallet_count") or 13)),
                "daily_events": 100.0,
                "daily_events_per_user": 7.7,
                "avg_listening_minutes_per_day": 45.0,
                "interactions_per_user_per_day": 1.5,
                "events_source": "fallback_minimal",
                "events_source_trusted": False,
                "empirical_daily_itc": 0.0,
                "treasury": dict(treas),
            }
        mults = get_active_multipliers(session)
        return cls(ledger=ledger, baseline=baseline, knob_multipliers=mults)

    def run(
        self,
        recommendation: Dict[str, Any],
        *,
        mode: str = "adaptive",
        trigger: str = "recommendation",
        horizon_days: int = 31,
    ) -> Dict[str, Any]:
        """Project SEC-knob change — returns memory-only result dict."""
        from musicchain.economics.economic_policy import simulate_recommendation

        # simulate_recommendation is read-only; we pass a shallow session-free path by
        # reusing its twin math on our cloned baseline + multipliers.
        from musicchain.economics import economic_policy as ep
        from musicchain.economics.protocol_twin import ScenarioInput, simulate_scenario

        baseline = copy.deepcopy(self.baseline)
        users = max(1, int(baseline.get("users") or 1))
        scenario = ScenarioInput(
            users=users,
            listening_minutes_per_day=float(baseline.get("avg_listening_minutes_per_day") or 45),
            interactions_per_user_per_day=float(baseline.get("interactions_per_user_per_day") or 1),
            horizon_days=max(7, min(int(horizon_days or 31), 365)),
        )
        current_result = simulate_scenario(baseline, scenario)

        knob = str(recommendation.get("target_knob") or "POLICY_HOLD")
        raw_delta = float(recommendation.get("delta_pct") or 0)
        bias = ep.TRIGGER_BIAS.get(str(trigger or "recommendation"), 1.0)
        if trigger in ep.TRIGGER_BIAS and trigger != "recommendation":
            raw_delta = raw_delta * bias if raw_delta else bias
        delta = ep._clamp_delta(raw_delta, mode)

        current_knob_mult = dict(self.knob_multipliers)
        projected_knob_mult = ep.apply_delta_to_multipliers(current_knob_mult, knob, delta)
        current_res = ep.resource_multipliers_from_knobs(current_knob_mult)
        projected_res = ep.resource_multipliers_from_knobs(projected_knob_mult)

        adjusted_result = ep._scale_twin_result(
            current_result,
            {
                "mccc": projected_res["mccc"] / max(current_res["mccc"], 1e-9),
                "fuel": projected_res["fuel"] / max(current_res["fuel"], 1e-9),
                "gas": projected_res["gas"] / max(current_res["gas"], 1e-9),
            },
        )
        current_pred = ep._prediction_summary(current_result)
        adjusted_pred = ep._prediction_summary(adjusted_result)

        return {
            "memory_only": True,
            "persisted": False,
            "horizon_days": scenario.horizon_days,
            "mode": mode,
            "trigger": trigger,
            "knob": knob,
            "delta_pct_applied": delta,
            "current_multipliers": current_knob_mult,
            "projected_multipliers": projected_knob_mult,
            "ledger_snapshot": {
                "treasury": dict(self.ledger.get("treasury") or {}),
                "member_users": dict(self.ledger.get("member_users") or {}),
                "integrity": dict(self.ledger.get("economy_integrity") or {}),
            },
            "current": current_pred,
            "projected": adjusted_pred,
            "delta": {
                "mccc_horizon_pct": ep._pct_delta(adjusted_pred["mccc_horizon"], current_pred["mccc_horizon"]),
                "fuel_horizon_pct": ep._pct_delta(adjusted_pred["fuel_horizon"], current_pred["fuel_horizon"]),
                "gas_horizon_pct": ep._pct_delta(adjusted_pred["gas_horizon"], current_pred["gas_horizon"]),
                "itc_horizon_pct": ep._pct_delta(adjusted_pred["itc_horizon"], current_pred["itc_horizon"]),
                "inflation_pct": ep._pct_delta(adjusted_pred["inflation_pct"], current_pred["inflation_pct"]),
            },
            "explain": {
                "recommendation": recommendation,
                "note": (
                    "Digital twin cloned in memory — no database writes, no blockchain writes. "
                    "Only Apply commits SEC rate parameters."
                ),
            },
        }

    def preview(
        self,
        recommendation: Dict[str, Any],
        *,
        mode: str = "adaptive",
        trigger: str = "recommendation",
        horizon_days: int = 31,
    ) -> Dict[str, Any]:
        return self.run(recommendation, mode=mode, trigger=trigger, horizon_days=horizon_days)


def run_memory_simulation(
    session,
    recommendation: Dict[str, Any],
    *,
    mode: str = "adaptive",
    trigger: str = "recommendation",
    horizon_days: int = 31,
) -> Dict[str, Any]:
    """Convenience entry — always memory-only."""
    return EconomySimulator.from_session(session).run(
        recommendation,
        mode=mode,
        trigger=trigger,
        horizon_days=horizon_days,
    )
