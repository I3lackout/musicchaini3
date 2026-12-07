(() => {
    const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
    const format = (value) => number.format(value);

    async function readSnapshot(panel) {
        if (panel.dataset.xpSnapshot) return JSON.parse(panel.dataset.xpSnapshot);
        const response = await fetch(panel.dataset.membershipXp, { cache: 'no-store' });
        if (!response.ok) throw new Error('XP preview request failed');
        return response.json();
    }

    function renderActivity(panel, activity, pilot, rows) {
        const stage = pilot.next_tier ? `${pilot.current_tier} → ${pilot.next_tier}` : pilot.current_tier;
        if (!pilot.next_tier) return `${stage} · highest membership tier reached`;
        if (!activity) return `${stage} · activity XP target pending`;
        if (activity.status === 'missing_tier_start') return `${stage} · stage start date unavailable`;
        const savedTierOnly = activity.status === 'saved_tier_only';
        if (activity.status !== 'available' && !savedTierOnly) return `${stage} · activity XP temporarily unavailable`;

        const progress = panel.querySelector('progress');
        progress.max = activity.target_xp;
        progress.value = activity.activity_xp;
        const meter = panel.querySelector('.premium-xp-progress');
        meter.style.setProperty('--xp-progress', `${100 * progress.position}%`);
        meter.hidden = false;

        rows.push(
            ['Listening', `${format(activity.listening_xp)} XP · ${format(activity.listening_seconds / 3600)} hours · ${format(activity.listening_commits)} commits`],
            ['Interactions', `${format(activity.interaction_xp)} XP`],
            ['Thermal bonus', `+${format(activity.thermal_xp)} XP · prior field pressure saved for ${activity.listening_commits_with_prior_pressure} of ${activity.listening_commits} commits`],
        );
        if (activity.xp_by_thermal_state && typeof activity.xp_by_thermal_state === 'object') {
            const stateOrder = [
                ['hot', '🔥 Hot'],
                ['emerging', '📈 Rising'],
                ['neutral', '⚖️ Balanced'],
                ['cold', '❄️ Cold'],
                ['frozen', '🧊 Frozen'],
            ];
            const parts = stateOrder
                .map(([key, label]) => [label, Number(activity.xp_by_thermal_state[key] || 0)])
                .filter(([, val]) => val > 0)
                .map(([label, val]) => `${label} ${format(val)} XP`);
            if (parts.length) {
                rows.push(['Thermo-State XP mix', parts.join(' · ')]);
            }
        }
        if (activity.listening_week_required) {
            rows.push(['Listening qualification', `${activity.listening_week_qualified ? 'Met' : 'Pending'} · 3 UTC days with 4 hours each within 7 days`]);
        }
        const coverage = savedTierOnly ? ' · activity with saved tier' : '';
        return `${stage} · ${format(activity.activity_xp)} / ${format(activity.target_xp)} activity XP${coverage}`;
    }

    function renderPilot(pilot, rows) {
        if (!pilot.next_tier) return;
        const cap = pilot.cap_xp == null
            ? `${format(pilot.max_percent)}% of the stage target`
            : `${format(pilot.cap_xp)} XP (${format(pilot.max_percent)}% of the stage target, rounded down)`;
        rows.push(['Test Pilot bonus cap', cap]);

        if (pilot.preview_status === 'available') {
            rows.push(
                ['Reviewed Test Pilot contributions', `${format(pilot.reviewed_issue_count)} accepted or implemented · ${format(pilot.reviewed_issue_xp)} XP before cap`],
                ['Test Pilot bonus preview', `+${format(pilot.preview_xp)} XP`],
            );
        } else if (pilot.preview_status === 'missing_tier_start') {
            rows.push(['Test Pilot bonus preview', 'Stage start date unavailable']);
        } else if (pilot.preview_status === 'unavailable') {
            rows.push(['Test Pilot bonus preview', 'Temporarily unavailable']);
        }
    }

    async function loadPreview(panel) {
        if (panel.dataset.xpInitialized) return;
        panel.dataset.xpInitialized = 'true';
        const status = panel.querySelector('[role="status"]');
        try {
            const data = await readSnapshot(panel);
            if (!data.available || !data.test_pilot_bonus) {
                status.textContent = 'Your XP preview is temporarily unavailable.';
                return;
            }

            const stage = panel.querySelector('[data-xp-stage]');
            const pilot = data.test_pilot_bonus;
            for (const tier of [pilot.current_tier, pilot.next_tier].filter(Boolean)) {
                if (stage.childElementCount) stage.append(' → ');
                const badge = document.createElement('span');
                badge.className = 'premium-xp-tier';
                badge.dataset.tier = tier.toLowerCase();
                badge.textContent = tier;
                stage.append(badge);
            }
            stage.hidden = stage.childElementCount === 0;

            const rows = [];
            status.textContent = renderActivity(panel, data.activity_preview, data.test_pilot_bonus, rows);
            renderPilot(data.test_pilot_bonus, rows);
            if (data.next_tier_benefits && data.next_tier_benefits.current) {
                const cur = data.next_tier_benefits.current;
                const nxt = data.next_tier_benefits.next;
                if (nxt) {
                    rows.push([
                        `Next tier benefits (${data.next_tier_benefits.next_tier})`,
                        `💎 McCC ${format(cur.mccc_gain)}× → ${format(nxt.mccc_gain)}× · ⛽ FUEL ${format(cur.fuel_gain)}× → ${format(nxt.fuel_gain)}× (-${nxt.fuel_cost_discount_pct}% cost) · 🛢️ GAS ${format(cur.gas_gain)}× → ${format(nxt.gas_gain)}× (-${nxt.gas_cost_discount_pct}% cost) · ⚡ PIA/TIA ${format(nxt.pia_tia_mult)}×`,
                    ]);
                }
                if (data.next_tier_benefits.trust_protection && data.next_tier_benefits.trust_protection.active) {
                    rows.push([
                        'Trust-Score protection',
                        data.next_tier_benefits.trust_protection.summary,
                    ]);
                }
            }
            const details = panel.querySelector('dl');
            for (const [label, value] of rows) {
                const term = document.createElement('dt');
                const description = document.createElement('dd');
                term.textContent = label;
                description.textContent = value;
                details.append(term, description);
            }
            details.hidden = rows.length === 0;
        } catch {
            status.textContent = 'Your XP preview is temporarily unavailable.';
        }
    }

    document.querySelectorAll('[data-membership-xp]').forEach(loadPreview);
})();
