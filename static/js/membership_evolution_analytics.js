(() => {
  const resources = [['McCC','mccc'],['FUEL','fuel'],['GAS','gas']];
  const n = value => Number(value || 0);
  const amount = value => `${n(value) >= 0 ? '+' : ''}${n(value).toFixed(8)}`;
  const date = value => value ? new Date(value).toLocaleString() : 'Unknown time';
  const node = (tag, className, content) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (content !== undefined) element.textContent = content;
    return element;
  };
  const resourceRows = (container, actual, iron, delta) => {
    resources.forEach(([label,key]) => {
      const row = node('div','membership-evolution-resource');
      row.append(node('span','',`${label} · actual ${n(actual?.[key]).toFixed(8)} / Iron ${n(iron?.[key]).toFixed(8)}`));
      const d = n(delta?.[key]);
      row.append(node('strong',d >= 0 ? 'mea-positive' : 'mea-negative',`Δ ${amount(d)}`));
      container.append(row);
    });
  };
  const card = (title, subtitle) => {
    const element = node('article','membership-evolution-card');
    element.append(node('h3','',title));
    if (subtitle) element.append(node('p','',subtitle));
    return element;
  };
  const addMap = (base, extra) => {
    const merged = {...(base || {})};
    for (const [resource, value] of Object.entries(extra || {})) {
      if (value == null) continue;
      merged[resource] = n(merged[resource]) + n(value);
    }
    return merged;
  };
  const foldLegacyIntoIron = (groups, extra) => {
    const source = {...(groups || {})};
    if (!extra || !n(extra.commit_count)) return source;
    const ironName = Object.keys(source).find(key => key.toLowerCase() === 'iron') || 'Iron';
    const iron = {...(source[ironName] || {})};
    iron.commit_count = n(iron.commit_count) + n(extra.commit_count);
    iron.total_seconds = n(iron.total_seconds) + n(extra.total_seconds);
    for (const key of ['actual', 'iron_baseline', 'delta_vs_iron', 'resource_event_counts']) {
      if (extra[key]) iron[key] = addMap(iron[key], extra[key]);
    }
    return {...source, [ironName]: iron};
  };

  function initializeBoostLab() {
    const container=document.getElementById('thermodynamicBoostLevels');
    if(!container)return;
    const page=document.getElementById('membershipEvolutionPage');
    const storageKey=`musicchain-thermodynamic-boost-scenarios-${page?.dataset.userId||'local'}`;
    let saved={};
    try{saved=JSON.parse(localStorage.getItem(storageKey)||'{}')||{};}catch(_error){saved={};}
    const levels=[
      {id:'level1',name:'Boost Level I',tone:'#60d9ff'},
      {id:'level2',name:'Boost Level II',tone:'#ffb45c'},
      {id:'level3',name:'Boost Level III',tone:'#d99bff'},
    ];
    const inputs={};
    const chartCanvas=document.getElementById('thermodynamicBoostEfficiencyChart');
    let chart=null;
    levels.forEach(level=>{
      const values=saved[level.id]||{};
      const boostCard=node('article','membership-evolution-boost-card');
      boostCard.append(node('h3','',level.name));
      const costLabel=node('label','','Energy cost · scenario units');
      const costInput=node('input');costInput.type='number';costInput.min='0';costInput.step='0.01';costInput.placeholder='Set candidate cost';costInput.value=values.cost??'';costInput.setAttribute('aria-label',`${level.name} energy cost`);
      costLabel.append(costInput);
      const upliftLabel=node('label','','Field pressure uplift · %');
      const upliftInput=node('input');upliftInput.type='number';upliftInput.min='0';upliftInput.max='1000';upliftInput.step='0.1';upliftInput.placeholder='Set candidate uplift';upliftInput.value=values.uplift??'';upliftInput.setAttribute('aria-label',`${level.name} field pressure uplift percent`);
      upliftLabel.append(upliftInput);
      const result=node('div','membership-evolution-boost-efficiency','Add a cost and uplift to compare this level.');
      boostCard.append(costLabel,upliftLabel,result);
      container.append(boostCard);
      inputs[level.id]={level,costInput,upliftInput,result};
    });
    const refresh=()=>{
      const data=levels.map(level=>{
        const row=inputs[level.id];
        const cost=Number(row.costInput.value),uplift=Number(row.upliftInput.value);
        const valid=row.costInput.value!==''&&row.upliftInput.value!==''&&cost>0&&uplift>=0;
        return {level,cost,uplift,efficiency:valid?uplift/cost:null,valid};
      });
      const baseline=data.find(row=>row.level.id==='level1')?.efficiency;
      data.forEach(row=>{
        const target=inputs[row.level.id].result;
        target.replaceChildren();
        if(!row.valid){target.textContent='Add a positive energy cost and a pressure uplift to compare this level.';return;}
        const relative=baseline>0?row.efficiency/baseline:null;
        target.append(node('span','',`Pressure uplift per energy unit`),node('strong','',`${row.efficiency.toFixed(3)}% / unit`));
        target.append(node('span','mea-muted',relative==null?'Set Level I to compare efficiency':`${relative.toFixed(2)}× Level I efficiency`));
      });
      try{localStorage.setItem(storageKey,JSON.stringify(Object.fromEntries(data.map(row=>[row.level.id,{cost:inputs[row.level.id].costInput.value,uplift:inputs[row.level.id].upliftInput.value}]))));}catch(_error){}
      if(!chartCanvas||!window.Chart)return;
      const visible=data.filter(row=>row.valid);
      if(chart)chart.destroy();
      if(!visible.length){chart=null;return;}
      chart=new Chart(chartCanvas,{type:'bar',data:{labels:visible.map(row=>row.level.name),datasets:[
        {label:'Energy cost · scenario units',data:visible.map(row=>row.cost),backgroundColor:visible.map(row=>row.level.tone),yAxisID:'y'},
        {label:'Pressure uplift per energy unit',data:visible.map(row=>row.efficiency),type:'line',borderColor:'#fff',backgroundColor:'#fff',pointBackgroundColor:visible.map(row=>row.level.tone),tension:.25,yAxisID:'y1'},
      ]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#dce3ef'}}},scales:{x:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}},y:{beginAtZero:true,title:{display:true,text:'Energy units',color:'#aab5c6'},ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}},y1:{beginAtZero:true,position:'right',title:{display:true,text:'Uplift / energy',color:'#aab5c6'},ticks:{color:'#aab5c6'},grid:{drawOnChartArea:false}}}}});
    };
    Object.values(inputs).forEach(row=>{row.costInput.addEventListener('input',refresh);row.upliftInput.addEventListener('input',refresh);});
    refresh();
  }

  async function load() {
    const page = document.getElementById('membershipEvolutionPage');
    const entry = document.getElementById('membershipEvolutionEntryState');
    if (!page && !entry) return;
    try {
      initializeBoostLab();
    } catch (error) {
      console.warn('Thermodynamic Boost Lab could not start.', error);
    }
    const endpoint = page?.dataset.api || '/api/membership-evolution/interactions';
    try {
      const response = await fetch(endpoint,{credentials:'same-origin',headers:{Accept:'application/json'}});
      if (!response.ok) throw new Error(`Snapshot data unavailable (${response.status})`);
      const payload = await response.json();
      const transitions = payload.membership_transitions || [];
      const periods = payload.membership_periods || [];
      const interactions = n(payload.snapshot_event_count);
      const claimCount = n(payload.claim_snapshot_count);
      const listenCount = n(payload.listening_snapshot_count);
      const legacyListening = payload.legacy_listening;
      const legacyCount = n(legacyListening?.recovered_blocks);
      if (entry) entry.textContent = `${transitions.length} membership transitions · ${interactions} event snapshots · ${claimCount} saved claims · ${listenCount} listening snapshots`;
      if (!page) return;

      const status = document.getElementById('membershipEvolutionPageStatus');
      const totalSamples=interactions+claimCount+listenCount;
      status.textContent = `${interactions} saved interaction snapshots · ${claimCount} claim snapshots · ${listenCount} listening snapshots · ${n(payload.historical_events_without_snapshots)} older interactions without snapshots${totalSamples<30?' · Early sample: comparisons are directional until more events are recorded.':''}`;
      const legacy = payload.legacy_interaction_totals;
      if (legacy?.events_with_amounts) {
        const totals = Object.entries(legacy.actual)
          .filter(([, amount]) => amount !== null)
          .map(([resource, amount]) => {
            const delta = legacy.delta_vs_iron[resource];
            return `${amount} ${resource.toUpperCase()} (Δ vs Iron ${delta.startsWith('-') ? '' : '+'}${delta})`;
          });
        status.textContent += ` · Legacy bookings from ${legacy.events_with_amounts} interactions: ${totals.join(' · ')}`;
      }
      const kpis = document.getElementById('membershipEvolutionKpis');
      [
        ['Membership transitions',transitions.length],
        ['Interaction snapshots',interactions],
        ['Claim snapshots',claimCount],
        ['Listening commits with data',listenCount+legacyCount],
        ['Listening snapshots',listenCount],
      ].forEach(([label,value])=>{const item=node('article','membership-evolution-kpi');item.append(node('span','',label),node('strong','',String(value)));kpis.append(item);});

      const timeline = document.getElementById('membershipEvolutionTimeline');
      if (!transitions.length) timeline.append(card('No transitions recorded yet','New membership changes create immutable, hash-linked snapshots.'));
      transitions.forEach(item=>{
        const entryCard=card(`${item.from_tier||'Unknown'} → ${item.to_tier||item.tier||'Unknown'}`,date(item.effective_at));
        entryCard.append(node('p',item.integrity_valid?'mea-positive':'mea-negative',item.integrity_valid?'Snapshot integrity verified':'Snapshot integrity could not be verified'));
        timeline.append(entryCard);
      });

      const attribution = document.getElementById('membershipEvolutionAttributionNote');
      const unattributed=payload.events_unattributed_to_known_period||{};
      attribution.textContent=`${n(unattributed.interactions)} interactions, ${n(unattributed.claims)} claims, ${n(unattributed.listening_resource_legs)} listening resource legs and ${n(payload.shop_purchases_unattributed_to_known_period)} shop purchases could not be placed in a saved membership period. An unknown history start is shown as unknown, not guessed.`;
      const periodGrid=document.getElementById('membershipEvolutionPeriods');
      if (!periods.length) periodGrid.append(card('No membership periods yet','Snapshots will be grouped here when a membership transition is recorded.'));
      periods.forEach(period=>{
        const periodCard=card(`${period.tier} · ${n(period.interaction_count)} interactions · ${n(period.listening_count)} listening legs · ${n(period.claim_count)} claims`,`${period.start_time_known?date(period.start_at):'Start date unknown'} → ${period.end_at?date(period.end_at):'Current period'}`);
        if (!period.start_time_known) periodCard.append(node('p','mea-muted','Events are not assigned to a guessed start date.'));
        resourceRows(periodCard,period.actual,period.iron_baseline,period.delta_vs_iron);
        periodCard.append(node('p','',`Shop investment · ${n(period.shop_purchase_count)} purchases · ${n(period.shop_cash_spent).toFixed(2)} ${payload.investment_efficiency?.cash_unit||'shop cash units'}`));
        Object.entries(period.incremental_resources_per_shop_cash_unit||{}).forEach(([key,value])=>{
          if(value==null)return;
          periodCard.append(node('p','',`${key.toUpperCase()} · ${amount(value)} per shop cash unit in this membership period`));
        });
        resources.forEach(([label,key])=>{
          const cost=n(period.upgrade_costs?.[key]);
          if (!cost) return;
          const payback=period.estimated_payback_days_by_resource?.[key];
          periodCard.append(node('p','',`${label} upgrade cost ${cost.toFixed(8)} · observed Δ/day ${amount(period.delta_vs_iron_per_day?.[key])} · ${payback==null?'no positive payback rate observed':`estimated break-even ${n(payback).toFixed(1)} days`}`));
        });
        periodGrid.append(periodCard);
      });

      const sources=document.getElementById('membershipEvolutionSources');
      const legacyRoles = legacyListening?.by_role || {};
      if (legacyListening?.recovered_blocks) {
        status.textContent += ` · ${legacyListening.recovered_blocks} earlier listening blocks counted as Iron · ${legacyListening.unresolved_blocks} unresolved`;
      }
      const legacyCombined = {};
      for (const measure of ['actual', 'iron_baseline', 'delta_vs_iron']) {
        legacyCombined[measure] = {};
        for (const [, resource] of resources) {
          const values = Object.values(legacyRoles).map(row => row[measure]?.[resource]).filter(value => value != null);
          if (values.length) legacyCombined[measure][resource] = values.reduce((sum, value) => sum + n(value), 0);
        }
      }
      const listeningGroups = foldLegacyIntoIron(payload.listening_by_membership, legacyRoles.listener);
      const creatorGroups = foldLegacyIntoIron(payload.creator_listening_by_membership, legacyRoles.creator);
      const combinedGroups = foldLegacyIntoIron(payload.combined_listening_by_membership, {
        commit_count: n(legacyRoles.listener?.commit_count) + n(legacyRoles.creator?.commit_count),
        total_seconds: n(legacyRoles.listener?.total_seconds) + n(legacyRoles.creator?.total_seconds),
        ...legacyCombined,
      });
      Object.entries(payload.claims_by_membership||{}).forEach(([tier,row])=>{
        const claimCard=card(`${tier} claims · ${n(row.event_count)} saved claims`);
        resourceRows(claimCard,row.actual,row.iron_baseline,row.delta_vs_iron);
        sources.append(claimCard);
      });
      [['Listener gains',listeningGroups],['Creator gains on your tracks',creatorGroups]].forEach(([label,groups])=>Object.entries(groups).forEach(([tier,row])=>{
        const listenCard=card(`${label} · ${tier} · ${n(row.commit_count)} events`,`${(n(row.total_seconds)/60).toFixed(1)} minutes`);
        resourceRows(listenCard,row.actual,row.iron_baseline,row.delta_vs_iron);
        sources.append(listenCard);
      }));
      Object.entries(combinedGroups).forEach(([tier,row])=>{
        const counts=row.role_counts||{};
        const combinedCard=card(`${tier} · combined listener + creator`,`${n(row.commit_count)} role events · ${n(counts.listener)} listener + ${n(counts.creator)} creator · ${(n(row.total_seconds)/60).toFixed(1)} gross role-minutes`);
        resourceRows(combinedCard,row.actual,row.iron_baseline,row.delta_vs_iron);
        sources.append(combinedCard);
      });
      if (!sources.children.length) sources.append(card('No saved claim or listening snapshots','New events will be attributed at the time they occur.'));

      const efficiency=document.getElementById('membershipEvolutionEfficiency');
      const field=payload.thermodynamic_field_analytics||{};
      const fieldCard=card(`Track Field Pressure · ${n(field.event_count)} snapshots`,field.definition||'Model projection only; it does not change ledger payouts.');
      fieldCard.append(node('p','',`Exposure-weighted pressure: ${field.pressure_final_exposure_weighted_average==null?'not available':n(field.pressure_final_exposure_weighted_average).toFixed(6)}`));
      efficiency.append(fieldCard);
      const investment=payload.investment_efficiency||{};
      const investmentCard=card(`Investment & efficiency · ${n(investment.purchase_count)} purchases`,`${n(investment.shop_cash_spent).toFixed(2)} ${investment.cash_unit||'shop cash units'} recorded shop outlay`);
      Object.entries(investment.incremental_resources_per_shop_cash_unit||{}).forEach(([key,value])=>{
        if(value==null)return;
        investmentCard.append(node('p','',`${key.toUpperCase()} · ${amount(value)} per shop cash unit`));
      });
      investmentCard.append(node('p','mea-muted',investment.break_even_status||'No historical resource-to-cash valuation is available.'));
      efficiency.append(investmentCard);

      if (window.Chart) {
        const chartValue = value => value == null ? null : Number(value);
        const chartPeriods = periods.map(period => ({
          ...period,
          actual: {...(period.actual || {})},
          iron_baseline: {...(period.iron_baseline || {})},
          delta_vs_iron: {...(period.delta_vs_iron || {})},
        }));
        if (legacyCount) {
          let ironPeriod = chartPeriods.find(period => String(period.tier).toLowerCase() === 'iron');
          if (!ironPeriod) {
            ironPeriod = {tier: 'Iron', folded_legacy: true, actual: {}, iron_baseline: {}, delta_vs_iron: {}};
            chartPeriods.unshift(ironPeriod);
          }
          for (const measure of ['actual', 'iron_baseline', 'delta_vs_iron']) {
            ironPeriod[measure] = addMap(ironPeriod[measure], legacyCombined[measure]);
          }
        }
        const labels=chartPeriods.map(period => period.folded_legacy && !period.start_at
          ? 'Iron'
          : `${period.tier} · ${period.start_at?new Date(period.start_at).toLocaleDateString():'unknown start'}`);
        resources.forEach(([label,key])=>{
          const canvas=document.getElementById(`membershipEvolutionChart${key[0].toUpperCase()}${key.slice(1)}`);
          if (!canvas) return;
          new Chart(canvas,{type:'bar',data:{labels,datasets:[
            {label:'Actual',data:chartPeriods.map(p=>chartValue(p.actual?.[key])),backgroundColor:'rgba(255,138,36,.75)'},
            {label:'Iron baseline',data:chartPeriods.map(p=>chartValue(p.iron_baseline?.[key])),backgroundColor:'rgba(96,217,255,.55)'},
            {label:'Delta vs Iron',data:chartPeriods.map(p=>chartValue(p.delta_vs_iron?.[key])),type:'line',borderColor:'#d99bff',backgroundColor:'#d99bff',tension:.25},
          ]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#dce3ef'}}},scales:{x:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}},y:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}}}}});
        });
        const listeners = listeningGroups;
        const creators = creatorGroups;
        const snapshotLegCount = groups => Object.values(groups).reduce((sum,row)=>sum+n(row.commit_count),0);
        const listeningSample=document.getElementById('membershipEvolutionListeningSample');
        if(listeningSample)listeningSample.textContent=`${snapshotLegCount(listeners)} listener events in Iron and later tiers · ${snapshotLegCount(creators)} creator events in Iron and later tiers`;
        const tierOrder=['Iron','Bronze','Silver','Gold','Platinum','Emerald','Diamond','Saphir','Pearl'];
        const orderTiers=tiers=>tiers.sort((a,b)=>{
          const ai=tierOrder.indexOf(a),bi=tierOrder.indexOf(b);
          return (ai<0?999:ai)-(bi<0?999:bi)||a.localeCompare(b);
        });
        const roleTiers=orderTiers(Array.from(new Set([...Object.keys(listeners),...Object.keys(creators)])));
        window.renderListeningActivityCharts?.(document.getElementById('membershipEvolutionActivity'), payload);
        resources.forEach(([label,key])=>{
          const canvas=document.getElementById(`membershipEvolutionRoleChart${key[0].toUpperCase()}${key.slice(1)}`);
          if(!canvas||!roleTiers.length)return;
          new Chart(canvas,{type:'bar',data:{labels:roleTiers,datasets:[
            {label:'You as listener · Δ vs Iron',data:roleTiers.map(tier=>chartValue(listeners[tier]?.delta_vs_iron?.[key])),backgroundColor:'rgba(96,217,255,.7)'},
            {label:'Creator on your tracks · Δ vs Iron',data:roleTiers.map(tier=>chartValue(creators[tier]?.delta_vs_iron?.[key])),backgroundColor:'rgba(255,138,36,.75)'},
          ]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#dce3ef'}}},scales:{x:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}},y:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}}}}});
        });
        const combined = combinedGroups;
        const combinedTiers=orderTiers(Object.keys(combined));
        const combinedEmpty=document.getElementById('membershipEvolutionCombinedEmpty');
        const combinedCharts=document.getElementById('membershipEvolutionCombinedCharts');
        if(combinedEmpty&&!combinedTiers.length){combinedEmpty.hidden=false;combinedEmpty.textContent='No saved listening snapshots yet. The combined Iron → Bronze comparison will populate as both listener and creator events are recorded.';}
        if(combinedCharts&&!combinedTiers.length)combinedCharts.hidden=true;
        resources.forEach(([label,key])=>{
          const canvas=document.getElementById(`membershipEvolutionCombinedChart${key[0].toUpperCase()}${key.slice(1)}`);
          if(!canvas||!combinedTiers.length)return;
          new Chart(canvas,{type:'bar',data:{labels:combinedTiers,datasets:[
            {label:'Combined actual',data:combinedTiers.map(tier=>chartValue(combined[tier]?.actual?.[key])),backgroundColor:'rgba(255,138,36,.75)'},
            {label:'Combined Iron baseline',data:combinedTiers.map(tier=>chartValue(combined[tier]?.iron_baseline?.[key])),backgroundColor:'rgba(96,217,255,.55)'},
            {label:'Combined Δ vs Iron',data:combinedTiers.map(tier=>chartValue(combined[tier]?.delta_vs_iron?.[key])),type:'line',borderColor:'#d99bff',backgroundColor:'#d99bff',tension:.25},
          ]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#dce3ef'}}},scales:{x:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}},y:{ticks:{color:'#aab5c6'},grid:{color:'rgba(148,163,184,.12)'}}}}});
        });
      }
      const listenedTracks=document.getElementById('membershipEvolutionListenedTracks');
      const trackRows=payload.listened_to_track_analytics||[];
      if(listenedTracks){
        if(!trackRows.length)listenedTracks.append(card('No listened-to snapshots yet','New saved listening events will show how your listener resources differ by track and membership.'));
        trackRows.slice(0,8).forEach(track=>{
          const trackCard=card(track.track_title,`${n(track.commit_count)} listening events · ${(n(track.total_seconds)/60).toFixed(1)} min`);
          resourceRows(trackCard,track.actual,track.iron_baseline,track.delta_vs_iron);
          resources.forEach(([label,key])=>trackCard.append(node('p','',`${label} · ${amount(track.actual_per_minute?.[key])}/min actual · ${amount(track.delta_vs_iron_per_minute?.[key])}/min vs Iron`)));
          Object.entries(track.by_membership||{}).forEach(([tier,row])=>trackCard.append(node('p','mea-muted',`${tier} · ${n(row.commit_count)} events · ${amount(row.delta_vs_iron_per_minute?.mccc)}/min McCC · ${amount(row.delta_vs_iron_per_minute?.fuel)}/min FUEL · ${amount(row.delta_vs_iron_per_minute?.gas)}/min GAS`)));
          listenedTracks.append(trackCard);
        });
      }
    } catch (error) {
      const message=error.message||'Membership analytics could not be loaded.';
      if(entry)entry.textContent=message;
      const status=document.getElementById('membershipEvolutionPageStatus');
      if(status){status.classList.add('membership-evolution-error');status.textContent=`${message}. This private panel requires the current app version and its membership snapshot endpoint.`;}
    }
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',load,{once:true});else load();
})();
