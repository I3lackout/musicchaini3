(() => {
  const tierOrder = ['Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir', 'Pearl'];

  function foldLegacyIntoIron(groups, extra) {
    if (!extra || !Number(extra.commit_count)) return groups;
    const add = (left, right) => (Number(left) || 0) + (Number(right) || 0);
    const ironName = Object.keys(groups).find(key => key.toLowerCase() === 'iron') || 'Iron';
    const iron = {...(groups[ironName] || {})};
    iron.commit_count = add(iron.commit_count, extra.commit_count);
    iron.total_seconds = add(iron.total_seconds, extra.total_seconds);
    for (const key of ['actual', 'iron_baseline', 'delta_vs_iron', 'resource_event_counts']) {
      if (!extra[key] || typeof extra[key] !== 'object') continue;
      const merged = {...(iron[key] || {})};
      for (const [resource, value] of Object.entries(extra[key])) {
        if (value == null) continue;
        merged[resource] = add(merged[resource], value);
      }
      iron[key] = merged;
    }
    return {...groups, [ironName]: iron};
  }

  window.renderListeningActivityCharts = function (container, payload) {
    if (!container || !window.Chart) return;
    const legacy = payload.legacy_listening?.by_role;
    const listeners = foldLegacyIntoIron({...payload.listening_by_membership}, legacy?.listener);
    const creators = foldLegacyIntoIron({...payload.creator_listening_by_membership}, legacy?.creator);
    const labels = [...new Set([...Object.keys(listeners), ...Object.keys(creators)])];
    const rank = tier => tierOrder.includes(tier) ? tierOrder.indexOf(tier) : tierOrder.length;
    labels.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
    if (!labels.length) {
      container.textContent = 'No saved listening activity yet.';
      return;
    }
    const series = (label, groups, key, divisor, backgroundColor) => ({
      label, backgroundColor,
      data: labels.map(tier => groups[tier]?.[key] == null ? null : Number(groups[tier][key]) / divisor)
    });
    const outgoing = (key, divisor) => series('Listenings', listeners, key, divisor, '#60d9ff');
    const incoming = (key, divisor) => series('Listeneds', creators, key, divisor, '#ff9c57');
    for (const [id, datasets] of [
      ['OutgoingMinutes', [outgoing('total_seconds', 60)]],
      ['IncomingMinutes', [incoming('total_seconds', 60)]],
      ['ComparedMinutes', [outgoing('total_seconds', 60), incoming('total_seconds', 60)]],
      ['ComparedCommits', [outgoing('commit_count', 1), incoming('commit_count', 1)]],
    ]) {
      const canvas = container.querySelector(`[data-listening-chart="${id}"]`);
      if (!canvas) continue;
      new window.Chart(canvas, {
        type: 'bar', data: {labels, datasets},
        options: {
          responsive: true, maintainAspectRatio: false,
          plugins: {legend: {labels: {color: '#dce3ef'}}},
          scales: {x: {ticks: {color: '#aab5c6'}}, y: {beginAtZero: true, ticks: {color: '#aab5c6'}}}
        }
      });
    }
  };
})();
