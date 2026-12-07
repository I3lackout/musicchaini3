(function () {
  const shell = document.getElementById('profilePerspectiveShell');
  const track = document.getElementById('profilePerspectiveTrack');
  if (!shell || !track) return;
  const slides = Array.from(track.querySelectorAll('[data-profile-slide]'));
  const nav = Array.from(shell.querySelectorAll('[data-profile-slide-to]'));
  const dots = document.getElementById('profilePerspectiveDots');
  const title = document.getElementById('profilePerspectiveTitle');
  const counter = document.getElementById('profilePerspectiveCount');
  const previous = document.getElementById('profilePerspectivePrevious');
  const next = document.getElementById('profilePerspectiveNext');
  const names = ['Profile','Library Blocks','Track Blocks','Membership Evolution','Track Sub-block I','Track Sub-block II','Track Sub-block III'];

  function move(selector, index) {
    const node = document.querySelector(selector);
    if (node && slides[index] && !slides[index].contains(node)) slides[index].appendChild(node);
  }
  [
    ['.user-profile-hero',0],['.user-profile-balances',0],['.user-profile-stats-grid',0],
    ['.Social-Icons-Wrapper',0],['nav.user-profile-nav',0],['.user-profile-jump',0],
    ['#pinteraction-received-section',0],['.biography',0],['#followers-section',0],
    ['#tracks-section',1],['#trackblocks-section',2],
  ].forEach(([selector,index]) => move(selector, Number(index)));

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  function activate(index, smooth) {
    const active = Math.max(0, Math.min(slides.length - 1, index));
    track.dataset.activeIndex = String(active);
    track.scrollTo({left: active * track.clientWidth, behavior: smooth ? 'smooth' : 'auto'});
    slides.forEach((slide,i) => { slide.classList.toggle('is-active',i===active); slide.setAttribute('aria-hidden',i===active?'false':'true'); });
    nav.forEach((button,i) => button.classList.toggle('is-active',i===active));
    dots?.querySelectorAll('button').forEach((button,i) => button.classList.toggle('is-active',i===active));
    if (title) title.textContent = names[active];
    if (counter) counter.textContent = `${active+1} / ${slides.length}`;
    if (previous) previous.disabled = active===0;
    if (next) next.disabled = active===slides.length-1;
    window.dispatchEvent(new CustomEvent('mc:profile-slide-changed', { detail: { index: active } }));
    requestAnimationFrame(() => { track.style.height = `${slides[active].scrollHeight}px`; });
  }
  slides.forEach((_,i) => {
    const dot = el('button',`profile-perspective-dot${i===0?' is-active':''}`);
    dot.type='button'; dot.setAttribute('aria-label',`Show ${names[i]}`);
    dot.addEventListener('click',()=>activate(i,true)); dots?.appendChild(dot);
  });
  nav.forEach(button => button.addEventListener('click',()=>activate(Number(button.dataset.profileSlideTo),true)));
  previous?.addEventListener('click',()=>activate(Number(track.dataset.activeIndex||0)-1,true));
  next?.addEventListener('click',()=>activate(Number(track.dataset.activeIndex||0)+1,true));
  let scrollFrame=0;
  track.addEventListener('scroll',()=>{
    if(scrollFrame) cancelAnimationFrame(scrollFrame);
    scrollFrame=requestAnimationFrame(()=>{
      const i=Math.max(0,Math.min(slides.length-1,Math.round(track.scrollLeft/Math.max(1,track.clientWidth))));
      track.dataset.activeIndex=String(i);
      nav.forEach((b,n)=>b.classList.toggle('is-active',n===i));
      dots?.querySelectorAll('button').forEach((b,n)=>b.classList.toggle('is-active',n===i));
      slides.forEach((s,n)=>{s.classList.toggle('is-active',n===i);s.setAttribute('aria-hidden',n===i?'false':'true');});
      if(title) title.textContent=names[i];
      if(counter) counter.textContent=`${i+1} / ${slides.length}`;
      if(previous) previous.disabled=i===0;
      if(next) next.disabled=i===slides.length-1;
      track.style.height=`${slides[i].scrollHeight}px`;
    });
  },{passive:true});

  const blocks=Array.from(document.querySelectorAll('#trackblocks-section .user-track-block[id^="trackblock-"]'));
  const charts=document.getElementById('profileTrackChartSubblocks');
  const chronicle=document.getElementById('profileChronicleLinks');
  if(!blocks.length){
    charts?.appendChild(el('div','profile-empty-state','Track chart sub-blocks will appear when this profile has Track Blocks.'));
    chronicle?.appendChild(el('div','profile-empty-state','Chronicle links will appear when this profile has Track Blocks.'));
  }
  blocks.forEach((block,index)=>{
    const match=(block.id||'').match(/trackblock-(\d+)/); const id=match?match[1]:'';
    const heading=block.querySelector('.track-header h3')?.textContent?.trim()||`Track ${id}`;
    const metrics=Array.from(block.querySelectorAll('.code-tb-2')).slice(0,5).map(n=>n.textContent.trim()).filter(Boolean);
    const chart=el('article','profile-subblock-card'); chart.append(el('h4','',`${index+1}. ${heading}`),el('p','',metrics.join(' · ')||'Track activity and chart history'));
    const button=el('button','','Open Track Block'); button.type='button';
    button.addEventListener('click',()=>{activate(2,true);setTimeout(()=>document.getElementById(`trackblock-${id}`)?.scrollIntoView({behavior:'smooth',block:'start'}),300);});
    chart.appendChild(button); charts?.appendChild(chart);
    const card=el('article','profile-subblock-card'); card.append(el('h4','',heading),el('p','','Chronological track activity and Live-313 field history.'));
    const link=el('a','profile-chronicle-link','Open Live-313 Matrix →'); link.href=`/live-313/matrix?track_id=${encodeURIComponent(id)}`; card.appendChild(link); chronicle?.appendChild(card);
  });

  const evolution=document.getElementById('profileEvolutionContent');
  if(evolution){
    if(!shell.dataset.viewerId||shell.dataset.viewerId!==shell.dataset.profileOwner){
      const favouriteBlock=document.getElementById('profileTrackFavouriteAnalytics');
      if(favouriteBlock)favouriteBlock.querySelector('.profile-track-favourites-grid').textContent='Favourite event analytics are private to the profile owner.';
      fetch(`/api/profile/${encodeURIComponent(shell.dataset.profileId)}/performance`,{credentials:'same-origin',headers:{Accept:'application/json'}})
        .then(response=>{if(!response.ok)throw new Error(`Public membership data unavailable (${response.status})`);return response.json();})
        .then(payload=>{
          evolution.replaceChildren();
          evolution.appendChild(el('h4','profile-evolution-section-title',`${payload.profile?.membership_tier||'Membership'} · public evolution summary`));
          const snapCount = Number(payload.creator_snapshot_event_count || 0);
          const legacyCount = Number(payload.creator_events_without_snapshot || 0);
          evolution.appendChild(el('p','profile-evolution-note',`${snapCount} creator-side event snapshots · ${legacyCount} older events without snapshots. This public view shows activity coverage only; private resource amounts remain visible to the profile owner.`));
          const rows=Object.entries(payload.membership_comparison||{});
          if (snapCount + legacyCount > 0 || rows.length) {
            const covCard = el('article', 'profile-mxp-card');
            covCard.appendChild(el('h5', 'profile-mxp-card__title', 'Event Snapshot & Membership History Coverage'));
            covCard.appendChild(el('p', 'profile-mxp-card__sub', 'Event-time snapshots captured vs older pre-snapshot events'));
            const covCanvas = el('canvas', 'profile-evolution-coverage-canvas');
            covCanvas.setAttribute('role', 'img');
            covCanvas.setAttribute('aria-label', 'Event snapshot coverage chart');
            covCard.appendChild(covCanvas);
            evolution.appendChild(covCard);
            const drawCoverage = () => {
              const dpr = Math.min(window.devicePixelRatio || 1, 2);
              const bars = [
                { label: 'With snapshots', value: snapCount, color: '#59d5e8' },
                { label: 'Older pre-snapshot events', value: legacyCount, color: '#6b7280' },
                ...rows.map(([tier, row]) => ({
                  label: `${tier} tracked`,
                  value: Number(row.event_count || 0),
                  color: '#ff9b45',
                })),
              ];
              const h = Math.max(120, bars.length * 38 + 18);
              const w = Math.max(240, covCanvas.clientWidth || covCard.clientWidth || 320);
              covCanvas.width = Math.round(w * dpr);
              covCanvas.height = Math.round(h * dpr);
              covCanvas.style.height = `${h}px`;
              const ctx = covCanvas.getContext('2d');
              ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
              ctx.clearRect(0, 0, w, h);
              const maxVal = Math.max(1, ...bars.map((b) => b.value));
              const rowH = (h - 14) / bars.length;
              bars.forEach((b, idx) => {
                const y = 8 + idx * rowH;
                const barW = Math.max(80, w - 20);
                const fillW = b.value > 0 ? Math.max(4, (b.value / maxVal) * barW) : 0;
                ctx.fillStyle = '#d3dae2';
                ctx.font = '12px system-ui, sans-serif';
                ctx.textAlign = 'left';
                ctx.fillText(b.label, 10, y + 12);
                ctx.fillStyle = '#f4f1ed';
                ctx.textAlign = 'right';
                ctx.fillText(b.value.toLocaleString(), w - 10, y + 12);
                ctx.fillStyle = '#22272d';
                ctx.fillRect(10, y + 18, barW, 10);
                if (fillW > 0) {
                  ctx.fillStyle = b.color;
                  ctx.fillRect(10, y + 18, fillW, 10);
                }
              });
            };
            requestAnimationFrame(drawCoverage);
            window.addEventListener('resize', drawCoverage, { passive: true });
            window.addEventListener('mc:profile-slide-changed', (ev) => {
              if (ev?.detail?.index === 3) drawCoverage();
            });
          }
          if(!rows.length){
            evolution.appendChild(el('p','profile-evolution-note','Membership analytics will appear here as event-time interaction snapshots accumulate. Historical events are not assigned to today’s membership.'));
          }else{
            const grid=el('div','profile-evolution-totals');
            rows.forEach(([tier,row])=>{
              const card=el('article','profile-evolution-card');
              card.appendChild(el('h4','',`${tier} · ${Number(row.event_count||0)} tracked interactions`));
              card.appendChild(el('p','profile-evolution-note',`${row.first_event_at?new Date(row.first_event_at).toLocaleDateString():'Start unknown'} → ${row.last_event_at?new Date(row.last_event_at).toLocaleDateString():'No event date'}`));
              grid.appendChild(card);
            });
            evolution.appendChild(grid);
          }
          requestAnimationFrame(()=>{track.style.height=`${slides[3].scrollHeight}px`;});
        })
        .catch(error=>evolution.replaceChildren(el('p','profile-evolution-note',error.message||'Public membership analytics could not be loaded.')));
    }else fetch('/api/membership-evolution/interactions',{credentials:'same-origin',headers:{Accept:'application/json'}})
      .then(response=>{if(!response.ok)throw new Error(`Snapshot data unavailable (${response.status})`);return response.json();})
      .then(payload=>{
        evolution.replaceChildren(el('p','profile-evolution-note',`${payload.snapshot_event_count||0} saved snapshots · ${payload.historical_events_without_snapshots||0} older events without snapshots`));
        window.renderListeningActivityCharts?.(document.getElementById('profileListeningActivity'), payload);
        const favouriteBlock=document.getElementById('profileTrackFavouriteAnalytics');
        const favouriteGrid=favouriteBlock?.querySelector('.profile-track-favourites-grid');
        if(favouriteGrid){
          favouriteGrid.replaceChildren();
          const tracks=payload.track_favourite_analytics||[];
          if(!tracks.length)favouriteGrid.appendChild(el('p','profile-evolution-note','Track-level favourite comparisons will appear as event-time listening snapshots accumulate.'));
          tracks.forEach(item=>{
            const trackCard=el('article','profile-track-favourite-card');
            trackCard.appendChild(el('h5','',item.track_title));
            const groups=item.favourite_groups||{};
            [['Listeners had favorited this track','favourited'],['Listeners had not favorited it','not_favourited'],['Historical favourite state unknown','unknown_favourite_state']].forEach(([label,key])=>{
              const row=groups[key];if(!row)return;
              const groupCard=el('div','profile-evolution-card');
              groupCard.appendChild(el('h4','',`${label} · ${row.commit_count||0} listening commits`));
              groupCard.appendChild(el('p','profile-evolution-note',`${(Number(row.total_seconds||0)/60).toFixed(1)} minutes`));
              [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([name,resource])=>{
                const rate=Number(row.creator_actual_per_minute?.[resource]||0),delta=Number(row.creator_delta_vs_iron_per_minute?.[resource]||0);
                const line=el('div','profile-evolution-row');line.append(el('span','',`${name} · ${rate>=0?'+':''}${rate.toFixed(8)}/min`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`vs Iron ${delta>=0?'+':''}${delta.toFixed(8)}/min`));groupCard.appendChild(line);
              });
              trackCard.appendChild(groupCard);
            });
            favouriteGrid.appendChild(trackCard);
          });
        }
        const transitions=payload.membership_transitions||[];
        if(transitions.length){
          evolution.appendChild(el('h4','profile-evolution-section-title','Membership timeline · hash-linked transitions'));
          const timeline=el('div','profile-transition-timeline');
          transitions.forEach(item=>{
            const entry=el('article','profile-transition-entry');
            const date=item.effective_at?new Date(item.effective_at).toLocaleString(): 'Unknown time';
            entry.append(el('strong','',`${item.from_tier||'Unknown'} → ${item.to_tier||item.tier||'Unknown'}`),el('span','',date),el('small',item.integrity_valid?'profile-transition-valid':'profile-transition-invalid',item.integrity_valid?'Snapshot integrity verified':'Snapshot integrity could not be verified'));
            timeline.appendChild(entry);
          });
          evolution.appendChild(timeline);
        }else evolution.appendChild(el('p','profile-evolution-note','No immutable membership transition snapshots have been recorded yet. New tier upgrades will create them.'));
        const periods=payload.membership_periods||[];
        if(periods.length){
          evolution.appendChild(el('h4','profile-evolution-section-title','Economics by membership period'));
          evolution.appendChild(el('p','profile-evolution-note',`${payload.events_unattributed_to_known_period?.interactions||0} interactions, ${payload.events_unattributed_to_known_period?.claims||0} claims and ${payload.events_unattributed_to_known_period?.listening_resource_legs||0} listening resource legs are outside a fully tracked transition period; older periods are not guessed.`));
          const periodGrid=el('div','profile-evolution-totals');
          periods.forEach(period=>{
            const card=el('article','profile-evolution-card');
            const start=period.start_at?new Date(period.start_at):null;
            const end=period.end_at?new Date(period.end_at):new Date();
            const duration=start?Math.max(0,(end-start)/86400000):null;
            card.appendChild(el('h4','',`${period.tier} · ${period.interaction_count} interactions · ${period.listening_count} listening legs · ${period.claim_count} claims`));
            card.appendChild(el('p','profile-evolution-note',`${period.start_time_known&&start?start.toLocaleDateString():'Start date unknown'} → ${period.end_at?end.toLocaleDateString():'Current'}${duration===null?'':` · ${duration.toFixed(1)} days`}`));
            if(!period.start_time_known)card.appendChild(el('p','profile-evolution-note','Historical start is unknown; events are excluded from this period total.'));
            [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
              const actual=Number(period.actual?.[key]||0),iron=Number(period.iron_baseline?.[key]||0),delta=Number(period.delta_vs_iron?.[key]||0);
              const row=el('div','profile-evolution-row');
              row.append(el('span','',`${label} · actual ${actual.toFixed(8)} · Iron ${iron.toFixed(8)}`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`Δ ${delta>=0?'+':''}${delta.toFixed(8)}`));
              card.appendChild(row);
              const upgradeCost=Number(period.upgrade_costs?.[key]||0);
              if(upgradeCost>0){
                const rate=Number(period.delta_vs_iron_per_day?.[key]||0),payback=period.estimated_payback_days_by_resource?.[key];
                card.appendChild(el('p','profile-evolution-note',`${label} upgrade cost ${upgradeCost.toFixed(8)} · observed delta ${rate>=0?'+':''}${rate.toFixed(8)}/day · ${payback===null||payback===undefined?'no positive payback rate observed':`estimated break-even ${Number(payback).toFixed(1)} days`}`));
              }
            });
            periodGrid.appendChild(card);
          });
          evolution.appendChild(periodGrid);
        }
        const grid=el('div','profile-evolution-totals');
        Object.entries(payload.totals_by_membership||{}).forEach(([tier,row])=>{
          const card=el('article','profile-evolution-card');card.appendChild(el('h4','',`${tier} · ${row.event_count} events`));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
            const delta=Number(row.delta_vs_iron?.[key]||0);const item=el('div','profile-evolution-row');
            item.append(el('span','',`${label} · actual ${Number(row.actual?.[key]||0).toFixed(8)} · Iron ${Number(row.iron_baseline?.[key]||0).toFixed(8)}`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`Δ ${delta>=0?'+':''}${delta.toFixed(8)}`));card.appendChild(item);
          });grid.appendChild(card);
        });
        if(!grid.children.length)grid.appendChild(el('div','profile-empty-state','New likes, boosts, comments, downloads and follows will add event snapshots here.'));
        evolution.appendChild(grid);
        const claimRows=Object.entries(payload.claims_by_membership||{});
        evolution.appendChild(el('h4','profile-evolution-section-title',`Cash claims · ${payload.claim_snapshot_count||0} saved blocks · ${payload.claim_events_without_snapshots||0} older blocks without snapshots`));
        const claimGrid=el('div','profile-evolution-totals');
        const claimGrand={mccc:0,fuel:0,gas:0};
        claimRows.forEach(([tier,row])=>{
          const card=el('article','profile-evolution-card');card.appendChild(el('h4','',`${tier} · ${row.event_count} claims`));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
            const actual=Number(row.actual?.[key]||0),iron=Number(row.iron_baseline?.[key]||0),delta=Number(row.delta_vs_iron?.[key]||0);
            claimGrand[key]+=actual;
            const line=el('div','profile-evolution-row');
            line.append(el('span','',`${label} · actual ${actual.toFixed(8)} · Iron ${iron.toFixed(8)}`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`Δ ${delta>=0?'+':''}${delta.toFixed(8)}`));
            card.appendChild(line);
          });
          claimGrid.appendChild(card);
        });
        if(claimRows.length){
          const allClaims=el('article','profile-evolution-card');allClaims.appendChild(el('h4','','All saved claims · total'));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>allClaims.appendChild(el('div','profile-evolution-row',`${label} · ${claimGrand[key].toFixed(8)}`)));
          claimGrid.appendChild(allClaims);
        }else claimGrid.appendChild(el('p','profile-evolution-note','New daily and 3-day claims will be attributed to the membership active when the claim is recorded.'));
        evolution.appendChild(claimGrid);
        const claimProjectionRows=Object.entries(payload.claim_counterfactual_by_tier||{});
        if(claimProjectionRows.some(([,row])=>row.event_count)){
          evolution.appendChild(el('h4','profile-evolution-section-title','Same saved claims modeled across memberships · projection, not actual earnings'));
          const claimProjectionGrid=el('div','profile-evolution-totals');
          claimProjectionRows.filter(([,row])=>row.event_count).forEach(([tier,row])=>{
            const card=el('article','profile-evolution-card');card.appendChild(el('h4','',`${tier} · ${row.event_count} claims`));
            [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
              const perEvent=Number(row.per_event?.[key]||0),delta=Number(row.delta_vs_iron_per_event?.[key]||0);
              const line=el('div','profile-evolution-row');
              line.append(el('span','',`${label} · ${perEvent.toFixed(8)}/claim`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`vs Iron ${delta>=0?'+':''}${delta.toFixed(8)}`));
              card.appendChild(line);
            });
            claimProjectionGrid.appendChild(card);
          });
          evolution.appendChild(claimProjectionGrid);
        }
        evolution.appendChild(el('h4','profile-evolution-section-title','Listening & favourites · analytics only'));
        evolution.appendChild(el('p','profile-evolution-note',`${payload.listening_snapshot_count||0} listening snapshots · ${payload.listening_events_without_snapshots||0} older listenings without event snapshots. ${payload.favourite_analytics_definition||'Favourites are analyzed without creating micro-transactions.'}`));
        const listenerFavouriteGrid=el('div','profile-evolution-totals');
        const favouriteGroups=payload.listening_by_favourite_state||{};
        [['Favorited at listening','favourited'],['Not favorited','not_favourited'],['Favourite state unavailable','unknown_favourite_state']].forEach(([title,key])=>{
          const row=favouriteGroups[key]||{};const card=el('article','profile-evolution-card');
          card.appendChild(el('h4','',`${title} · ${row.commit_count||0} commits`));
          card.appendChild(el('p','profile-evolution-note',`${(Number(row.total_seconds||0)/60).toFixed(1)} minutes listened`));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,resource])=>{
            const rate=Number(row.actual_per_minute?.[resource]||0),delta=Number(row.delta_vs_iron_per_minute?.[resource]||0);
            const line=el('div','profile-evolution-row');line.append(el('span','',`${label} · ${rate>=0?'+':''}${rate.toFixed(8)}/min`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`vs Iron ${delta>=0?'+':''}${delta.toFixed(8)}/min`));card.appendChild(line);
          });
          listenerFavouriteGrid.appendChild(card);
        });
        evolution.appendChild(listenerFavouriteGrid);
        evolution.appendChild(el('h4','profile-evolution-section-title','Listening economics by membership · listener and creator roles'));
        const roleGrid=el('div','profile-evolution-totals');
        [['Listener rewards',payload.listening_by_membership||{}],['Creator rewards on your tracks',payload.creator_listening_by_membership||{}]].forEach(([label,rows])=>{
          Object.entries(rows).forEach(([tier,row])=>{
            const card=el('article','profile-evolution-card');card.appendChild(el('h4','',`${label} · ${tier} · ${row.commit_count||0} commits`));
            card.appendChild(el('p','profile-evolution-note',`${(Number(row.total_seconds||0)/60).toFixed(1)} minutes`));
            [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([name,key])=>{
              const actual=Number(row.actual?.[key]||0),iron=Number(row.iron_baseline?.[key]||0),delta=Number(row.delta_vs_iron?.[key]||0);
              const line=el('div','profile-evolution-row');line.append(el('span','',`${name} · ${actual.toFixed(8)} · Iron ${iron.toFixed(8)}`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`Δ ${delta>=0?'+':''}${delta.toFixed(8)}`));card.appendChild(line);
            });roleGrid.appendChild(card);
          });
        });
        if(!roleGrid.children.length)roleGrid.appendChild(el('p','profile-evolution-note','Role-separated listening summaries will appear with new saved listening snapshots.'));
        evolution.appendChild(roleGrid);
        evolution.appendChild(el('h4','profile-evolution-section-title','Thermodynamic playback field · saved mode, resolution & multipliers'));
        evolution.appendChild(el('p','profile-evolution-note','These are the event-time playback/resolution multipliers used by listening rewards. Dynamic field or boost modifiers without a persisted payout input are not included.'));
        const thermoGrid=el('div','profile-evolution-totals');
        const thermoRows=Object.entries(payload.thermodynamic_playback_analytics||{});
        thermoRows.forEach(([mode,row])=>{
          const card=el('article','profile-evolution-card');card.appendChild(el('h4','',mode));
          card.appendChild(el('p','profile-evolution-note',`${row.commit_count||0} listening commits · ${(Number(row.total_seconds||0)/60).toFixed(1)} minutes`));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>card.appendChild(el('div','profile-evolution-row',`${label} multiplier · ${Number(row.resource_multipliers?.[key]||0).toFixed(3)}×`)));
          thermoGrid.appendChild(card);
        });
        if(!thermoRows.length)thermoGrid.appendChild(el('p','profile-evolution-note','New event snapshots will record the playback thermodynamic multiplier and duration.'));
        evolution.appendChild(thermoGrid);
        evolution.appendChild(el('h4','profile-evolution-section-title','Thermodynamic Field Analytics · Track Field Pressure v1'));
        const field=payload.thermodynamic_field_analytics||{};
        evolution.appendChild(el('p','profile-evolution-note',field.definition||'Field results are model projections and do not represent ledger payouts.'));
        const fieldCard=el('article','profile-evolution-card');
        fieldCard.appendChild(el('h4','',`${field.event_count||0} snapshots · ${field.pressure_final_exposure_weighted_average==null?'no pressure samples':`exposure-weighted pressure ${Number(field.pressure_final_exposure_weighted_average).toFixed(6)}`}`));
        const inputs=field.window_inputs||{};
        fieldCard.appendChild(el('p','profile-evolution-note',`Saved field inputs across snapshots · plays ${inputs.plays||0} · likes ${inputs.likes||0} · boosts ${inputs.boosts||0} · comments ${inputs.comments||0} · follows ${inputs.follows||0} · downloads ${inputs.downloads||0} · triad commits ${inputs.triad_commits||0}`));
        [['Listener projection','listener'],['Creator projection on your tracks','creator']].forEach(([roleLabel,role])=>{
          const roleValues=field.projected_delta_by_role?.[role]||{};
          if(!(field.role_event_counts?.[role]))return;
          fieldCard.appendChild(el('h5','',`${roleLabel} · ${field.role_event_counts[role]} events`));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
            const value=Number(roleValues[key]||0);
            fieldCard.appendChild(el('div','profile-evolution-row',`${label} · projected ${value>=0?'+':''}${value.toFixed(8)} vs saved payout`));
          });
        });
        evolution.appendChild(fieldCard);

        const investment=payload.investment_efficiency||{};
        evolution.appendChild(el('h4','profile-evolution-section-title','Investment & efficiency · snapshot-backed'));
        const investmentGrid=el('div','profile-evolution-totals');
        const spendCard=el('article','profile-evolution-card');
        spendCard.appendChild(el('h4','',`Shop cash spent · ${Number(investment.shop_cash_spent||0).toFixed(2)} ${investment.cash_unit||''}`));
        spendCard.appendChild(el('p','profile-evolution-note',`${investment.purchase_count||0} recorded purchases. This is recorded shop outlay only.`));
        [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
          const ratio=investment.incremental_resources_per_shop_cash_unit?.[key];
          if(ratio!==null&&ratio!==undefined)spendCard.appendChild(el('div','profile-evolution-row',`${label} delta · ${Number(ratio)>=0?'+':''}${Number(ratio).toFixed(8)} per shop cash unit`));
        });
        investmentGrid.appendChild(spendCard);
        const upgradeSpend=investment.membership_upgrade_spend||{};
        const upgradeCard=el('article','profile-evolution-card');
        upgradeCard.appendChild(el('h4','',`Membership upgrade costs · ${investment.membership_upgrades_with_cost_snapshots||0} snapshots`));
        [['McCC','mccc'],['FUEL','fuel'],['GAS','gas'],['Cash','money']].forEach(([label,key])=>upgradeCard.appendChild(el('div','profile-evolution-row',`${label} · ${Number(upgradeSpend[key]||0).toFixed(8)}`)));
        investmentGrid.appendChild(upgradeCard);
        const sourceLabels={track_interactions:'Track interactions',cash_claims:'Cash claims',listening:'Listening',combined_snapshot_coverage:'Combined snapshot coverage'};
        Object.entries(investment.incremental_resources_vs_iron||{}).forEach(([source,values])=>{
          const card=el('article','profile-evolution-card');card.appendChild(el('h4','',sourceLabels[source]||source));
          [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
            const value=Number(values[key]||0);card.appendChild(el('div',`profile-evolution-row ${value>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative'}`,`${label} · ${value>=0?'+':''}${value.toFixed(8)} vs Iron`));
          });investmentGrid.appendChild(card);
        });
        spendCard.appendChild(el('p','profile-evolution-note',investment.break_even_status||'Break-even requires a historical resource valuation.'));
        evolution.appendChild(investmentGrid);
        if(payload.historical_events_without_snapshots)evolution.appendChild(el('p','profile-evolution-note','Older events are not recalculated using today’s membership.'));
        requestAnimationFrame(()=>{track.style.height=`${slides[3].scrollHeight}px`;});
      }).catch(error=>evolution.replaceChildren(el('p','profile-evolution-note',error.message||'Membership analytics could not be loaded.')));
  }

  const topChainer = document.getElementById('profileTopChainerBlock');
  if (topChainer) {
    fetch(`/api/profile/${encodeURIComponent(shell.dataset.profileId)}/performance`, {credentials:'same-origin',headers:{Accept:'application/json'}})
      .then(response=>{if(!response.ok)throw new Error(`Profile performance unavailable (${response.status})`);return response.json();})
      .then(payload=>{
        topChainer.replaceChildren();
        const head=el('div','profile-top-chainer-head');
        head.append(el('strong','',`⛓️ ${payload.profile.username} · ${payload.profile.membership_tier}`),el('span','',`${payload.profile.track_count} tracks · ${payload.creator_snapshot_event_count} creator snapshots`));
        topChainer.appendChild(head);
        const comparisons=payload.profile_comparison||[];
        if(comparisons.length){
          const compare=el('section','profile-relation-comparison');
          compare.appendChild(el('h3','','People in your listening orbit'));
          compare.appendChild(el('p','profile-evolution-note',payload.profile_comparison_definition||'Public activity comparisons from your listening graph.'));
          compare.appendChild(el('p','profile-evolution-note','Stored activity totals are shown separately by type. Current membership labels do not retroactively assign older SIA, live, AIA, ad or playlist activity to a tier; no private balances or invented efficiency score are used.'));
          const selector=el('select','profile-relation-metric');
          selector.setAttribute('aria-label','Choose an activity metric to compare');
          const metrics=[
            ['Listening hours · given + received','listening_hours'],['Track interactions · TIA','tia'],['Profile interactions · PIA','pia'],
            ['Live audience watch hours','live_host_hours'],['Live viewer hours','live_viewer_hours'],['Live SIA interactions given','sia_given'],['Live SIA on hosted sessions','sia_received'],['Ad views · AIA','aia'],['Ad views','ads'],['Creator campaign ad views','ad_creator_views'],['Playlist play hours · LIA','lia_hours']
          ];
          metrics.forEach(([label,key])=>{const option=el('option','',label);option.value=key;selector.appendChild(option);});
          compare.appendChild(selector);
          const canvas=el('canvas','profile-relation-chart');canvas.setAttribute('role','img');canvas.setAttribute('aria-label','Activity comparison chart');
          compare.appendChild(canvas);
          const cards=el('div','profile-relation-cards');
          const relationNames={viewed_profile:'Profile you are viewing',you:'You',favourite_creator:'Creator you listen to most',established_creator_you_listen_to:'Established creator you listen to',smaller_audience_creator_you_listen_to:'Smaller-audience creator you listen to'};
          const metricValue=(item,key)=>{
            const a=item.listening||{},i=item.interactions||{},l=item.live||{},ad=item.ads||{},aia=item.aia||{},lia=item.playlist_lia||{};
            if(key==='listening_hours')return (Number(a.given_seconds||0)+Number(a.received_seconds||0))/3600;
            if(key==='tia')return Number(i.tia_given||0)+Number(i.tia_received||0);
            if(key==='pia')return Number(i.pia_given||0)+Number(i.pia_received||0);
            if(key==='live_host_hours')return Number(l.host_watch_seconds||0)/3600;
            if(key==='live_viewer_hours')return Number(l.viewer_seconds||0)/3600;
            if(key==='sia_given')return Number(l.sia_given||0);
            if(key==='sia_received')return Number(l.sia_received||0);
            if(key==='aia')return Number(aia.exchanges||0);
            if(key==='ads')return Number(ad.views||0);
            if(key==='ad_creator_views')return Number(ad.creator_campaign_views||0);
            if(key==='lia_hours')return Number(lia.playlist_seconds||0)/3600;
            return 0;
          };
          const drawComparison=()=>{
            const width=Math.max(320,canvas.clientWidth||640),height=230,dpr=window.devicePixelRatio||1;
            canvas.width=width*dpr;canvas.height=height*dpr;canvas.style.height=`${height}px`;
            const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);ctx.clearRect(0,0,width,height);
            const key=selector.value, values=comparisons.map(item=>metricValue(item,key));
            const max=Math.max(1,...values),left=12,right=width-12,top=24,rowH=(height-42)/Math.max(1,comparisons.length);
            comparisons.forEach((item,index)=>{
              const y=top+index*rowH,barMax=right-left-160,barW=Math.max(2,(values[index]/max)*barMax);
              ctx.fillStyle='#aab2ba';ctx.font='12px system-ui';ctx.textAlign='left';
              ctx.fillText(`${relationNames[item.relation]||item.relation} · ${item.username}`.slice(0,36),left,y+14);
              ctx.fillStyle=index===0?'#ff9b42':item.relation==='you'?'#58c6d7':'#986ee8';
              ctx.fillRect(left,y+22,barW,12);
              ctx.fillStyle='#e8ecef';ctx.fillText(values[index].toLocaleString(undefined,{maximumFractionDigits:2}),left+barW+7,y+32);
            });
          };
          selector.addEventListener('change',drawComparison);
          const renderCompareCards=()=>{
            cards.replaceChildren();
            comparisons.forEach(item=>{
              const card=el('article','profile-evolution-card');
              card.appendChild(el('h4','',`${relationNames[item.relation]||item.relation} · ${item.username}`));
              card.appendChild(el('p','profile-evolution-note',`${item.membership_tier} · ${item.track_count} tracks`));
              const lines=[
                ['Listening',`${Number(item.listening?.given_count||0).toLocaleString()} given / ${Number(item.listening?.received_count||0).toLocaleString()} received · ${((Number(item.listening?.given_seconds||0)+Number(item.listening?.received_seconds||0))/3600).toFixed(1)} combined hours`],
                ['TIA / PIA',`${Number(item.interactions?.tia_given||0)} / ${Number(item.interactions?.tia_received||0)} TIA · ${Number(item.interactions?.pia_given||0)} / ${Number(item.interactions?.pia_received||0)} PIA`],
                ['Live / SIA',`${(Number(item.live?.host_watch_seconds||0)/3600).toFixed(1)} audience hours / ${(Number(item.live?.viewer_seconds||0)/3600).toFixed(1)} viewer hours · ${Number(item.live?.sia_given||0)} given / ${Number(item.live?.sia_received||0)} received`],
                ['AIA / Ads',`${Number(item.aia?.viewer_exchanges||0)} viewer / ${Number(item.aia?.creator_exchanges||0)} creator AIA · ${Number(item.ads?.views||0)} ad views / ${Number(item.ads?.creator_campaign_views||0)} campaign views`],
                ['Playlist LIA',`${((Number(item.playlist_lia?.playlist_seconds||0))/3600).toFixed(1)} hours · ${Number(item.playlist_lia?.tracks_played||0)} tracks played`]
              ];
              lines.forEach(([label,value])=>card.appendChild(el('div','profile-evolution-row',`${label} · ${value}`)));
              cards.appendChild(card);
            });
          };
          compare.appendChild(cards);topChainer.appendChild(compare);renderCompareCards();
          requestAnimationFrame(drawComparison);
          window.addEventListener('resize',drawComparison,{passive:true});
        }
        const tiers=Object.entries(payload.membership_comparison||{});
        if(tiers.length){
          const grid=el('div','profile-top-chainer-grid');
          tiers.forEach(([tier,row])=>{
            const card=el('article','profile-evolution-card');card.appendChild(el('h4','',`${tier} · ${row.event_count} events`));
            [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
              const delta=Number(row.delta_vs_iron?.[key]||0);
              const perEvent=Number(row.per_event?.delta_vs_iron?.[key]||0);
              const line=el('div','profile-evolution-row');
              line.append(el('span','',`${label} · actual ${Number(row.actual?.[key]||0).toFixed(8)} / Iron ${Number(row.iron_baseline?.[key]||0).toFixed(8)}`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`Δ/event ${perEvent>=0?'+':''}${perEvent.toFixed(8)}`));
              card.appendChild(line);
            });grid.appendChild(card);
          });topChainer.appendChild(grid);
        } else topChainer.appendChild(el('p','profile-evolution-note','No saved creator-side economic snapshots for this profile yet. Historical events are not backfilled from today’s membership.'));

        const projection=payload.counterfactual_membership_comparison;
        if(projection){
          topChainer.appendChild(el('strong','profile-evolution-note','Same events modeled across memberships · Projection, not actual earnings'));
          topChainer.appendChild(el('p','profile-evolution-note',`${projection.projected_event_count||0} events projected · ${projection.excluded_legacy_events||0} older snapshots excluded`));
          const projectedGrid=el('div','profile-top-chainer-grid');
          Object.entries(projection.tiers||{}).forEach(([tier,row])=>{
            const card=el('article','profile-evolution-card');
            card.appendChild(el('h4','',`${tier} · ${row.event_count} modeled events`));
            [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']].forEach(([label,key])=>{
              const perEvent=Number(row.per_event?.[key]||0);
              const delta=Number(row.delta_vs_iron_per_event?.[key]||0);
              const line=el('div','profile-evolution-row');
              line.append(el('span','',`${label} · ${perEvent>=0?'+':''}${perEvent.toFixed(8)}/event`),el('strong',delta>=0?'profile-evolution-delta-positive':'profile-evolution-delta-negative',`vs Iron ${delta>=0?'+':''}${delta.toFixed(8)}`));
              card.appendChild(line);
            });
            projectedGrid.appendChild(card);
          });
          if(projectedGrid.children.length)topChainer.appendChild(projectedGrid);
          topChainer.appendChild(el('p','profile-evolution-note',projection.definition||'Counterfactual resource projections from saved event snapshots.'));
        }

        const tracks=payload.best_charting_tracks||[];
        if(tracks.length){
          topChainer.appendChild(el('strong','profile-evolution-note','Best charting tracks · ranked by listenings'));
          const list=el('div','profile-top-track-list');
          tracks.forEach((item,index)=>{
            const link=el('a','profile-top-track',`#${index+1} · ${item.title}`);
            link.href=`/live-313/matrix?track_id=${encodeURIComponent(item.id)}`;
            link.appendChild(el('span','',`${Number(item.listenings||0).toLocaleString()} listens · ${item.likes} likes · ${item.boosts} boosts`));
            list.appendChild(link);
          });topChainer.appendChild(list);
        } else topChainer.appendChild(el('p','profile-empty-state','No charting tracks recorded yet.'));
        topChainer.appendChild(el('p','profile-evolution-note',payload.efficiency_definition));
        requestAnimationFrame(()=>{track.style.height=`${slides[5].scrollHeight}px`;});
      }).catch(error=>topChainer.replaceChildren(el('p','profile-evolution-note',error.message||'Profile performance could not be loaded.')));
  }

  shell.classList.add('is-enhanced'); activate(0,false);
  if (typeof ResizeObserver === 'function') {
    const observer = new ResizeObserver(entries => {
      const active = slides[Number(track.dataset.activeIndex || 0)];
      if (entries.some(entry => entry.target === active)) {
        track.style.height = `${active.scrollHeight}px`;
      }
    });
    slides.forEach(slide => observer.observe(slide));
  }
  window.addEventListener('resize',()=>activate(Number(track.dataset.activeIndex||0),false));
})();
