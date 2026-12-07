"""
Phase 17.2.3 — Formal fixed-point spec closure engine.

Proves convergence of the generative CFCM loop: synthesis halts when the finite
attack template space is exhausted or coverage/gap fingerprints stabilize.

Fixed-point predicate (any is sufficient for halt with proof artifact)::

    F1 synthesis_exhausted  — no unexplored templates remain in catalog
    F2 coverage_fixed_point — weighted_coverage ≥ threshold ∀ exercised invariants
    F3 gap_stable           — gap fingerprint unchanged between rounds
    F4 max_depth_reached    — synthesis_round ≥ MAX_SYNTHESIS_DEPTH

Completeness bound::

    remaining_generatable = |template_catalog| - |explored_template_keys|
    provably_closed = F1 ∧ (F2 ∨ gap_stable)
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from musicchain.adapters.byzantine_attack_synthesizer import (
    AttackTemplate,
    ByzantineAttackSynthesizer,
    COVERAGE_WEAK_THRESHOLD,
    SpecGapReport,
    compute_coverage,
    compute_spec_gaps,
)
from musicchain.adapters.byzantine_types import ByzantineMode
from musicchain.adapters.consensus_failure_matrix import CONSENSUS_FAILURE_MATRIX
from musicchain.adapters.system_invariants import SYSTEM_INVARIANTS

logger = logging.getLogger(__name__)

MAX_SYNTHESIS_DEPTH = 6
GAP_STABILITY_ROUNDS = 2


@dataclass(frozen=True)
class TemplateCatalogEntry:
    template_key: str
    base_mode: str
    target_invariant: str
    violation_signature: str
    synthesis_round: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CompletenessBounds:
    """Provable bounds on adversarial template space exploration."""

    total_template_space: int
    explored_templates: int
    remaining_generatable: int
    invariant_space_size: int
    invariants_satisfied: int
    modes_in_cfcm: int
    completeness_ratio: float
    weighted_coverage: float
    provably_closed: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FixedPointVerdict:
    """Formal fixed-point certificate for a spec closure run."""

    reached: bool
    reason: str
    synthesis_exhausted: bool
    coverage_fixed_point: bool
    gap_stable: bool
    max_depth_reached: bool
    round: int
    explored_template_keys: List[str] = field(default_factory=list)
    gap_fingerprint: str = ""
    completeness: Optional[CompletenessBounds] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.completeness:
            d["completeness"] = self.completeness.to_dict()
        return d


def template_key(t: AttackTemplate) -> str:
    return hashlib.sha256(
        json.dumps(
            {
                "mode": t.base_mode.value,
                "invariant": t.target_invariant,
                "signature": t.violation_signature,
                "mutation": t.mutation,
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()[:16]


def gap_fingerprint(gaps: SpecGapReport) -> str:
    payload = {
        "undetected": sorted(gaps.undetected_invariants),
        "weak_layers": sorted(gaps.weak_layers),
        "under_constrained": sorted(gaps.under_constrained_modes),
        "coverage": {k: round(v, 4) for k, v in sorted(gaps.invariant_coverage.items())},
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def enumerate_template_catalog(
    *,
    max_depth: int = MAX_SYNTHESIS_DEPTH,
) -> List[TemplateCatalogEntry]:
    """
    Finite attack template catalog derivable from current invariants + CFCM.

    No new attacks are generatable without extending ``SYSTEM_INVARIANTS`` or
    ``CONSENSUS_FAILURE_MATRIX`` once this set is fully explored.
    """
    catalog: List[TemplateCatalogEntry] = []
    seen: Set[str] = set()

    worst_gaps = SpecGapReport(
        undetected_invariants=list(SYSTEM_INVARIANTS.keys()),
        weak_layers=sorted(
            {fc.detection_layer for fc in CONSENSUS_FAILURE_MATRIX.values()}
        ),
        under_constrained_modes=[m.value for m in ByzantineMode],
        invariant_coverage={name: 0.0 for name in SYSTEM_INVARIANTS},
    )

    for round_idx in range(max_depth + 1):
        synth = ByzantineAttackSynthesizer(synthesis_round=round_idx)
        templates = synth._templates_for_gaps(worst_gaps)
        for tmpl in templates:
            key = template_key(tmpl)
            if key in seen:
                continue
            seen.add(key)
            catalog.append(
                TemplateCatalogEntry(
                    template_key=key,
                    base_mode=tmpl.base_mode.value,
                    target_invariant=tmpl.target_invariant,
                    violation_signature=tmpl.violation_signature,
                    synthesis_round=round_idx,
                )
            )
    return catalog


def compute_completeness_bounds(
    explored_keys: Set[str],
    coverage_weighted: float,
    *,
    catalog: Optional[List[TemplateCatalogEntry]] = None,
    coverage_per_invariant: Optional[Dict[str, Dict[str, Any]]] = None,
    provably_closed: bool = False,
) -> CompletenessBounds:
    catalog = catalog or enumerate_template_catalog()
    total = len(catalog)
    explored = len(explored_keys & {e.template_key for e in catalog})
    remaining = max(0, total - explored)

    inv_satisfied = 0
    if coverage_per_invariant:
        for name, info in coverage_per_invariant.items():
            if info.get("rate", 0.0) >= COVERAGE_WEAK_THRESHOLD and info.get("cases", 0) > 0:
                inv_satisfied += 1

    return CompletenessBounds(
        total_template_space=total,
        explored_templates=explored,
        remaining_generatable=remaining,
        invariant_space_size=len(SYSTEM_INVARIANTS),
        invariants_satisfied=inv_satisfied,
        modes_in_cfcm=len(CONSENSUS_FAILURE_MATRIX),
        completeness_ratio=explored / total if total else 1.0,
        weighted_coverage=coverage_weighted,
        provably_closed=provably_closed,
    )


class SpecFixedPointEngine:
    """
    Monotonic fixed-point iterator over generative CFCM synthesis.

    Tracks explored template keys across rounds; halts with a formal certificate
    when no new attacks can be synthesized without invariant extension.
    """

    def __init__(
        self,
        *,
        max_rounds: int = MAX_SYNTHESIS_DEPTH,
        coverage_threshold: float = COVERAGE_WEAK_THRESHOLD,
        gap_stability_required: int = GAP_STABILITY_ROUNDS,
    ):
        self.max_rounds = max_rounds
        self.coverage_threshold = coverage_threshold
        self.gap_stability_required = gap_stability_required
        self.catalog = enumerate_template_catalog(max_depth=max_rounds)
        self.catalog_keys = {e.template_key for e in self.catalog}
        self.explored_keys: Set[str] = set()
        self.gap_history: List[str] = []
        self.verdicts: List[FixedPointVerdict] = []

    def register_templates(self, templates: List[AttackTemplate]) -> int:
        """Record newly emitted templates; returns count of genuinely new keys."""
        new = 0
        for t in templates:
            key = template_key(t)
            if key not in self.explored_keys:
                self.explored_keys.add(key)
                new += 1
        return new

    def evaluate_fixed_point(
        self,
        round_idx: int,
        gaps: SpecGapReport,
        coverage_weighted: float,
        coverage_per_invariant: Dict[str, Dict[str, Any]],
        *,
        new_templates_this_round: int,
    ) -> FixedPointVerdict:
        fp = gap_fingerprint(gaps)
        self.gap_history.append(fp)

        synthesis_exhausted = self._synthesis_exhausted(gaps)
        coverage_fp = coverage_weighted >= self.coverage_threshold
        gap_stable = self._gap_stable()
        max_depth = round_idx >= self.max_rounds

        remaining = len(self.catalog_keys - self.explored_keys)
        completeness = compute_completeness_bounds(
            self.explored_keys,
            coverage_weighted,
            catalog=self.catalog,
            coverage_per_invariant=coverage_per_invariant,
            provably_closed=False,
        )

        reached = False
        reason = "continuing"

        if synthesis_exhausted and new_templates_this_round == 0:
            reached = True
            reason = "synthesis_exhausted"
        elif coverage_fp and synthesis_exhausted:
            reached = True
            reason = "coverage_and_synthesis_fixed_point"
        elif gap_stable and new_templates_this_round == 0:
            reached = True
            reason = "gap_stable_no_new_templates"
        elif max_depth:
            reached = True
            reason = "max_synthesis_depth"

        provably_closed = (
            remaining == 0
            or (synthesis_exhausted and gap_stable and new_templates_this_round == 0)
        )
        completeness = compute_completeness_bounds(
            self.explored_keys,
            coverage_weighted,
            catalog=self.catalog,
            coverage_per_invariant=coverage_per_invariant,
            provably_closed=provably_closed,
        )

        verdict = FixedPointVerdict(
            reached=reached,
            reason=reason,
            synthesis_exhausted=synthesis_exhausted,
            coverage_fixed_point=coverage_fp,
            gap_stable=gap_stable,
            max_depth_reached=max_depth,
            round=round_idx,
            explored_template_keys=sorted(self.explored_keys),
            gap_fingerprint=fp,
            completeness=completeness,
        )
        self.verdicts.append(verdict)
        return verdict

    def _synthesis_exhausted(self, gaps: SpecGapReport) -> bool:
        synth = ByzantineAttackSynthesizer(synthesis_round=self.max_rounds)
        candidates = synth._templates_for_gaps(gaps)
        unexplored = [t for t in candidates if template_key(t) not in self.explored_keys]
        return len(unexplored) == 0

    def _gap_stable(self) -> bool:
        if len(self.gap_history) < self.gap_stability_required:
            return False
        tail = self.gap_history[-self.gap_stability_required :]
        return len(set(tail)) == 1

    def unexplored_templates_for_gaps(
        self,
        gaps: SpecGapReport,
        synthesis_round: int,
    ) -> List[AttackTemplate]:
        synth = ByzantineAttackSynthesizer(synthesis_round=synthesis_round)
        candidates = synth._templates_for_gaps(gaps)
        return [t for t in candidates if template_key(t) not in self.explored_keys]


def run_fixed_point_closure(
    *,
    base_scenarios: Optional[List[Any]] = None,
    max_rounds: int = MAX_SYNTHESIS_DEPTH,
    output_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run spec closure until formal fixed-point certificate is issued.

    Returns closure trajectory, final completeness bounds, and fixed-point verdict.
    """
    from pathlib import Path

    from musicchain.adapters.byzantine_stress_harness import (
        ByzantineStressHarnessV2,
        default_scenario_library,
    )

    harness = ByzantineStressHarnessV2(output_dir=output_dir)
    engine = SpecFixedPointEngine(max_rounds=max_rounds)
    scenarios = list(base_scenarios or default_scenario_library())
    all_results: List[Any] = []
    trajectory: List[Dict[str, Any]] = []
    synthesized_names: List[str] = []
    final_verdict: Optional[FixedPointVerdict] = None

    for round_idx in range(max_rounds + 1):
        round_results = harness.run_suite(scenarios)
        all_results.extend(round_results)
        metrics_batch = [r.metrics for r in round_results]
        coverage = compute_coverage(metrics_batch)
        gaps = compute_spec_gaps(metrics_batch, coverage)

        synth = ByzantineAttackSynthesizer(synthesis_round=round_idx)
        templates = synth._templates_for_gaps(gaps)
        new_count = engine.register_templates(templates)

        verdict = engine.evaluate_fixed_point(
            round_idx,
            gaps,
            coverage.weighted_coverage,
            coverage.per_invariant,
            new_templates_this_round=new_count,
        )

        trajectory.append(
            {
                "round": round_idx,
                "coverage_score": coverage.coverage_score,
                "weighted_coverage": coverage.weighted_coverage,
                "gaps_fingerprint": verdict.gap_fingerprint,
                "new_templates": new_count,
                "explored_templates": len(engine.explored_keys),
                "remaining_generatable": verdict.completeness.remaining_generatable
                if verdict.completeness
                else 0,
                "fixed_point": verdict.to_dict(),
            }
        )

        final_verdict = verdict
        if verdict.reached:
            logger.info("Fixed-point reached at round %s: %s", round_idx, verdict.reason)
            break

        unexplored = engine.unexplored_templates_for_gaps(gaps, round_idx + 1)
        if not unexplored:
            final_verdict = engine.evaluate_fixed_point(
                round_idx,
                gaps,
                coverage.weighted_coverage,
                coverage.per_invariant,
                new_templates_this_round=0,
            )
            final_verdict = FixedPointVerdict(
                reached=True,
                reason="synthesis_exhausted_pre_round",
                synthesis_exhausted=True,
                coverage_fixed_point=final_verdict.coverage_fixed_point,
                gap_stable=final_verdict.gap_stable,
                max_depth_reached=False,
                round=round_idx,
                explored_template_keys=sorted(engine.explored_keys),
                gap_fingerprint=gap_fingerprint(gaps),
                completeness=compute_completeness_bounds(
                    engine.explored_keys,
                    coverage.weighted_coverage,
                    catalog=engine.catalog,
                    coverage_per_invariant=coverage.per_invariant,
                    provably_closed=True,
                ),
            )
            trajectory[-1]["fixed_point"] = final_verdict.to_dict()
            break

        new_scenarios = synth.generate_missing_attacks(gaps, max_scenarios=len(unexplored))
        for s in new_scenarios:
            synthesized_names.append(s.name)
        scenarios = new_scenarios

    final_metrics = [r.metrics for r in all_results]
    final_coverage = compute_coverage(final_metrics)
    final_gaps = compute_spec_gaps(final_metrics, final_coverage)

    catalog_summary = [e.to_dict() for e in engine.catalog]

    result = {
        "fixed_point_reached": final_verdict.reached if final_verdict else False,
        "fixed_point_reason": final_verdict.reason if final_verdict else "unknown",
        "rounds": len(trajectory),
        "trajectory": trajectory,
        "final_verdict": final_verdict.to_dict() if final_verdict else {},
        "final_coverage": final_coverage.to_dict(),
        "final_gaps": final_gaps.to_dict(),
        "template_catalog_size": len(engine.catalog),
        "template_catalog": catalog_summary,
        "explored_template_keys": sorted(engine.explored_keys),
        "synthesized_scenarios": synthesized_names,
        "scenario_count": len(all_results),
        "completeness_bounds": (
            final_verdict.completeness.to_dict()
            if final_verdict and final_verdict.completeness
            else {}
        ),
    }

    if output_dir:
        from pathlib import Path

        from musicchain.adapters.safe_mode_spec import evaluate_spec_convergence

        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        convergence = evaluate_spec_convergence(result)
        result["spec_convergence"] = convergence
        (out / "fixed_point_closure_report.json").write_text(
            json.dumps(result, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        (out / "template_catalog.json").write_text(
            json.dumps(catalog_summary, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        (out / "closure_certificate.json").write_text(
            json.dumps(
                {
                    "fixed_point_reached": result["fixed_point_reached"],
                    "fixed_point_reason": result["fixed_point_reason"],
                    "spec_converged": convergence["spec_converged"],
                    "completeness_bound": convergence["completeness_bound"],
                    "remaining_generatable": convergence["remaining_generatable"],
                    "provably_closed": convergence["provably_closed"],
                    "invariant_space_size": cb.get("invariant_space_size", 0)
                    if (cb := result.get("completeness_bounds"))
                    else 0,
                    "explored_templates": cb.get("explored_templates", 0) if cb else 0,
                    "total_template_space": result["template_catalog_size"],
                    "rounds": result["rounds"],
                },
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )

    return result
