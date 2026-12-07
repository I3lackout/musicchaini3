(() => {
    const card = document.querySelector('[data-profile-membership]');
    if (!card) return;

    const library = document.querySelector('.profile-library-xp');
    const format = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
    const status = card.querySelector('[data-profile-xp-status]');
    const details = card.querySelector('[data-profile-xp-details]');
    const totalEl = card.querySelector('[data-profile-xp-total]');
    const targetEl = card.querySelector('[data-profile-xp-target]');
    const meter = card.querySelector('[data-profile-xp-meter]');
    const bonus = card.querySelector('[data-profile-xp-bonus]');
    const checks = card.querySelector('[data-profile-xp-checks]');
    const economicsEl = card.querySelector('[data-profile-economics]');
    const visBadge = card.querySelector('[data-profile-visibility-badge]');
    const chartsMount = document.querySelector('[data-profile-mxp-charts]');
    const libraryStatus = library ? library.querySelector('[data-library-xp-status]') : null;
    const libraryValues = library ? library.querySelector('[data-library-xp-values]') : null;
    let lastChartPayload = null;

    const ROLE_LABELS = {
        owner: 'Owner view',
        activist: '🎧 Visible to Activists',
        contributor: '🤝 Visible to Contributors',
        creator: '🎨 Visible to Creators',
    };

    function addCheck(list, name, complete) {
        const item = document.createElement('li');
        item.dataset.complete = String(Boolean(complete));
        item.textContent = `${name} · ${complete ? 'Complete' : 'Pending'}`;
        list.append(item);
    }

    function addEconPill(container, label, value) {
        const item = document.createElement('div');
        item.className = 'profile-membership__econ-item';
        const dt = document.createElement('span');
        dt.className = 'profile-membership__econ-label';
        dt.textContent = label;
        const dd = document.createElement('strong');
        dd.className = 'profile-membership__econ-value';
        dd.textContent = value;
        item.append(dt, dd);
        container.append(item);
    }

    function resetSections() {
        if (details) details.hidden = true;
        if (totalEl) totalEl.textContent = '';
        if (targetEl) targetEl.textContent = '';
        if (bonus) {
            bonus.textContent = '';
            bonus.hidden = true;
        }
        if (checks) checks.replaceChildren();
        if (economicsEl) {
            economicsEl.replaceChildren();
            economicsEl.hidden = true;
        }
        if (chartsMount) {
            chartsMount.replaceChildren();
            chartsMount.hidden = true;
        }
        if (libraryValues) libraryValues.hidden = true;
    }

    function setupHiDpiCanvas(canvas, cssHeight) {
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const width = Math.max(240, canvas.clientWidth || canvas.parentElement?.clientWidth || 300);
        const height = cssHeight || 185;
        canvas.width = Math.round(width * dpr);
        canvas.height = Math.round(height * dpr);
        canvas.style.height = `${height}px`;
        const ctx = canvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, width, height);
        return { ctx, width, height };
    }

    function makeChartCard(title, subtitle) {
        const box = document.createElement('article');
        box.className = 'profile-mxp-card';
        const h = document.createElement('h5');
        h.className = 'profile-mxp-card__title';
        h.textContent = title;
        const p = document.createElement('p');
        p.className = 'profile-mxp-card__sub';
        p.textContent = subtitle;
        const canvas = document.createElement('canvas');
        canvas.className = 'profile-mxp-canvas';
        canvas.setAttribute('role', 'img');
        canvas.setAttribute('aria-label', title);
        const meta = document.createElement('div');
        meta.className = 'profile-mxp-meta';
        box.append(h, p, canvas, meta);
        return { box, canvas, meta };
    }

    function addPill(meta, text) {
        const span = document.createElement('span');
        span.className = 'profile-mxp-pill';
        span.textContent = text;
        meta.appendChild(span);
    }

    function drawRingChart(canvas, pct, centerTop, centerSub, accentColor) {
        const { ctx, width, height } = setupHiDpiCanvas(canvas, 185);
        const cx = width / 2;
        const cy = height / 2;
        const radius = Math.min(width, height) * 0.34;
        const clamped = Math.max(0, Math.min(100, Number(pct) || 0));

        ctx.lineWidth = 14;
        ctx.lineCap = 'round';
        ctx.strokeStyle = '#252a30';
        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.stroke();

        if (clamped > 0) {
            const start = -Math.PI / 2;
            const end = start + (Math.PI * 2 * (clamped / 100));
            ctx.strokeStyle = accentColor || '#ff9b45';
            ctx.beginPath();
            ctx.arc(cx, cy, radius, start, end);
            ctx.stroke();
        }

        ctx.textAlign = 'center';
        ctx.fillStyle = '#f5f2ee';
        ctx.font = '700 20px system-ui, sans-serif';
        ctx.fillText(centerTop, cx, cy + 4);
        ctx.fillStyle = '#9aa3ad';
        ctx.font = '11px system-ui, sans-serif';
        ctx.fillText(centerSub, cx, cy + 22);
    }

    function drawHorizontalBars(canvas, rows, suffix) {
        const height = Math.max(155, rows.length * 38 + 20);
        const { ctx, width } = setupHiDpiCanvas(canvas, height);
        const maxVal = Math.max(1, ...rows.map((r) => Number(r.value) || 0));
        const padL = 10;
        const padR = 10;
        const rowH = (height - 16) / Math.max(1, rows.length);

        rows.forEach((row, idx) => {
            const y = 8 + idx * rowH;
            const val = Math.max(0, Number(row.value) || 0);
            const barAreaW = Math.max(80, width - padL - padR);
            const barW = val > 0 ? Math.max(4, (val / maxVal) * barAreaW) : 0;

            ctx.fillStyle = '#d3dae2';
            ctx.font = '12px system-ui, sans-serif';
            ctx.textAlign = 'left';
            ctx.fillText(row.label, padL, y + 12);

            ctx.fillStyle = '#f4f1ed';
            ctx.textAlign = 'right';
            ctx.fillText(`${format.format(val)}${suffix || ''}`, width - padR, y + 12);

            ctx.fillStyle = '#22272d';
            ctx.fillRect(padL, y + 18, barAreaW, 10);

            if (barW > 0) {
                ctx.fillStyle = row.color || '#59d5e8';
                ctx.fillRect(padL, y + 18, barW, 10);
            }
        });
    }

    function drawStackedMixChart(canvas, rows) {
        const height = Math.max(150, rows.length * 64 + 16);
        const { ctx, width } = setupHiDpiCanvas(canvas, height);
        const padL = 10;
        const padR = 10;
        const barW = Math.max(100, width - padL - padR);

        rows.forEach((row, idx) => {
            const y = 12 + idx * 64;
            ctx.fillStyle = '#dce2e8';
            ctx.font = '600 12px system-ui, sans-serif';
            ctx.textAlign = 'left';
            ctx.fillText(row.title, padL, y + 12);

            ctx.fillStyle = '#22272d';
            ctx.fillRect(padL, y + 20, barW, 14);

            const total = row.segments.reduce((s, seg) => s + Math.max(0, Number(seg.value) || 0), 0) || 1;
            let cursor = padL;
            row.segments.forEach((seg) => {
                const v = Math.max(0, Number(seg.value) || 0);
                const segW = (v / total) * barW;
                if (segW > 0) {
                    ctx.fillStyle = seg.color;
                    ctx.fillRect(cursor, y + 20, segW, 14);
                    cursor += segW;
                }
            });

            ctx.fillStyle = '#9aa3ad';
            ctx.font = '11px system-ui, sans-serif';
            const legend = row.segments.map((s) => `${s.label} ${format.format(s.value)}%`).join(' · ');
            ctx.fillText(legend, padL, y + 48, barW);
        });
    }

    function renderMembershipXpCharts(data) {
        if (!chartsMount || !data) return;
        const vis = data.visibility || {};
        const upgrade = data.upgrade_check;
        const ap = data.activity_preview;
        const econ = data.public_economics;
        const tp = data.test_pilot_bonus;

        chartsMount.replaceChildren();
        chartsMount.hidden = false;

        const head = document.createElement('div');
        head.className = 'profile-mxp-head';
        const heading = document.createElement('h4');
        heading.textContent = `Membership XP · ${data.current_tier || 'Membership'} stage analytics`;
        const visNote = document.createElement('span');
        visNote.textContent = vis.preview_role
            ? `Preview as ${vis.preview_role}`
            : (!vis.is_owner && ROLE_LABELS[vis.viewer_role])
                ? ROLE_LABELS[vis.viewer_role]
                : 'Audience-filtered membership XP graphs';
        head.append(heading, visNote);
        chartsMount.appendChild(head);

        if (!vis.next_tier && !vis.stage_xp && !vis.public_economics) {
            const locked = document.createElement('p');
            locked.className = 'profile-evolution-note';
            locked.textContent = 'Membership XP graphs are private for your audience tier.';
            chartsMount.appendChild(locked);
            return;
        }

        const grid = document.createElement('div');
        grid.className = 'profile-mxp-grid';
        const drawJobs = [];

        // 1. Next Tier Stage Progress Ring (Level 1+2)
        if ((vis.next_tier || vis.stage_xp) && upgrade) {
            const xp = upgrade.xp_requirement || {};
            const pct = upgrade.next_tier ? (typeof xp.progress_pct === 'number' ? xp.progress_pct : 0) : 100;
            const ringTitle = upgrade.next_tier
                ? `${data.current_tier || ''} → ${upgrade.next_tier} Progress`
                : `${data.current_tier || 'Pearl'} · Top Tier Reached`;
            const ringSub = vis.stage_xp && xp.target_xp
                ? `${format.format(xp.total_xp || 0)} / ${format.format(xp.target_xp)} Stage XP`
                : (upgrade.next_tier ? `Relative stage readiness toward ${upgrade.next_tier}` : 'Maximum stage reached');
            const ringCard = makeChartCard(ringTitle, ringSub);
            if (vis.next_tier) {
                addPill(ringCard.meta, upgrade.eligible ? 'Upgrade eligible' : 'In progress');
            }
            if (vis.stage_xp && xp.target_xp) {
                const rem = Math.max(0, Number(xp.target_xp || 0) - Number(xp.total_xp || 0));
                addPill(ringCard.meta, `${format.format(rem)} XP remaining`);
            }
            grid.appendChild(ringCard.box);
            drawJobs.push(() => drawRingChart(
                ringCard.canvas,
                pct,
                `${format.format(pct)}%`,
                upgrade.next_tier ? `to ${upgrade.next_tier}` : 'Complete',
                '#ff9b45',
            ));
        }

        // 2. Stage XP Sources Breakdown (Level 2)
        if (vis.stage_xp && ap) {
            const tpXp = Number(tp?.preview_xp || upgrade?.xp_requirement?.test_pilot_xp || 0);
            const sourceRows = [
                { label: 'Listening XP', value: Number(ap.listening_xp || 0), color: '#59d5e8' },
                { label: 'Interactions XP', value: Number(ap.interaction_xp || 0), color: '#ff9b45' },
                { label: 'Thermal Field XP', value: Number(ap.thermal_xp || 0), color: '#f77f00' },
                { label: 'Test Pilot Bonus', value: tpXp, color: '#a27bff' },
            ];
            const srcCard = makeChartCard(
                'Membership XP Sources',
                'Contribution by listening, interactions, thermal field blocks & pilot bonus',
            );
            addPill(srcCard.meta, `Activity total: ${format.format(ap.activity_xp || 0)} XP`);
            if (ap.target_xp) addPill(srcCard.meta, `Stage cap: ${format.format(ap.target_xp)} XP`);
            grid.appendChild(srcCard.box);
            drawJobs.push(() => drawHorizontalBars(srcCard.canvas, sourceRows, ' XP'));

            // 3. Thermal Library Blocks XP Distribution (Level 2)
            const thermalMap = ap.xp_by_thermal_state || {};
            const thermalRows = [
                { label: 'Hot', value: Number(thermalMap.hot || 0), color: '#ff8c42' },
                { label: 'Emerging', value: Number(thermalMap.emerging || 0), color: '#9de070' },
                { label: 'Neutral', value: Number(thermalMap.neutral || 0), color: '#c4ccd4' },
                { label: 'Cold', value: Number(thermalMap.cold || 0), color: '#6ba8ff' },
                { label: 'Frozen', value: Number(thermalMap.frozen || 0), color: '#7ee6ff' },
            ];
            if (Number(thermalMap.unclassified || 0) > 0) {
                thermalRows.push({ label: 'Unclassified', value: Number(thermalMap.unclassified || 0), color: '#8b949e' });
            }
            const thermCard = makeChartCard(
                'Thermal Library XP States',
                'Stage activity XP grouped by Library TrackBlock thermal state',
            );
            grid.appendChild(thermCard.box);
            drawJobs.push(() => drawHorizontalBars(thermCard.canvas, thermalRows, ' XP'));
        }

        // 4. Non-Private Economics: XP Mix % & 13d Triad Identity (Level 3)
        if (vis.public_economics && econ) {
            const mix = econ.xp_mix_pct || {};
            const shares = econ.triad_fingerprint?.shares || {};
            const mixRows = [];
            if (mix.listening || mix.interactions || mix.thermal) {
                mixRows.push({
                    title: 'Stage XP Mix (%)',
                    segments: [
                        { label: 'Listen', value: mix.listening || 0, color: '#59d5e8' },
                        { label: 'Interact', value: mix.interactions || 0, color: '#ff9b45' },
                        { label: 'Thermal', value: mix.thermal || 0, color: '#f77f00' },
                    ],
                });
            }
            if (shares.listening || shares.creating || shares.improving) {
                mixRows.push({
                    title: `${econ.triad_fingerprint?.window_days || 13}d Triad Identity (%)`,
                    segments: [
                        { label: 'Listen', value: shares.listening || 0, color: '#59d5e8' },
                        { label: 'Create', value: shares.creating || 0, color: '#9de070' },
                        { label: 'Improve', value: shares.improving || 0, color: '#a27bff' },
                    ],
                });
            }
            if (mixRows.length) {
                const mixCard = makeChartCard(
                    'XP Mix & Triad Proportions',
                    'Non-private share comparison without exposing wallet balances',
                );
                if (econ.stage_listening_hours !== null && econ.stage_listening_hours !== undefined) {
                    addPill(mixCard.meta, `${format.format(econ.stage_listening_hours)} h stage listening`);
                }
                if (typeof econ.evolution_snapshot_count === 'number') {
                    addPill(mixCard.meta, `${econ.evolution_snapshot_count} evolution snapshots`);
                }
                grid.appendChild(mixCard.box);
                drawJobs.push(() => drawStackedMixChart(mixCard.canvas, mixRows));
            }
        }

        if (!grid.children.length) {
            chartsMount.hidden = true;
            return;
        }
        chartsMount.appendChild(grid);
        requestAnimationFrame(() => drawJobs.forEach((fn) => fn()));
    }

    function renderPublicEconomics(econ) {
        if (!economicsEl || !econ) return;
        const items = [];
        const fp = econ.triad_fingerprint || {};
        const shares = fp.shares || {};
        if (shares.listening || shares.creating || shares.improving) {
            items.push([
                `${fp.window_days || 13}d Triad Identity`,
                `🎧 ${shares.listening || 0}% · 🎨 ${shares.creating || 0}% · 🤝 ${shares.improving || 0}%`,
            ]);
        }
        if (econ.stage_listening_hours !== null && econ.stage_listening_hours !== undefined) {
            const commits = econ.stage_listening_commits || 0;
            items.push([
                'Stage Listening',
                `${format.format(econ.stage_listening_hours)} h · ${format.format(commits)} commits`,
            ]);
        }
        const mix = econ.xp_mix_pct || {};
        if (mix.listening || mix.interactions || mix.thermal) {
            items.push([
                'Stage XP Mix',
                `Listen ${mix.listening || 0}% · Interact ${mix.interactions || 0}% · Thermal ${mix.thermal || 0}%`,
            ]);
        }
        const mult = econ.tier_multipliers || {};
        if (mult.mccc_listener || mult.mccc_creator) {
            items.push([
                'Tier Multipliers',
                `McCC ${mult.mccc_listener}x/${mult.mccc_creator}x · Fuel ${mult.fuel}x · Gas ${mult.gas}x`,
            ]);
        }
        if (typeof econ.evolution_snapshot_count === 'number') {
            items.push([
                'Evolution Milestones',
                `${econ.evolution_snapshot_count} verified snapshot${econ.evolution_snapshot_count === 1 ? '' : 's'}`,
            ]);
        }

        if (!items.length) return;
        const heading = document.createElement('p');
        heading.className = 'profile-membership__econ-title';
        heading.textContent = 'Non-private economics';
        const grid = document.createElement('div');
        grid.className = 'profile-membership__econ-grid';
        items.forEach(([label, val]) => addEconPill(grid, label, val));
        economicsEl.append(heading, grid);
        economicsEl.hidden = false;
    }

    function renderLibraryXp(data, showXp) {
        if (!library || !libraryStatus) return;
        if (!showXp) {
            libraryStatus.textContent = "Library Blocks XP is hidden by this member's visibility settings.";
            return;
        }
        const upgrade = data.upgrade_check;
        if (upgrade && !upgrade.next_tier) {
            libraryStatus.textContent = 'Stage activity XP is complete at Pearl.';
            return;
        }
        const breakdown = data.activity_preview?.xp_by_thermal_state;
        if (!breakdown) {
            libraryStatus.textContent = 'Thermal XP breakdown is unavailable.';
            return;
        }
        const savedTierOnly = data.activity_preview?.status === 'saved_tier_only';
        libraryStatus.textContent = savedTierOnly
            ? 'Activity XP with saved tier, grouped by field state'
            : 'Stage activity XP by saved field state';
        library.querySelectorAll('[data-xp-state]').forEach((row) => {
            const value = breakdown[row.dataset.xpState] ?? 0;
            const dd = row.querySelector('dd');
            if (dd) dd.textContent = `${format.format(value)} XP`;
            row.hidden = row.dataset.xpState === 'unclassified' && value === 0;
        });
        if (libraryValues) libraryValues.hidden = false;
    }

    async function loadProgress(previewRole = '') {
        resetSections();
        if (status) status.textContent = 'Loading membership progress…';

        try {
            const baseUrl = card.dataset.profileMembership;
            const url = previewRole
                ? `${baseUrl}${baseUrl.includes('?') ? '&' : '?'}as_role=${encodeURIComponent(previewRole)}`
                : baseUrl;
            const response = await fetch(url, { cache: 'no-store', credentials: 'same-origin' });
            if (!response.ok) throw new Error('Membership progress request failed');
            const data = await response.json();
            if (!data.available) throw new Error('Membership progress unavailable');

            const vis = data.visibility || {
                is_owner: card.dataset.ownProfile === '1',
                viewer_role: 'owner',
                next_tier: true,
                stage_xp: true,
                public_economics: true,
            };

            if (visBadge) {
                if (vis.preview_role) {
                    visBadge.textContent = `Previewing as ${vis.preview_role}`;
                    visBadge.hidden = false;
                } else if (!vis.is_owner && ROLE_LABELS[vis.viewer_role]) {
                    visBadge.textContent = ROLE_LABELS[vis.viewer_role];
                    visBadge.hidden = false;
                } else {
                    visBadge.hidden = true;
                }
            }

            lastChartPayload = data;

            if (!vis.next_tier && !vis.stage_xp && !vis.public_economics) {
                if (status) {
                    status.textContent = vis.preview_role
                        ? `Hidden for ${vis.preview_role}s (Tier badge only).`
                        : 'Tier badge only — detailed progress is private.';
                }
                renderLibraryXp(data, false);
                renderMembershipXpCharts(data);
                return;
            }

            const upgrade = data.upgrade_check;
            if ((vis.next_tier || vis.stage_xp) && upgrade) {
                if (!upgrade.next_tier) {
                    if (status) status.textContent = 'Highest membership tier reached';
                } else {
                    const xp = upgrade.xp_requirement;
                    const apStatus = data.activity_preview?.status || xp?.status;
                    const savedTierOnly = apStatus === 'saved_tier_only';
                    const pct = typeof xp?.progress_pct === 'number' ? xp.progress_pct : null;

                    if (vis.next_tier) {
                        status.textContent = `Progress to ${upgrade.next_tier}${pct !== null ? ` · ${pct}%` : ''}${savedTierOnly ? ' · activity with saved tier' : ''}`;
                    } else {
                        status.textContent = `Current stage activity${savedTierOnly ? ' (saved tier)' : ''}`;
                    }

                    const xpAvailable = xp && (xp.status === 'available' || savedTierOnly);
                    if (xpAvailable && details) {
                        if (vis.stage_xp && xp.total_xp !== undefined && xp.target_xp !== undefined) {
                            if (totalEl) totalEl.textContent = `${format.format(xp.total_xp)} XP`;
                            if (targetEl) targetEl.textContent = `of ${format.format(xp.target_xp)} XP`;
                            if (meter) {
                                meter.max = xp.target_xp || 100;
                                meter.value = xp.total_xp || 0;
                            }
                            if (bonus && xp.test_pilot_xp > 0) {
                                bonus.textContent = `Includes ${format.format(xp.test_pilot_xp)} Test Pilot XP`;
                                bonus.hidden = false;
                            }
                        } else if (vis.next_tier && pct !== null) {
                            if (totalEl) totalEl.textContent = `${pct}%`;
                            if (targetEl) targetEl.textContent = `towards ${upgrade.next_tier}`;
                            if (meter) {
                                meter.max = 100;
                                meter.value = pct;
                            }
                        }

                        if (checks && vis.next_tier) {
                            addCheck(checks, 'Membership path', upgrade.normal_path_eligible);
                            addCheck(checks, 'Stage XP', xp.met);
                            if (xp.listening_week_required) {
                                addCheck(checks, 'Listening week', xp.listening_week_qualified);
                            }
                        }
                        details.hidden = false;
                    } else if (xp && xp.status === 'missing_tier_start' && vis.next_tier) {
                        status.textContent = `Progress to ${upgrade.next_tier} · stage start date unavailable`;
                    }
                }
            } else if (vis.public_economics && status) {
                status.textContent = 'Public non-private economics snapshot';
            }

            if (vis.public_economics && data.public_economics) {
                renderPublicEconomics(data.public_economics);
            }

            renderLibraryXp(data, Boolean(vis.stage_xp));
            renderMembershipXpCharts(data);
        } catch {
            if (status) status.textContent = 'Membership progress is temporarily unavailable.';
            if (libraryStatus) libraryStatus.textContent = 'Thermal XP breakdown is temporarily unavailable.';
        }
    }

    const previewButtons = Array.from(card.querySelectorAll('[data-preview-role]'));
    previewButtons.forEach((btn) => {
        btn.addEventListener('click', () => {
            previewButtons.forEach((b) => b.classList.toggle('is-active', b === btn));
            void loadProgress(btn.dataset.previewRole || '');
        });
    });

    window.addEventListener('resize', () => {
        if (lastChartPayload) renderMembershipXpCharts(lastChartPayload);
    }, { passive: true });
    window.addEventListener('mc:profile-slide-changed', (ev) => {
        if (ev?.detail?.index === 3 && lastChartPayload) {
            renderMembershipXpCharts(lastChartPayload);
        }
    });

    void loadProgress();
})();
