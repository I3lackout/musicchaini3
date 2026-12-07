"""Provider-independent TV+ test entitlements and candidate simulations only."""
from dataclasses import dataclass
from datetime import datetime
from .membership_benefits import DISCOUNT_BPS
from .commerce_reconciliation import Candidate, simulate_selection

ACCESS_FEATURES = frozenset({'tv_plus_ad_free','tv_plus_remote','tv_plus_smartclick','tv_plus_personalized_visuals'})
DEFERRED_ECONOMIC_POLICIES = (
    {'id':'tv-plus-eur-commerce-research','category':'commerce_discount','basis_points':300,'activated':False},
    {'id':'tv-plus-interaction-research','category':'interaction_reward','basis_points':300,'activated':False},
    {'id':'tv-plus-listening-creator-research','category':'listening_or_creator_reward','basis_points':223,'activated':False},
)


@dataclass(frozen=True)
class TestPremiumEntitlement:
    __test__ = False
    user_id: int
    starts_at: datetime
    paid_through: datetime
    test_source_reference: str
    state: str = 'pending'
    revoked: bool = False

    def permits(self,user_id,feature,now):
        if any(t.tzinfo is None for t in (self.starts_at,self.paid_through,now)):
            return False
        return (self.test_source_reference.startswith('test:') and self.state=='test_active'
                and not self.revoked and self.user_id==user_id and feature in ACCESS_FEATURES
                and self.starts_at<=now<self.paid_through)


def simulate_tv_plus_commerce(rank,*,base_minor=313,hypothetical_premium_stacking=False):
    if rank not in DISCOUNT_BPS: raise ValueError('Unknown candidate membership rank')
    candidates=[Candidate('membership-commerce-v0.1-r3','earned_membership',DISCOUNT_BPS[rank],'membership')]
    if hypothetical_premium_stacking:
        candidates.append(Candidate('tv-plus-eur-commerce-research','purchased_tv_plus',300,'premium_commerce'))
    return {**simulate_selection(base_minor,tuple(candidates)), 'candidate_base_monthly_eur_minor':313,
            'paid_entitlement_activated':False,'reward_policies_activated':False,
            'hypothetical_stacking':hypothetical_premium_stacking}
