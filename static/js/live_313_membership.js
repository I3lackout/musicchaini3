(function () {
  const lens = document.getElementById('membershipEvolutionLens');
  const content = document.getElementById('membershipEvolutionContent');
  const root = document.getElementById('matrix313Root');
  if (!lens || !content || !root) return;
  let loadedTrackId;
  let pending;

  const resources = [
    ['mccc', 'McCC'],
    ['fuel', 'FUEL'],
    ['gas', 'GAS'],
  ];
  const format = (value) => Number(value || 0).toFixed(8);

  function make(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = text;
    return element;
  }

  function render(payload) {
    content.replaceChildren();
    const tiers = Object.entries(payload.totals_by_membership || {});
    if (!tiers.length) {
      content.appendChild(make('p', 'matrix313-membership-empty', 'No saved snapshots for this track yet. New interactions will appear here.'));
      return;
    }

    tiers.forEach(([tier, values]) => {
      const card = make('article', 'matrix313-membership-card');
      const head = make('div', 'matrix313-membership-card-head');
      head.append(make('strong', '', tier), make('span', '', `${values.event_count || 0} events`));
      card.appendChild(head);

      resources.forEach(([key, label]) => {
        const actual = values.actual?.[key] || 0;
        const iron = values.iron_baseline?.[key] || 0;
        const delta = values.delta_vs_iron?.[key] || 0;
        const row = make('div', 'matrix313-membership-resource');
        const title = make('div', 'matrix313-membership-resource-head');
        title.append(make('span', `matrix313-resource-${key}`, label), make('strong', '', format(actual)));
        const compare = make('div', 'matrix313-membership-compare');
        compare.append(
          make('span', '', `Iron ${format(iron)}`),
          make('span', delta >= 0 ? 'matrix313-membership-positive' : 'matrix313-membership-negative', `Δ ${delta >= 0 ? '+' : ''}${format(delta)}`),
        );
        row.append(title, compare);
        card.appendChild(row);
      });
      content.appendChild(card);
    });

    if (payload.historical_events_without_snapshots) {
      content.appendChild(make('p', 'matrix313-membership-footnote', `${payload.historical_events_without_snapshots} older event(s) have no saved snapshot and are omitted.`));
    }
  }

  async function load(trackId) {
    if (trackId === loadedTrackId) return;
    loadedTrackId = trackId;
    pending?.abort();
    const request = new AbortController();
    pending = request;
    if (!trackId) {
      content.textContent = 'Select a track to view your membership snapshots.';
      return;
    }
    content.textContent = 'Loading your event-time comparison…';
    try {
      const url = new URL(lens.dataset.snapshotsUrl, window.location.href);
      url.searchParams.set('track_id', trackId);
      const response = await fetch(url, {
        credentials: 'same-origin',
        headers: {'Accept': 'application/json'},
        signal: request.signal,
      });
      if (request.signal.aborted) return;
      if (response.status === 401 || response.status === 403) {
        content.textContent = 'Sign in to view your private membership snapshots.';
        return;
      }
      if (!response.ok) throw new Error(`Request failed (${response.status})`);
      const payload = await response.json();
      if (!request.signal.aborted) render(payload);
    } catch (error) {
      if (request.signal.aborted) return;
      content.textContent = error instanceof Error ? error.message : 'Membership data could not be loaded.';
    }
  }

  root.addEventListener('matrix-track-loaded', event => load(event.detail));
})();
