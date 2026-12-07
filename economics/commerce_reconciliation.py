"""V0.3 local selection/sensitivity model. No checkout imports or activation path."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from .membership_benefits import DISCOUNT_BPS, preview_commerce
from .pricing import MEMBERSHIP_DISCOUNT_BPS, quote_price


@dataclass(frozen=True)
class Candidate:
    policy_id: str
    source: str
    discount_bps: int
    exclusive_group: str
    priority: int = 0
    category: str = "commerce_discount"
    version: int = 1


def simulate_selection(base_minor: int, candidates: tuple[Candidate, ...], *,
                       cap_bps: int = 4000, floor_minor: int = 1) -> dict:
    """Highest benefit within each exclusive group, multiply across groups.

    This function is simulation-only: approving sources and combinations is an
    integration gate, not inferred from candidates. Never pass reward quantities.
    """
    if type(base_minor) is not int or base_minor < 1:
        raise ValueError("positive integer base required")
    if type(floor_minor) is not int or not 1 <= floor_minor <= base_minor:
        raise ValueError("floor must be positive and no higher than base")
    if type(cap_bps) is not int or not 0 <= cap_bps < 10000:
        raise ValueError("invalid aggregate cap")
    groups = {}
    seen = set()
    for c in candidates:
        if not c.policy_id or not c.source or not c.exclusive_group:
            raise ValueError("explicit policy, source and group required")
        if c.policy_id in seen:
            raise ValueError("duplicate policy")
        seen.add(c.policy_id)
        if c.category != "commerce_discount":
            raise ValueError("economic reward domain excluded")
        if type(c.discount_bps) is not int or not 0 <= c.discount_bps < 10000:
            raise ValueError("invalid discount")
        if type(c.priority) is not int or type(c.version) is not int or c.version < 1:
            raise ValueError("invalid priority or version")
        # Same source cannot bypass exclusivity by claiming another group.
        if any(p.source == c.source and p.exclusive_group != c.exclusive_group for p in candidates):
            raise ValueError("source assigned to conflicting groups")
        old = groups.get(c.exclusive_group)
        key = lambda x: (-x.discount_bps, -x.priority, x.policy_id, x.version)
        if old is None or key(c) < key(old):
            groups[c.exclusive_group] = c
    selected = sorted(groups.values(), key=lambda c: (-c.priority, c.policy_id, c.version))
    factor = Fraction(1)
    for c in selected:
        factor *= Fraction(10000 - c.discount_bps, 10000)
    factor = max(factor, Fraction(10000 - cap_bps, 10000))
    value = base_minor * factor
    rounded = (value.numerator * 2 + value.denominator) // (2 * value.denominator)
    amount = max(floor_minor, rounded)
    return {"mode": "simulation", "activated": False, "usable_for_checkout": False,
            "selected_policies": [c.policy_id for c in selected],
            "base_minor": base_minor, "amount_minor": amount,
            "savings_minor": base_minor - amount, "cap_bps": cap_bps, "floor_minor": floor_minor}


def reconciliation_scenarios():
    rows = []
    for base in (313, 1498, 3113, 3999, 10313):
        for rank, proposed_bps in DISCOUNT_BPS.items():
            legacy_bps = MEMBERSHIP_DISCOUNT_BPS.get(rank, 0)
            legacy = Candidate("legacy-membership", "earned_membership", legacy_bps, "membership")
            proposed = Candidate("membership-commerce-v0.1-r3", "earned_membership", proposed_bps, "membership")
            cases = []
            for score in (0.0, 0.5, 1.0):
                q = quote_price(base, membership_tier=rank, activity_score=score)
                cases.append((f"legacy-tfe-{int(score * 20)}pct", q["amount_minor"], [], 1))
            proposed_q = preview_commerce(base, sku="illustrative", membership_rank=rank,
                                         eligible=True, allowed_platforms=("web",), simulate=True)
            cases.append(("proposed-only", proposed_q["amount_minor"], [proposed.policy_id], 1))
            exclusive = simulate_selection(base, (legacy, proposed))
            cases.append(("exclusive-membership", exclusive["amount_minor"], exclusive["selected_policies"], 1))
            # Entirely hypothetical; no earned membership double stacking.
            future = (legacy, proposed,
                      Candidate("tfe-illustrative-20", "tfe", 2000, "participation"),
                      Candidate("loyalty-illustrative-3", "loyalty", 300, "loyalty"),
                      Candidate("event-illustrative-1.3", "eventchain", 130, "event"))
            stacked = simulate_selection(base, future)
            cases.append(("hypothetical-future", stacked["amount_minor"], stacked["selected_policies"], 1))
            floor = (base * 9000 + 5000) // 10000
            floored = simulate_selection(base, future, floor_minor=floor)
            cases.append(("hypothetical-future-floor90", floored["amount_minor"], floored["selected_policies"], floor))
            for mode, amount, policies, floor_minor in cases:
                fee = (amount * 300 + 5000) // 10000
                rows.append({"rank": rank, "base_minor": base, "scenario": mode,
                             "amount_minor": amount, "savings_minor": base - amount,
                             "selected_policies": policies, "floor_minor": floor_minor,
                             "assumed_processing_fee_minor": fee,
                             "receipt_before_tax_and_costs_minor": amount - fee,
                             "fixed_resource_quantity": 1,
                             "acquisition_cost_minor_per_unit": amount,
                             "resource_units_per_eur": round(100 / amount, 10),
                             "units_per_eur_increase_pct": round((base / amount - 1) * 100, 6),
                             "activated": False})
    return {"mode": "simulation_only", "activated": False,
            "assumptions": ["No resources issued; quantity 1 is a normalized fixed package unit",
                            "3% fee unverified; no taxes, fixed fees or delivery costs",
                            "Legacy uses actual quote_price sequential rounding; new selection rounds once",
                            "Outer maps to legacy Iron fallback, not a verified canonical Outer rank",
                            "40% aggregate cap and 90% floor are hypothetical controls, not sustainable margin proofs"],
            "scenarios": rows, "resource_routes": resource_route_scenarios()}


def resource_route_scenarios():
    """Compare direct EUR versus acquiring fixed pack units then paying resources.

    No resale/redemption is assumed. Bundled PIA/TIA extras are not valued.
    """
    from .commerce_eligibility import ROOT, _literal_assignment
    products = _literal_assignment(ROOT / "economics/catalog.py", "DEFAULT_CATALOG")
    by_sku = {p["sku"]: p for p in products}
    packs = {"mccc": ("mccc-1", 1), "fuel": ("fuel-3", 3), "gas": ("gas-12", 12)}
    rows = []
    for rank in DISCOUNT_BPS:
        for mode in ("legacy-tfe20", "proposed-only"):
            def price(product):
                if mode == "legacy-tfe20":
                    return quote_price(product["base_price_minor"], membership_tier=rank, activity_score=1.0)["amount_minor"]
                return preview_commerce(product["base_price_minor"], sku=product["sku"],
                                        membership_rank=rank, eligible=True,
                                        allowed_platforms=("web",), simulate=True)["amount_minor"]
            for p in products:
                if (not p.get("is_active") or p.get("is_coming_soon")
                        or p["fulfillment_type"] not in {"resources", "upload_entitlement", "storage_entitlement", "boost_entitlement"}):
                    continue  # Compare only products with an implemented direct EUR path.
                for resource, units in p.get("metadata_json", {}).get("resource_prices", {}).items():
                    if resource not in packs:
                        continue
                    pack_sku, quantity = packs[resource]
                    pack_price = price(by_sku[pack_sku])
                    effective = Fraction(pack_price, quantity) * Fraction(str(units))
                    direct = price(p)
                    rows.append({"rank": rank, "scenario": mode, "sku": p["sku"],
                                 "resource": resource, "resource_units_required": units,
                                 "pack_sku": pack_sku, "fixed_pack_resource_quantity": quantity,
                                 "pack_price_minor": pack_price, "direct_eur_minor": direct,
                                 "effective_resource_route_cost_minor": round(float(effective), 6),
                                 "resource_route_cheaper": effective < direct,
                                 "unspent_pack_resources_and_bonus_pia_tia": "not valued; fractional cost assumes eventual use of remaining units",
                                 "activated": False})
    return rows


if __name__ == "__main__":
    import json
    print(json.dumps(reconciliation_scenarios(), indent=2))


def detect_settlement_findings(book):
    """DETECT is read-only and never generates or executes reversals."""
    return book.reconcile()


def propose_compensation(book, original_id, *, reason, evidence_reference):
    """PROPOSE binds deterministic evidence; findings alone never authorize action."""
    import hashlib
    import json
    if reason not in {"owner_requested_refund", "verified_chargeback"} or not evidence_reference:
        raise ValueError("Independent owner reason and evidence required")
    if book.reconcile()["status"] != "PASS":
        raise ValueError("Unreconciled evidence requires investigation, not automatic compensation")
    fingerprint=book.fingerprint(original_id)
    kind="refund" if reason=="owner_requested_refund" else "chargeback"
    identity=hashlib.sha256(json.dumps([original_id,fingerprint,kind,evidence_reference],separators=(',',':')).encode()).hexdigest()
    return {"id":identity,"original_id":original_id,"kind":kind,"fingerprint":fingerprint,
            "evidence_reference":evidence_reference,"reason":reason,"commercially_active":False}


def execute_compensation_proposal(book, proposal, *, authorization=None, fail_after_leg=None):
    """EXECUTE remains disabled unless explicitly enabled on a disposable lab book."""
    import hashlib
    import json
    from .settlement_journal_prototype import JournalError
    expected_kind={"owner_requested_refund":"refund","verified_chargeback":"chargeback"}.get(proposal.get("reason"))
    identity=hashlib.sha256(json.dumps([proposal.get("original_id"),proposal.get("fingerprint"),proposal.get("kind"),proposal.get("evidence_reference")],separators=(',',':')).encode()).hexdigest()
    if proposal.get("id")!=identity or proposal.get("kind")!=expected_kind or proposal.get("commercially_active") is not False:
        raise JournalError("tampered or stale proposal identity")
    return book.compensate(proposal["original_id"],kind=proposal["kind"],request_id=proposal["id"],
                           expected_fingerprint=proposal["fingerprint"],authorization=authorization,fail_after_leg=fail_after_leg)
